# IoT Listener Implementation - Complete Summary

## Overview

Your Classroom BLE Monitor dashboard now supports receiving data from IoT platforms (CoAP/MQTT) via HTTP webhooks, in addition to the existing ESP32 serial connection.

**Two data source modes are now available:**
1. **Serial Mode** (Original) - Direct ESP32 serial connection
2. **Listener Mode** (New) - IoT platform → FastAPI listener → Dashboard

## What Was Added

### New Files Created

| File | Purpose | Size |
|------|---------|------|
| `listener.py` | FastAPI service receiving HTTP notifications | 4KB |
| `data_fetcher.py` | Polls listener API in background thread | 4KB |
| `config.py` | Centralized configuration management | 4KB |
| `test_listener.py` | Testing utility with demo sequence | 6KB |
| `start_with_listener.sh` | Automated startup script | 2KB |
| `LISTENER_SETUP.md` | Complete setup guide | 10KB |
| `LISTENER_QUICK_START.md` | Quick reference guide | 8KB |

### Files Modified

| File | Changes |
|------|---------|
| `app.py` | Added listener integration, initialization, cleanup |
| `requirements.txt` | Added: fastapi, uvicorn, requests |

## Architecture

### Data Flow Comparison

**Original (Serial)**
```
ESP32 (Serial)
    ↓
serial_reader.py (reads serial)
    ↓
app.py (processes)
    ↓
WebSocket → Browser
```

**New (Listener)**
```
IoT Platform (CoAP/MQTT)
    ↓ HTTP POST
listener.py (receives)
    ↓ queues
data_fetcher.py (polls)
    ↓
app.py (processes)
    ↓
WebSocket → Browser
```

### Component Interaction

```
┌─────────────────────────────────────────────────────────────┐
│ listener.py (FastAPI)                                      │
│ - Receives POST /listener                                  │
│ - Stores in in-memory queue                                │
│ - Max 1000 notifications                                   │
└──────────────────┬──────────────────────────────────────────┘
                   │ GET /notifications/latest
                   ▼
┌─────────────────────────────────────────────────────────────┐
│ data_fetcher.py (ListenerPoller)                            │
│ - Background thread                                         │
│ - Polls every N seconds                                     │
│ - Triggers callbacks on new data                            │
└──────────────────┬──────────────────────────────────────────┘
                   │ on_listener_notification()
                   ▼
┌─────────────────────────────────────────────────────────────┐
│ app.py (Flask)                                              │
│ - Receives notification                                     │
│ - Looks up student in students.xlsx                         │
│ - Processes & emits via WebSocket                           │
└──────────────────┬──────────────────────────────────────────┘
                   │ Socket.IO emit
                   ▼
         Browser Dashboard
         - Displays student
         - Shows danger alerts
         - Updates stats
```

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start Listener Service
```bash
# Terminal 1
python listener.py
# Output: 🚀 Starting IoT Listener Service...
#         📍 Listener running on http://0.0.0.0:8018
```

### 3. Start Dashboard
```bash
# Terminal 2
export DATA_SOURCE=listener
python app.py
# Output: 🌐 Mode: IoT Listener (receiving from http://localhost:8018)
```

### 4. Send Test Data
```bash
# Terminal 3
python test_listener.py demo
# Or manually:
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{"server_id": 1, "danger": 0}'
```

### 5. View Dashboard
```
https://localhost:5000
```

## Configuration Options

### Via Environment Variables
```bash
# Switch to listener mode
export DATA_SOURCE=listener

# Configure listener URL
export LISTENER_URL=http://localhost:8018

# Polling interval (seconds)
export LISTENER_POLL_INTERVAL=1.0

# Other options
export LISTENER_SERVICE_PORT=8018
export LISTENER_HOST=0.0.0.0
export MAX_NOTIFICATIONS=1000
```

