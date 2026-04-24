# M2M Format - Quick Test Guide

## Quick Start

### 1. Start Services

```bash
# Terminal 1: Start listener
python3 listener.py

# Terminal 2: Start dashboard in listener mode
export DATA_SOURCE=listener
python3 app.py
```

### 2. Test M2M Format

```bash
# Terminal 3: Run M2M demo
python3 test_listener.py m2m-demo
```

## Test Commands

### Run Full M2M Demo Sequence
```bash
python3 test_listener.py m2m-demo
```

This sends 5 notifications simulating real IoT platform behavior:
1. All students safe
2. Student 1 in danger
3. Students 1 and 3 in danger  
4. Student 1 recovered
5. All students safe

### Interactive Testing
```bash
python3 test_listener.py

# Commands:
> m2m                    # Send custom M2M notification
> m2m-demo               # Run M2M demo sequence
> status                 # Check listener status
> view                   # View queued notifications
> clear                  # Clear queue
```

### Manual cURL Test
```bash
# Send M2M notification with 2 students
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{
    "m2m:sgn": {
      "m2m:nev": {
        "m2m:rep": {
          "m2m:cin": {
            "con": [
              "{\"stu1\":0,\"stu2\":1}",
              "'$(date +%s)'"
            ]
          }
        }
      }
    }
  }'
```

## Expected Output

### Listener Console
```
📨 Received notification
   Detected OneM2M format, parsing...
   Parsed: Student 1 - Danger: 0
   Parsed: Student 2 - Danger: 1
   ✅ Queued: Student 1 (Danger: 0)
   ✅ Queued: Student 2 (Danger: 1)
```

### Dashboard Console
```
📨 NEW: Rajesh Kumar (Roll: CS101) - Danger: False
🚨 DANGER ALERT for Priya Sharma (Roll: CS102)
```

### Dashboard Browser
Open https://localhost:5000 and see:
- Student cards update in real-time
- Danger alerts show red background
- Safe students show green background

## M2M Format Structure

```json
{
  "m2m:sgn": {
    "m2m:nev": {
      "m2m:rep": {
        "m2m:cin": {
          "con": [
            "{\"stu1\":0,\"stu2\":1,\"stu3\":0}",  // Student info (JSON string)
            "1733745045"                           // Unix epoch timestamp
          ]
        }
      }
    }
  }
}
```

### Student Info Format
- **Key**: `stu<ID>` (e.g., `stu1`, `stu12`, `stu123`)
- **Value**: `0` = Safe, `1` = Danger

### Timestamp Format
- Unix epoch (seconds since 1970-01-01)
- Example: `1733745045` → `2024-12-09 17:20:45`

## Troubleshooting

### Notifications not appearing?
```bash
# Check listener is running
curl http://localhost:8018/listener

# Check queue
curl http://localhost:8018/notifications

# Check latest
curl http://localhost:8018/notifications/latest
```

### Students not found?
```bash
# Make sure students.xlsx exists
ls -la students.xlsx

# Check student IDs match
# If M2M sends "stu12", Excel must have ID 12

# Reload student data
curl -X POST http://localhost:5000/api/students/reload
```

### Dashboard not updating?
```bash
# Verify DATA_SOURCE is set
echo $DATA_SOURCE  # Should show: listener

# Check dashboard is polling
# Look for "Mode: IoT Listener" at startup
```

## Student Database Setup

Make sure `students.xlsx` has matching IDs:

| id | name | roll | class | section | mobile |
|----|------|------|-------|---------|--------|
| 1  | Rajesh Kumar | CS101 | 10 | A | 9876543210 |
| 2  | Priya Sharma | CS102 | 10 | A | 9876543211 |
| 3  | Amit Patel | CS103 | 10 | A | 9876543212 |
| 12 | Neha Gupta | CS112 | 10 | B | 9876543222 |

If you don't have it:
```bash
python3 create_students_excel.py
```

## API Endpoints

### Health Check
```bash
curl http://localhost:8018/listener
```

### View All Notifications
```bash
curl http://localhost:8018/notifications | jq
```

### Get Latest Notification
```bash
curl http://localhost:8018/notifications/latest | jq
```

### Clear Queue
```bash
curl http://localhost:8018/notifications/clear
```

### Dashboard Status
```bash
curl https://localhost:5000/api/status --insecure | jq
```

## Production Configuration

### Configure IoT Platform

Set your CoAP/MQTT gateway to POST to:
```
Endpoint: http://your-server-ip:8018/listener
Method: POST
Content-Type: application/json
```

### Update Listener URL

```bash
export LISTENER_URL=http://your-server-ip:8018
export DATA_SOURCE=listener
python3 app.py
```

## Complete Test Flow

```bash
# 1. Start listener
python3 listener.py &

# 2. Wait 2 seconds for listener to start
sleep 2

# 3. Check health
curl http://localhost:8018/listener

# 4. Send M2M notification
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{
    "m2m:sgn": {
      "m2m:nev": {
        "m2m:rep": {
          "m2m:cin": {
            "con": ["{\"stu1\":0,\"stu2\":1}", "'$(date +%s)'"]
          }
        }
      }
    }
  }'

# 5. Check queue
curl http://localhost:8018/notifications/latest

# 6. Start dashboard
DATA_SOURCE=listener python3 app.py
```

## Documentation

- **Full Details**: [M2M_FORMAT.md](M2M_FORMAT.md)
- **Setup Guide**: [LISTENER_SETUP.md](LISTENER_SETUP.md)
- **Quick Start**: [LISTENER_QUICK_START.md](LISTENER_QUICK_START.md)

---

**Last Updated**: December 9, 2024
