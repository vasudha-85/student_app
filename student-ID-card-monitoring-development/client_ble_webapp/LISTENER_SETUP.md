# IoT Listener Integration Guide

## Overview

The Classroom BLE Monitor can now receive student data from two sources:

1. **Serial Monitor** (Default) - Direct ESP32 serial connection
2. **IoT Listener** (New) - Receive data from CoAP/MQTT platform via HTTP webhooks

## Quick Start with Listener

### 1. Start the Listener Service

The listener is a FastAPI service that receives IoT notifications and queues them.

```bash
# Option A: Run in background
python listener.py &

# Option B: Run with nohup
nohup python listener.py > listener.log 2>&1 &

# Option C: Run in a separate terminal
python listener.py
```

The listener will start on `http://localhost:8018`

### 2. Enable Listener in Dashboard

Set environment variable and start Flask app:

```bash
# Option A: Set environment variable
export DATA_SOURCE=listener
export LISTENER_URL=http://localhost:8018
python app.py

# Option B: Set on command line
DATA_SOURCE=listener LISTENER_URL=http://localhost:8018 python app.py

# Option C: Configure in config.py, then
python app.py
```

### 3. Send Data to Listener

Your IoT platform (CoAP/MQTT gateway) should POST data to:
```
http://your-dashboard-server:8018/listener
```

**Data Format (JSON):**
```json
{
  "server_id": 1,
  "danger": 0,
  "timestamp": "2025-12-09T10:30:45Z"
}
```

Or legacy format:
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

## API Endpoints

### Health Check
```bash
GET http://localhost:8018/listener
```
Returns: `{"status": "running", "message": "Listener is active", "notifications_count": 5}`

### Send Notification
```bash
POST http://localhost:8018/listener
Content-Type: application/json

{
  "server_id": 1,
  "danger": 0
}
```
Returns: `{"status": "success", "message": "Notification received successfully", "queue_size": 5}`

### Get All Notifications
```bash
GET http://localhost:8018/notifications
```
Returns all queued notifications

### Get Latest Notification
```bash
GET http://localhost:8018/notifications/latest
```
Returns the most recent notification

### Clear Notifications
```bash
GET http://localhost:8018/notifications/clear
```
Clears the notification queue

### Get Notification Count
```bash
GET http://localhost:8018/notifications/count
```
Returns current queue size

### Pop Notification (Destructive Read)
```bash
POST http://localhost:8018/notifications/pop
```
Returns and removes the oldest notification from queue

### Peek Notification (Non-Destructive Read)
```bash
POST http://localhost:8018/notifications/peek
```
Returns the oldest notification without removing it

## Configuration

### Environment Variables

```bash
# Data source selection
export DATA_SOURCE=listener              # or 'serial'

# Listener configuration
export LISTENER_URL=http://localhost:8018
export LISTENER_POLL_INTERVAL=1.0        # seconds
export LISTENER_HOST=0.0.0.0
export LISTENER_SERVICE_PORT=8018

# Dashboard
export DATA_SOURCE=listener
export DASHBOARD_HOST=0.0.0.0
export DASHBOARD_PORT=5000
export USE_HTTPS=true

# Student database
export STUDENT_DATABASE_FILE=students.xlsx

# Logging
export LOG_LEVEL=INFO
```

### Or Edit config.py

```python
DATA_SOURCE = 'listener'
LISTENER_URL = 'http://localhost:8018'
LISTENER_POLL_INTERVAL = 1.0
```

## Testing the Setup

### 1. Start Listener Service
```bash
python listener.py
```
You should see:
```
🚀 Starting IoT Listener Service...
📍 Listener running on http://0.0.0.0:8018
```

### 2. In Another Terminal, Start Dashboard
```bash
DATA_SOURCE=listener python app.py
```
You should see:
```
🌐 Mode: IoT Listener (receiving from http://localhost:8018)
```