### Via config.py
```python
DATA_SOURCE = 'listener'  # or 'serial'
LISTENER_URL = 'http://localhost:8018'
LISTENER_POLL_INTERVAL = 1.0
MAX_NOTIFICATIONS = 1000
```

## API Endpoints

### Listener Service (FastAPI on port 8018)

**Health Check**
```bash
GET http://localhost:8018/listener
→ {"status": "running", "notifications_count": 5}
```

**Receive Notification**
```bash
POST http://localhost:8018/listener
Content-Type: application/json

{
  "server_id": 1,
  "danger": 0,
  "timestamp": "2025-12-09T10:30:45Z"
}
→ {"status": "success", "message": "...", "queue_size": 5}
```

**Get Notifications**
```bash
GET http://localhost:8018/notifications
→ {"count": 5, "notifications": [...]}

GET http://localhost:8018/notifications/latest
→ {"notification": {...}, "timestamp": "..."}

POST http://localhost:8018/notifications/pop  # Destructive read
→ {"notification": {...}, "remaining_count": 4}

POST http://localhost:8018/notifications/peek  # Non-destructive read
→ {"notification": {...}, "queue_position": 1, "total_in_queue": 5}
```

**Queue Management**
```bash
GET http://localhost:8018/notifications/count
→ {"count": 5, "max_size": 1000}

GET http://localhost:8018/notifications/clear
→ {"message": "Cleared 5 notifications", "count": 5}
```

## Notification Format

Your IoT platform should send JSON POST to `http://server:8018/listener`:

**New Format (Recommended)**
```json
{
  "server_id": 1,
  "danger": 0,
  "timestamp": "2025-12-09T10:30:45Z"
}
```

**Legacy Format (Still Supported)**
```json
{
  "name": "Student Name",
  "roll": "CS101",
  "class": "10",
  "section": "A",
  "mobile": "9876543210",
  "danger": false
}
```

## Data Processing

### New Format Flow
```
1. Listener receives: {"server_id": 1, "danger": 0}
2. Poller calls: on_listener_notification()
3. Look up Student ID 1 in students.xlsx
   → Found: {name: "Rajesh Kumar", roll: "CS101", ...}
4. Merge with danger status
5. Process and emit via WebSocket
6. Dashboard displays: "Rajesh Kumar (CS101) - Safe ✅"
```

### Legacy Format Flow
```
1. Listener receives: {"name": "John", "roll": "CS101", ...}
2. Poller calls: on_listener_notification()
3. Detected as legacy format (has "name" field)
4. Call: on_notification() for backward compatibility
5. Process and emit
6. Dashboard displays student info
```

## Running Multiple Services

### Separate Terminals
```bash
# Terminal 1: Listener Service
python listener.py

# Terminal 2: Flask Dashboard
DATA_SOURCE=listener python app.py

# Terminal 3: Testing
python test_listener.py
```

### Or Use Startup Script
```bash
chmod +x start_with_listener.sh
./start_with_listener.sh
```

## Switching Between Modes

### Serial to Listener
```bash
# Current: Using serial
# To switch: Stop Flask, start listener, restart Flask

pkill -f "python app.py"
python listener.py &
DATA_SOURCE=listener python app.py
```

### Listener to Serial
```bash
# Current: Using listener
# To switch: Stop both services, restart Flask

pkill -f "python app.py"
pkill -f "python listener.py"
DATA_SOURCE=serial python app.py
```

## Performance

### Resource Usage
- **Listener Service**: ~5MB memory, minimal CPU
- **Poller Thread**: ~1MB memory, minimal CPU
- **Dashboard**: Same as before

### Optimization Tips
- **Polling Interval**: Default 1.0s, can reduce to 0.5s for faster updates
- **Queue Size**: Default 1000, reduce if memory is limited
- **Batch Processing**: Can be added to process multiple notifications at once

## Testing

