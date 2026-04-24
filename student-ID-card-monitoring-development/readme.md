# BLE Student Tracking System - nRF Beacon

## Architecture Overview

┌─────────────────────────────────────────────┐
│ nRF Beacons (30 students)                   │
│ - Normal: 5s interval                       │
│ - Danger: 500ms for 3 seconds              │
└───────────────┬─────────────────────────────┘
                │ BLE Advertisements
                ▼
┌─────────────────────────────────────────────┐
│ ESP32 Client (Continuous Scanner)           │
│ ┌─────────────────────────────────────────┐ │
│ │ BLE Stack (Passive Scan)                │ │
│ │ - Scan 100% duty cycle                  │ │
│ │ - Callback on every advertisement       │ │
│ └─────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────┐ │
│ │ Event Detector                          │ │
│ │ - Status change 0→1 = DANGER            │ │
│ │ - Triggers immediate MQTT publish       │ │
│ └─────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────┐ │
│ │ State Machine                           │ │
│ │ - NORMAL: 5s heartbeat                  │ │
│ │ - ALERT: 500ms rapid updates            │ │
│ └─────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────┐ │
│ │ Timeout Manager                         │ │
│ │ - 5s: Warning                           │ │
│ │ - 15s: Remove student                   │ │
│ └─────────────────────────────────────────┘ │
└───────────────┬─────────────────────────────┘
                │ MQTT (Adaptive)
                ▼
┌─────────────────────────────────────────────┐
│ CTOP Server                                 │
│ - Dashboard: Real-time student status      │
│ - Alerts: Push notifications for danger    │
│ - History: Timeline of all events          │
└─────────────────────────────────────────────┘

## Implementation Status

### Step 0: Packet Optimization ✅
- Replaced 128-bit UUID (16 bytes) with Company ID (2 bytes)
- Packet size reduced: 25 bytes → 9 bytes (64% smaller)
- Power savings: ~30% less TX power per beacon
- Company ID: 0x0059 (Nordic Semiconductor)

### Step 1: Basic Interval Change ✅
- Changed advertising interval from 3s → 5s
- Updated log message to reflect 5s heartbeat
- GPIO: Button=P0.6, LED=P0.17 (nRF52820 compatible)

### Step 2: Dual Advertising with Burst Mode ✅
- Normal mode: 5s advertising interval
- Danger mode: **Immediate** broadcast on button press + 500ms burst for 3s
- Total danger packets: ~6-7 (immediate + 6x500ms)
- Auto-clear: Returns to normal after 3 seconds
- Button ignore: No re-trigger during active danger mode
- RC clock calibration: 250ms period for MPSL stability

**Next Steps**: Add edge detection and polish

##