# M2M Data Flow Diagram

## Overview Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                    IoT Platform (CoAP/MQTT)                         │
│                                                                     │
│  Monitors multiple students → Batch status → Create M2M JSON       │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           │ HTTP POST
                           │ /listener
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Listener Service (Port 8018)                    │
│                         listener.py                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  1. Receive M2M notification                                        │
│     {                                                               │
│       "m2m:sgn": {                                                  │
│         "m2m:nev": {                                                │
│           "m2m:rep": {                                              │
│             "m2m:cin": {                                            │
│               "con": [                                              │
│                 "{\"stu1\":0,\"stu2\":1,\"stu3\":0}",               │
│                 "1733745045"                                        │
│               ]                                                     │
│             }                                                       │
│           }                                                         │
│         }                                                           │
│       }                                                             │
│     }                                                               │
│                                                                     │
│  2. Detect M2M format (check for "m2m:sgn")                         │
│                                                                     │
│  3. Parse M2M structure                                             │
│     ┌───────────────────────────────────────┐                      │
│     │ parse_m2m_notification()              │                      │
│     │                                       │                      │
│     │ • Navigate nested JSON                │                      │
│     │ • Extract "con" array                 │                      │
│     │ • Parse student info (JSON string)    │                      │
│     │ • Parse timestamp (epoch → readable)  │                      │
│     │ • Extract student IDs (stu1 → 1)      │                      │
│     └───────────────────────────────────────┘                      │
│                                                                     │
│  4. Create individual notifications                                 │
│     stu1:0 → {server_id: 1, danger: 0, timestamp: "..."}           │
│     stu2:1 → {server_id: 2, danger: 1, timestamp: "..."}           │
│     stu3:0 → {server_id: 3, danger: 0, timestamp: "..."}           │
│                                                                     │
│  5. Queue all notifications (in-memory)                             │
│     [notification1, notification2, notification3]                   │
│                                                                     │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           │ Queued and waiting
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Dashboard Service (Port 5000)                    │
│                            app.py                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  1. ListenerPoller runs in background thread                        │
│     (polls every 1-2 seconds)                                       │
│                                                                     │
│  2. Poll /notifications/latest                                      │
│     GET http://localhost:8018/notifications/latest                  │
│                                                                     │
│  3. Receive notification                                            │
│     {                                                               │
│       "server_id": 1,                                               │
│       "danger": 0,                                                  │
│       "timestamp": "2024-12-09 17:20:45"                            │
│     }                                                               │
│                                                                     │
│  4. Trigger callback                                                │
│     on_listener_notification(data)                                  │
│                                                                     │
│  5. Lookup student in Excel                                         │
│     ┌───────────────────────────────────────┐                      │
│     │ student_loader.get_student(1)         │                      │
│     │                                       │                      │
│     │ ID: 1  →  students.xlsx               │                      │
│     │                                       │                      │
│     │ Returns:                              │                      │
│     │   name: "Rajesh Kumar"                │                      │
│     │   roll: "CS101"                       │                      │
│     │   class: "10"                         │                      │
│     │   section: "A"                        │                      │
│     │   mobile: "9876543210"                │                      │
│     └───────────────────────────────────────┘                      │
│                                                                     │
│  6. Merge with danger status                                        │
│     {                                                               │
│       "id": 1,                                                      │
│       "name": "Rajesh Kumar",                                       │
│       "roll": "CS101",                                              │
│       "class": "10",                                                │
│       "section": "A",                                               │
│       "mobile": "9876543210",                                       │
│       "danger": 0,                                                  │
│       "timestamp": "2024-12-09 17:20:45"                            │
│     }                                                               │
│                                                                     │
│  7. Emit via WebSocket                                              │
│     socketio.emit('student_update', student_data)                   │
│                                                                     │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           │ WebSocket
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Browser (https://localhost:5000)                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  1. Receive WebSocket event 'student_update'                        │
│                                                                     │
│  2. Update or create student card                                   │
│     ┌─────────────────────────────────────────┐                    │
│     │  Student Card                           │                    │
│     │  ┌─────────────────────────────────┐    │                    │
│     │  │ Rajesh Kumar                    │    │                    │
│     │  │ Roll: CS101                     │    │                    │
│     │  │ Class: 10-A                     │    │                    │
│     │  │ Status: ✅ Safe                 │    │  ← Green           │
│     │  │ Last Seen: 17:20:45             │    │                    │
│     │  │ Mobile: 9876543210              │    │                    │
│     │  │ [Acknowledge]                   │    │                    │
│     │  └─────────────────────────────────┘    │                    │
│     └─────────────────────────────────────────┘                    │
│                                                                     │
│  3. If danger=1, show red background + alert                        │
│     ┌─────────────────────────────────────────┐                    │
│     │  Student Card                           │                    │
│     │  ┌─────────────────────────────────┐    │                    │
│     │  │ Priya Sharma              🚨    │    │                    │
│     │  │ Roll: CS102                     │    │                    │
│     │  │ Class: 10-A                     │    │                    │
│     │  │ Status: ⚠️ DANGER              │    │  ← Red             │
│     │  │ Last Seen: 17:20:45             │    │                    │
│     │  │ Mobile: 9876543211              │    │                    │
│     │  │ [Acknowledge]                   │    │                    │
│     │  └─────────────────────────────────┘    │                    │
│     └─────────────────────────────────────────┘                    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## M2M Parsing Detail

```
Input M2M Structure:
┌─────────────────────────────────────────────────────────────┐
│ m2m:sgn                                                     │
│  └─ m2m:nev                                                 │
│      └─ m2m:rep                                             │
│          └─ m2m:cin                                         │
│              └─ con: [                                      │
│                   "{\"stu1\":0,\"stu2\":1,\"stu3\":0}",     │
│                   "1733745045"                              │
│                 ]                                           │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
              Parse con[0] as JSON string
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ Student Info Object:                                        │
│  {                                                          │
│    "stu1": 0,   ← Key: Student ID                          │
│    "stu2": 1,   ← Value: Danger status (0=safe, 1=danger)  │
│    "stu3": 0                                                │
│  }                                                          │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
              Extract numeric IDs
                          │
      ┌───────────────────┼───────────────────┐
      │                   │                   │
      ▼                   ▼                   ▼
   "stu1" → 1         "stu2" → 2        "stu3" → 3
   danger: 0          danger: 1         danger: 0
      │                   │                   │
      └───────────────────┴───────────────────┘
                          │
                          ▼
              Parse con[1] as epoch
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ Timestamp Conversion:                                       │
│  1733745045  →  datetime.fromtimestamp()                    │
│              →  "2024-12-09 17:20:45"                       │
└─────────────────────────────────────────────────────────────┘
                          │
                          ▼
          Create individual notifications
                          │
      ┌───────────────────┼───────────────────┐
      │                   │                   │
      ▼                   ▼                   ▼
┌──────────┐       ┌──────────┐       ┌──────────┐
│ Notif 1  │       │ Notif 2  │       │ Notif 3  │
├──────────┤       ├──────────┤       ├──────────┤
│ id: 1    │       │ id: 2    │       │ id: 3    │
│ danger: 0│       │ danger: 1│       │ danger: 0│
│ time: .. │       │ time: .. │       │ time: .. │
└──────────┘       └──────────┘       └──────────┘
      │                   │                   │
      └───────────────────┴───────────────────┘
                          │
                          ▼
              Queue all 3 notifications
```

## Student ID Extraction Examples

```
┌─────────────┬──────────────┬───────────────┐
│ Input       │ Extracted ID │ Excel Lookup  │
├─────────────┼──────────────┼───────────────┤
│ "stu1"      │ 1            │ Row with id=1 │
│ "stu12"     │ 12           │ Row with id=12│
│ "stu123"    │ 123          │ Row with id=123│
│ "stu999"    │ 999          │ Not found ⚠️  │
│ "student1"  │ Error ❌     │ Skipped       │
│ "xyz123"    │ Error ❌     │ Skipped       │
└─────────────┴──────────────┴───────────────┘

Parsing Logic:
  if student_id_str.startswith("stu"):
      numeric_id = int(student_id_str[3:])  # Remove "stu" prefix
  else:
      log warning and skip
```

## Timestamp Conversion Examples

```
┌──────────────┬──────────────────────┬─────────────────────┐
│ Epoch Input  │ datetime Object      │ Formatted String    │
├──────────────┼──────────────────────┼─────────────────────┤
│ 1733745045   │ 2024-12-09 17:20:45  │ 2024-12-09 17:20:45 │
│ 1733745100   │ 2024-12-09 17:21:40  │ 2024-12-09 17:21:40 │
│ "invalid"    │ datetime.now()       │ Current time ⚠️     │
└──────────────┴──────────────────────┴─────────────────────┘

Conversion Code:
  timestamp_epoch = int(con[1])
  timestamp_dt = datetime.fromtimestamp(timestamp_epoch)
  timestamp_formatted = timestamp_dt.strftime('%Y-%m-%d %H:%M:%S')
```

## Data Source Modes Comparison

```
┌─────────────────────────────────────────────────────────────┐
│                     Serial Mode                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ESP32 → USB → Serial Port → serial_reader.py → app.py     │
│                                                             │
│  Format: "Server 1 Data: 0"                                 │
│  Pros: Direct hardware connection                           │
│  Cons: One ESP32 at a time, cable required                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                   Listener Mode (M2M)                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  IoT Platform → HTTP → listener.py → data_fetcher.py       │
│                          → app.py                           │
│                                                             │
│  Format: M2M JSON with multiple students                    │
│  Pros: Multiple students, network-based, scalable           │
│  Cons: Requires IoT platform setup                          │
│                                                             │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                     Offline Mode                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ESP32 → USB → Browser → Web Serial API → JavaScript       │
│                                                             │
│  Format: "Server 1 Data: 0"                                 │
│  Pros: No server needed, direct browser connection          │
│  Cons: Chrome/Edge only, manual port selection              │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Complete System Architecture

```
┌───────────────────────────────────────────────────────────────────────┐
│                         Data Sources                                  │
├───────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐                │
│  │   ESP32     │   │ IoT Platform│   │   ESP32     │                │
│  │  (Serial)   │   │  (M2M/HTTP) │   │ (Web Serial)│                │
│  └──────┬──────┘   └──────┬──────┘   └──────┬──────┘                │
│         │                  │                  │                       │
└─────────┼──────────────────┼──────────────────┼───────────────────────┘
          │                  │                  │
          │                  │                  │
┌─────────┼──────────────────┼──────────────────┼───────────────────────┐
│         │   Backend Layer  │                  │                       │
│         │                  │                  │                       │
│         ▼                  ▼                  │                       │
│  ┌─────────────┐   ┌─────────────┐           │                       │
│  │serial_reader│   │ listener.py │           │                       │
│  │    .py      │   │  (FastAPI)  │           │                       │
│  └──────┬──────┘   └──────┬──────┘           │                       │
│         │                  │                  │                       │
│         │         ┌────────▼────────┐         │                       │
│         │         │ data_fetcher.py │         │                       │
│         │         │ (ListenerPoller)│         │                       │
│         │         └────────┬────────┘         │                       │
│         │                  │                  │                       │
│         └──────────┬───────┘                  │                       │
│                    │                          │                       │
│                    ▼                          │                       │
│           ┌─────────────────┐                 │                       │
│           │     app.py      │                 │                       │
│           │  (Flask + IO)   │◄────────────────┘                       │
│           └────────┬────────┘                                         │
│                    │                                                  │
│           ┌────────┴────────┐                                         │
│           │                 │                                         │
│           ▼                 ▼                                         │
│   ┌─────────────┐   ┌─────────────┐                                  │
│   │student_     │   │ WebSocket   │                                  │
│   │loader.py    │   │   Server    │                                  │
│   └──────┬──────┘   └──────┬──────┘                                  │
│          │                  │                                         │
│          ▼                  │                                         │
│   ┌─────────────┐           │                                         │
│   │ students.   │           │                                         │
│   │  xlsx       │           │                                         │
│   └─────────────┘           │                                         │
│                             │                                         │
└─────────────────────────────┼─────────────────────────────────────────┘
                              │
                              │ WebSocket
                              │
┌─────────────────────────────┼─────────────────────────────────────────┐
│         Frontend Layer      │                                         │
│                             │                                         │
│                             ▼                                         │
│                    ┌─────────────────┐                                │
│                    │  dashboard.html │                                │
│                    │  dashboard.js   │                                │
│                    └─────────┬───────┘                                │
│                              │                                        │
│                              ▼                                        │
│                    ┌─────────────────┐                                │
│                    │  Student Cards  │                                │
│                    │  (Dynamic UI)   │                                │
│                    └─────────────────┘                                │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```

## Summary

This M2M integration enables:

✅ **Batch Processing**: Multiple students in single notification
✅ **Network Scalability**: No serial cables needed
✅ **Standard Format**: OneM2M compliant
✅ **Real-time Updates**: WebSocket-based dashboard
✅ **Flexible Deployment**: Cloud or on-premise
✅ **Backward Compatible**: Works with existing serial mode

---

**Created**: December 9, 2024