### Using Test Script
```bash
# Interactive mode
python test_listener.py
# Commands: send <id> <danger>, status, view, clear, demo

# Demo sequence
python test_listener.py demo

# Check status
python test_listener.py status
```

### Manual Testing
```bash
# Health check
curl http://localhost:8018/listener

# Send notification
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{"server_id": 3, "danger": 1}'

# View queue
curl http://localhost:8018/notifications

# Check dashboard logs
tail -f app_output.log  # if running in background
```

## Troubleshooting

### Issue: "Cannot connect to listener at http://localhost:8018"
**Solution:**
```bash
# Start listener service
python listener.py

# Or check port availability
netstat -tlnp | grep 8018
```

### Issue: "No student found for Server ID X"
**Solution:**
```bash
# Add student X to students.xlsx
# Or regenerate sample data
python create_students_excel.py

# Reload student data
curl -X POST http://localhost:5000/api/students/reload
```

### Issue: Notifications not appearing
**Solution:**
```bash
# 1. Check listener is running
curl http://localhost:8018/listener

# 2. Check notifications are queued
curl http://localhost:8018/notifications

# 3. Check DATA_SOURCE environment variable
echo $DATA_SOURCE  # Should show "listener"

# 4. Check Flask logs for errors
```

### Issue: High CPU usage
**Solution:**
```bash
# Reduce polling frequency
export LISTENER_POLL_INTERVAL=2.0

# Clear old notifications
curl http://localhost:8018/notifications/clear

# Check queue size
curl http://localhost:8018/notifications/count
```

## Security Considerations

⚠️ **Development Only:** The current implementation is for development/testing.

For production:
1. Add authentication to listener endpoints
2. Use HTTPS for all listener communications
3. Implement rate limiting
4. Add input validation
5. Use persistent storage (database) instead of in-memory queue
6. Run listener behind a proxy (nginx, HAProxy)

## Files Reference

### listener.py
- FastAPI application
- HTTP endpoints for receiving notifications
- In-memory queue management
- CORS enabled for cross-origin requests

### data_fetcher.py
- ListenerPoller class for polling
- Background thread management
- Callback system for notifications
- Health checking

### config.py
- Centralized configuration
- Environment variable support
- Configuration summary helper

### test_listener.py
- Interactive testing mode
- Demo sequence generator
- Status checking utilities
- CLI interface

### start_with_listener.sh
- Automated startup script
- Virtual environment activation
- Dependency installation
- Service health checking

## Documentation Files

- **LISTENER_QUICK_START.md** - Quick reference (this file's summary)
- **LISTENER_SETUP.md** - Complete setup guide with examples
- **SERIAL_FORMAT_UPDATE.md** - Serial format documentation
- **config.py** - Configuration file with all options

## Next Steps

1. **Test with Sample Data**
   ```bash
   python test_listener.py demo
   ```

2. **Configure for Your IoT Platform**
   - Update `LISTENER_URL` to point to your listener instance
   - Configure your IoT platform to POST to `/listener` endpoint

3. **Customize Notification Format**
   - Modify `on_listener_notification()` in `app.py` for custom processing
   - Add validation or transformation logic

4. **Deploy to Production**
   - Add authentication
   - Use HTTPS
   - Add database persistence
   - Run behind a proxy

## Support

For issues or questions:
1. Check the documentation files (LISTENER_SETUP.md, LISTENER_QUICK_START.md)
2. Review test_listener.py for examples
3. Check listener.py API endpoints
4. Review app.py notification handler logic

## Summary of Benefits

✅ **Flexibility** - Switch between serial and listener modes
✅ **Scalability** - Receive data from multiple IoT platforms
✅ **Decoupling** - IoT platform doesn't need serial connection
✅ **Cloud Ready** - HTTP-based, works over network
✅ **Easy Integration** - Simple JSON POST format
✅ **Backward Compatible** - Supports both new and legacy formats
✅ **Well Documented** - Multiple guides and examples included
