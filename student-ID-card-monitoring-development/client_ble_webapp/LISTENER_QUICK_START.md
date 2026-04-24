# IoT Listener - Quick Reference

## What Is It?

A FastAPI-based HTTP listener service that receives student status updates from your IoT platform (CoAP/MQTT) instead of reading from serial monitor.

**Old Way (Serial):**
```
ESP32 → Serial Cable → Dashboard reads serial data
```

**New Way (Listener):**
```
IoT Platform (CoAP/MQTT) → HTTP POST → Listener → Dashboard polls listener
```

## Key Files

| File | Purpose |
|------|---------|
| `listener.py` | FastAPI service that receives HTTP notifications |
| `data_fetcher.py` | Polls listener API and processes notifications |
| `config.py` | Configuration settings (listener URL, etc.) |
| `test_listener.py` | Test script to send sample notifications |
| `LISTENER_SETUP.md` | Complete setup guide |

## Quick Start (3 Steps)

### Step 1: Start Listener Service
```bash
python listener.py
# Output: 🚀 Starting IoT Listener Service...
#         📍 Listener running on http://0.0.0.0:8018
```

### Step 2: Start Dashboard (with Listener Enabled)
```bash
export DATA_SOURCE=listener
python app.py
# Output: 🌐 Mode: IoT Listener (receiving from http://localhost:8018)
```

### Step 3: Send Test Data
```bash
# In another terminal:
python test_listener.py demo

# Or send manually:
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{"server_id": 1, "danger": 0}'
```

## Configuration

### Via Environment Variables
```bash
# Enable listener mode
export DATA_SOURCE=listener

# Listener service URL
export LISTENER_URL=http://localhost:8018

# Polling interval (seconds)
export LISTENER_POLL_INTERVAL=1.0
```

### Via config.py
```python
DATA_SOURCE = 'listener'
LISTENER_URL = 'http://localhost:8018'
LISTENER_POLL_INTERVAL = 1.0
```

## Notification Format

Your IoT platform should POST JSON to `http://your-server:8018/listener`:

```json
{
  "server_id": 1,
  "danger": 0,
  "timestamp": "2025-12-09T10:30:45Z"
}
```

**Required Fields:**
- `server_id`: Student ID (matches ID in students.xlsx)
- `danger`: 1 = danger/emergency, 0 = safe

**Optional Fields:**
- `timestamp`: ISO 8601 format (auto-added if missing)

## Testing

### Check Listener Health
```bash
curl http://localhost:8018/listener

# Response:
# {"status": "running", "message": "Listener is active", "notifications_count": 5}
```

### Send Test Notification
```bash
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{"server_id": 3, "danger": 1}'

# Response:
# {"status": "success", "message": "Notification received successfully", "queue_size": 1}
```

### View Queued Notifications
```bash
curl http://localhost:8018/notifications

# Response:
# {"count": 5, "notifications": [{...}, {...}, ...]}
```

### Use Test Script
```bash
# Interactive mode
python test_listener.py

# Or run demo sequence
python test_listener.py demo

# Or check status
python test_listener.py status
```

## API Endpoints Summary

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/listener` | GET | Health check |
| `/listener` | POST | Receive notification |
| `/notifications` | GET | Get all notifications |
| `/notifications/latest` | GET | Get latest notification |
| `/notifications/count` | GET | Get queue size |
| `/notifications/clear` | GET | Clear queue |
| `/notifications/pop` | POST | Get & remove notification |
| `/notifications/peek` | POST | View notification (no remove) |

## Data Flow

```
1. IoT Platform sends HTTP POST to listener
   POST http://server:8018/listener
   {"server_id": 1, "danger": 0}

2. Listener queues the notification

3. Dashboard (Flask) polls listener every 1 second
   GET http://localhost:8018/notifications/latest

4. Dashboard receives notification

5. Dashboard looks up student ID 1 in students.xlsx
   Found: "Rajesh Kumar" (CS101, 10-A)

6. Dashboard merges and displays
   "Rajesh Kumar (CS101) - Safe ✅"

7. If danger=1, shows alert and emits WebSocket event

8. Browser displays student card + alert popup
```

## Switching Between Serial and Listener

### Serial to Listener
```bash
# Kill current Flask app
pkill -f "python app.py"

# Start listener service
python listener.py &

# Start Flask with listener
DATA_SOURCE=listener python app.py
```

### Listener to Serial
```bash
# Kill Flask app
pkill -f "python app.py"

# Kill listener service
pkill -f "python listener.py"

# Start Flask with serial
DATA_SOURCE=serial python app.py
```

## Troubleshooting

### "Cannot connect to listener at http://localhost:8018"
- Listener service not running: `python listener.py`
- Check port: `netstat -tlnp | grep 8018`
- Check firewall rules

### "No student found for Server ID X"
- Server ID doesn't exist in students.xlsx
- Check Excel file exists
- Add student ID X to students.xlsx
- Reload: `curl -X POST http://localhost:5000/api/students/reload`

### High CPU Usage
- Reduce polling interval: `export LISTENER_POLL_INTERVAL=2.0`
- Check notification queue size: `curl http://localhost:8018/notifications/count`
- Clear old notifications: `curl http://localhost:8018/notifications/clear`

### Data Not Appearing
1. Check listener is running: `curl http://localhost:8018/listener`
2. Check notifications are queued: `curl http://localhost:8018/notifications`
3. Check `DATA_SOURCE=listener` is set in Flask
4. Check browser console for errors (F12)

## Running Multiple Instances

```bash
# Terminal 1: Listener on port 8018
LISTENER_SERVICE_PORT=8018 python listener.py

# Terminal 2: Dashboard polling listener
LISTENER_URL=http://localhost:8018 DATA_SOURCE=listener python app.py
```

## Performance Tips

| Setting | Default | Recommended | Impact |
|---------|---------|-------------|--------|
| Polling interval | 1.0s | 0.5-2.0s | Lower = faster updates, higher CPU |
| Max notifications | 1000 | 500 | Fewer = less memory usage |
| Server timeout | 5s | 10s | Higher = more resilient to delays |

## Environment Variables Reference

```bash
# Data source
DATA_SOURCE=listener           # 'listener' or 'serial'

# Listener config
LISTENER_URL=http://localhost:8018
LISTENER_POLL_INTERVAL=1.0
LISTENER_HOST=0.0.0.0
LISTENER_SERVICE_PORT=8018
MAX_NOTIFICATIONS=1000

# Dashboard config
DASHBOARD_HOST=0.0.0.0
DASHBOARD_PORT=5000
USE_HTTPS=true

# Logging
LOG_LEVEL=INFO

# Student database
STUDENT_DATABASE_FILE=students.xlsx
```

## Example: Complete Setup

```bash
# Terminal 1: Start listener
python listener.py

# Terminal 2: Start dashboard
export DATA_SOURCE=listener
export LISTENER_URL=http://localhost:8018
python app.py

# Terminal 3: Test with demo sequence
python test_listener.py demo

# Terminal 4: Open browser
# https://localhost:5000
```

## See Also

- [LISTENER_SETUP.md](LISTENER_SETUP.md) - Complete documentation
- [config.py](config.py) - All configuration options
- [listener.py](listener.py) - FastAPI service code
- [data_fetcher.py](data_fetcher.py) - Polling logic
- [test_listener.py](test_listener.py) - Test utilities