### 3. In Another Terminal, Test Listener
```bash
# Health check
curl http://localhost:8018/listener

# Send test notification
curl -X POST http://localhost:8018/listener \
  -H "Content-Type: application/json" \
  -d '{"server_id": 1, "danger": 0}'

# View dashboard
# Open https://localhost:5000 in browser
```

## Data Flow

```
IoT Platform (CoAP/MQTT)
    ↓
POST /listener (FastAPI)
    ↓
Listener queue (in-memory)
    ↓
Dashboard polls /notifications/latest
    ↓
Listener poller fetches notifications
    ↓
Converts to student data format
    ↓
Looks up student from Excel (students.xlsx)
    ↓
Emits to dashboard via WebSocket
    ↓
Browser displays student + danger alerts
```

## Error Handling

### Listener Service Not Running
- Dashboard will log: `⚠️ Cannot connect to listener at http://localhost:8018`
- Dashboard will pause polling and retry in 10 seconds
- Check if listener.py is running: `ps aux | grep listener.py`
- Start listener: `python listener.py`

### Notification Queue Full
- Maximum 1000 notifications stored in memory
- Oldest notifications are automatically removed
- Configure with: `export MAX_NOTIFICATIONS=500`

### Lost Data on Restart
- All notifications stored in memory are lost when listener restarts
- For persistence, implement database storage in listener.py

## Switching Between Serial and Listener

### From Serial to Listener
```bash
# Stop current Flask app (Ctrl+C)
# Start listener service
python listener.py &

# Start Flask with listener
DATA_SOURCE=listener python app.py
```

### From Listener to Serial
```bash
# Stop Flask app (Ctrl+C)
# Stop listener service (kill the process)
pkill -f "python listener.py"

# Start Flask with serial
DATA_SOURCE=serial python app.py
```

## Performance Considerations

### Polling Interval
- Default: 1.0 second
- Lower values = faster updates but more CPU/network usage
- Recommended: 0.5 - 2.0 seconds
- Set with: `export LISTENER_POLL_INTERVAL=0.5`

### Notification Queue
- Default max: 1000 notifications
- Set with: `export MAX_NOTIFICATIONS=500`
- Monitor queue size: `curl http://localhost:8018/notifications/count`

## Troubleshooting

### Notifications not appearing in dashboard
1. Check listener service is running: `curl http://localhost:8018/listener`
2. Check notifications are being queued: `curl http://localhost:8018/notifications`
3. Check dashboard logs for errors
4. Verify `DATA_SOURCE=listener` is set

### Listener service crashes
1. Check error logs
2. Verify FastAPI is installed: `pip install fastapi uvicorn`
3. Check port 8018 is available: `netstat -tlnp | grep 8018`
4. Restart: `python listener.py`

### High CPU usage
1. Reduce polling interval: `export LISTENER_POLL_INTERVAL=2.0`
2. Check notification queue size
3. Monitor system resources: `top`

## Advanced Topics

### Custom Notification Processing
Edit `on_listener_notification()` in app.py to add custom logic:
```python
def on_listener_notification(data):
    # Custom processing here
    logger.info(f"Custom processing: {data}")
```

### Persistent Storage
Modify listener.py to use database instead of in-memory queue:
```python
# Replace notifications list with database storage
from sqlalchemy import create_engine
db = create_engine('sqlite:///notifications.db')
```

### Multiple Listeners
Run multiple listener instances on different ports:
```bash
# Terminal 1
LISTENER_SERVICE_PORT=8018 python listener.py

# Terminal 2
LISTENER_SERVICE_PORT=8019 python listener.py
```

## See Also

- [SERIAL_FORMAT_UPDATE.md](SERIAL_FORMAT_UPDATE.md) - Serial data format
- [config.py](config.py) - Configuration options
- [listener.py](listener.py) - Listener service code
- [data_fetcher.py](data_fetcher.py) - Listener poller code
