"""
FastAPI Listener Service for CoAP/MQTT Notifications
Receives subscription notifications and makes them available for querying
Parses OneM2M (M2M) format JSON notifications
"""
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
from typing import List, Dict, Any
from datetime import datetime
import asyncio
import json
import threading
import paho.mqtt.client as mqtt
import os

app = FastAPI(title="IoT Listener Service", version="1.0.0")

# Add CORS middleware to allow requests from Flask app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Classroom Configuration - Map pi (parent ID) to classroom names
CLASSROOM_CONFIG = {
    "3-20260217125453300331": "Classroom 1",
    "3-20260121101318199168": "Classroom 2"
}

# MQTT Configuration - Local broker as backup to ctop
MQTT_BROKER_HOST = os.getenv('MQTT_BROKER_HOST', '10.3.1.106')
MQTT_BROKER_PORT = int(os.getenv('MQTT_BROKER_PORT', '1883'))
MQTT_TOPICS = [
    "classroom/+/students",  # Wildcard for all classrooms
    "classroom/1/students",
    "classroom/2/students"
]
MQTT_CLIENT_ID = "listener_mqtt_client"
MQTT_ENABLED = os.getenv('MQTT_ENABLED', 'true').lower() == 'true'

# Store received notifications (in-memory queue)
# Each notification includes: data, timestamp, server_id, danger_status, classroom, rssi
notifications: List[Dict[str, Any]] = []
MAX_NOTIFICATIONS = 1000  # Keep last 1000 notifications

# Store latest student locations with timestamps (aggregated by student_id)
# Format: {student_id: {classroom_name: {rssi, danger, timestamp, latency_ms, last_update_time}}}
student_locations: Dict[int, Dict[str, Dict[str, Any]]] = {}
LOCATION_DATA_TIMEOUT = 10  # Clear location data older than 10 seconds


def cleanup_stale_location_data():
    """Remove location data older than LOCATION_DATA_TIMEOUT seconds"""
    try:
        from datetime import datetime, timedelta
        current_time = datetime.now()
        timeout_threshold = timedelta(seconds=LOCATION_DATA_TIMEOUT)
        
        students_to_remove = []
        for student_id, classrooms in list(student_locations.items()):
            classrooms_to_remove = []
            for classroom, data in list(classrooms.items()):
                last_update = data.get('last_update_time')
                if last_update:
                    age = current_time - last_update
                    if age > timeout_threshold:
                        classrooms_to_remove.append(classroom)
            
            for classroom in classrooms_to_remove:
                del classrooms[classroom]
                logger.debug(f"Cleaned stale location data: Student {student_id} from {classroom}")
            
            if not classrooms:
                students_to_remove.append(student_id)
        
        for student_id in students_to_remove:
            del student_locations[student_id]
            
    except Exception as e:
        logger.error(f"Error cleaning stale location data: {e}")

import httpx

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

async def forward_to_backend(notification: dict):
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(f"{BACKEND_URL}/location", json=notification)
            if resp.status_code == 200:
                logger.info(f"✅ Forwarded to backend: Student {notification.get('server_id')}")
            else:
                logger.error(f"❌ Backend error: {resp.status_code} - {resp.text}")
        except Exception as e:
            logger.error(f"❌ Failed to forward to backend: {e}")


# ============================================================================
# MQTT Client Functions - Local broker integration
# ============================================================================

# Global MQTT client instance
mqtt_client = None

def on_mqtt_connect(client, userdata, flags, rc):
    """Callback when MQTT client connects to broker"""
    if rc == 0:
        logger.info(f"✅ MQTT: Connected to broker at {MQTT_BROKER_HOST}:{MQTT_BROKER_PORT}")
        # Subscribe to all configured topics
        for topic in MQTT_TOPICS:
            client.subscribe(topic)
            logger.info(f"📡 MQTT: Subscribed to topic: {topic}")
    else:
        logger.error(f"❌ MQTT: Connection failed with code {rc}")

def on_mqtt_disconnect(client, userdata, rc):
    """Callback when MQTT client disconnects"""
    if rc != 0:
        logger.warning(f"⚠️ MQTT: Unexpected disconnect (code: {rc}), will attempt reconnect")
    else:
        logger.info("MQTT: Disconnected gracefully")

def on_mqtt_message(client, userdata, msg):
    """
    Callback when MQTT message is received.
    Processes the message and adds to notifications queue (same as webhook handler).
    """
    try:
        topic = msg.topic
        payload = msg.payload.decode('utf-8')
        logger.info(f"📨 MQTT: Received message on topic '{topic}'")
        logger.debug(f"   Payload: {payload[:200]}...")
        
        # Parse JSON payload
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as e:
            logger.error(f"❌ MQTT: Invalid JSON payload: {e}")
            return
        
        # Extract classroom from topic (e.g., "classroom/1/students" -> "1")
        topic_parts = topic.split('/')
        classroom_id = None
        if len(topic_parts) >= 2 and topic_parts[0] == "classroom":
            classroom_id = topic_parts[1]
        
        # Add pi field if present in data, or try to map from topic
        if 'pi' not in data and classroom_id:
            # Try to find matching pi for this classroom number
            for pi, classroom_name in CLASSROOM_CONFIG.items():
                if classroom_id in classroom_name or f"Classroom {classroom_id}" == classroom_name:
                    data['pi'] = pi
                    break
        
        # Check if this is M2M format or needs wrapping
        if "m2m:cin" not in data and "m2m:sgn" not in data:
            # Wrap in M2M format if just receiving raw data
            # Expected format: {"info": "{\"stu12\":[0,-65]}", "timestamp": "1733745045"}
            if 'info' in data or 'con' in data:
                content = data.get('info') or data.get('con')
                timestamp = data.get('timestamp', str(int(datetime.now().timestamp())))
                pi = data.get('pi', 'unknown')
                
                # Create M2M wrapper
                data = {
                    "m2m:cin": {
                        "pi": pi,
                        "con": [content, timestamp]
                    }
                }
                logger.debug(f"   Wrapped in M2M format")
        
        # Parse using existing M2M parser
        parsed_notifications = parse_m2m_notification(data)
        
        if not parsed_notifications:
            logger.warning("   MQTT: No students parsed from message")
            return
        
        # Clean up stale location data
        cleanup_stale_location_data()
        
        # Update student_locations and queue notifications (same logic as webhook)
        from datetime import datetime as dt
        current_time = dt.now()
        
        for notification in parsed_notifications:
            student_id = notification['server_id']
            classroom = notification['classroom']
            rssi = notification['rssi']
            notifications.append(notification)
            asyncio.create_task(forward_to_backend(notification))


            # Track RSSI for this student in this classroom
            if student_id not in student_locations:
                student_locations[student_id] = {}
            
            student_locations[student_id][classroom] = {
                'rssi': rssi,
                'danger': notification['danger'],
                'timestamp': notification['timestamp'],
                'latency_ms': notification['latency_ms'],
                'pi': notification['pi'],
                'raw_data': notification['raw_data'],
                'last_update_time': current_time
            }
            logger.debug(f"   📍 MQTT: Updated location - Student {student_id} in {classroom} with RSSI {rssi}")
        
        # Queue notifications with RSSI filtering logic
        student_count = 0
        for notification in parsed_notifications:
            student_id = notification['server_id']
            classroom = notification['classroom']
            rssi = notification['rssi']
            
            # Queue logic (same as webhook handler)
            if rssi is None:
                notifications.append(notification)
                student_count += 1
                logger.debug(f"   ✅ MQTT Queued: Student {student_id} (no RSSI)")
                continue
            
            classrooms_with_rssi = {
                cr: data['rssi'] 
                for cr, data in student_locations[student_id].items() 
                if data['rssi'] is not None
            }
            
            if not classrooms_with_rssi:
                notifications.append(notification)
                student_count += 1
                logger.debug(f"   ✅ MQTT Queued: Student {student_id} (no comparison data)")
                continue
            
            # Find best classroom (highest RSSI)
            best_classroom = max(classrooms_with_rssi.items(), key=lambda x: x[1])[0]
            best_rssi = classrooms_with_rssi[best_classroom]
            rssi_diff = abs(best_rssi - rssi)
            
            if classroom == best_classroom or rssi_diff < 10:
                notifications.append(notification)
                student_count += 1
                logger.debug(f"   ✅ MQTT Queued: Student {student_id} in {classroom} (RSSI: {rssi} dBm)")
            else:
                logger.debug(f"   ⏭️ MQTT Skipped: Student {student_id} (RSSI diff: {rssi_diff} dBm)")
        
        # Maintain queue size
        while len(notifications) > MAX_NOTIFICATIONS:
            notifications.pop(0)
        
        logger.info(f"   ✅ MQTT: Processed {student_count}/{len(parsed_notifications)} students, queue size: {len(notifications)}")
        
    except Exception as e:
        logger.error(f"❌ MQTT: Error processing message: {e}", exc_info=True)

def start_mqtt_client():
    """Start MQTT client in background thread"""
    global mqtt_client
    
    if not MQTT_ENABLED:
        logger.info("ℹ️ MQTT: Disabled by configuration (MQTT_ENABLED=false)")
        return
    
    try:
        logger.info(f"🚀 MQTT: Starting client...")
        logger.info(f"   Broker: {MQTT_BROKER_HOST}:{MQTT_BROKER_PORT}")
        logger.info(f"   Topics: {MQTT_TOPICS}")
        
        # Create MQTT client
        mqtt_client = mqtt.Client(client_id=MQTT_CLIENT_ID, clean_session=True)
        
        # Set callbacks
        mqtt_client.on_connect = on_mqtt_connect
        mqtt_client.on_disconnect = on_mqtt_disconnect
        mqtt_client.on_message = on_mqtt_message
        
        # Connect to broker (non-blocking)
        mqtt_client.connect_async(MQTT_BROKER_HOST, MQTT_BROKER_PORT, keepalive=60)
        
        # Start network loop in background thread
        mqtt_client.loop_start()
        
        logger.info("✅ MQTT: Client started, connecting in background...")
        
    except Exception as e:
        logger.error(f"❌ MQTT: Failed to start client: {e}", exc_info=True)

# ============================================================================


@app.get("/listener")
async def listener_status():
    """
    Health check endpoint to verify if the listener is running.
    
    Returns:
        dict: Status message and statistics
    """
    return {
        "status": "running",
        "message": "Listener is active and ready to receive notifications",
        "notifications_count": len(notifications)
    }




def parse_m2m_notification(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Parse OneM2M (M2M) format notification and extract student data.
    
    Supports two formats:
    1. Nested: {"m2m:sgn": {"m2m:nev": {"m2m:rep": {"m2m:cin": {...}}}}}
    2. Direct: {"m2m:cin": {...}}
    
    Where con can be:
    - Array: ["info", "timestamp"]
    - String: "['{\"stu123\":0}', '1765347761']"
    
    Args:
        data: Raw M2M notification
        
    Returns:
        List of parsed student notifications
    """
    try:
        # Navigate through M2M structure (try both formats)
        cin = None
        
        # Format 1: Direct m2m:cin
        if "m2m:cin" in data:
            cin = data.get("m2m:cin", {})
            logger.info("   Detected direct m2m:cin format")
        
        # Format 2: Nested m2m:sgn -> nev -> rep -> m2m:cin
        elif "m2m:sgn" in data:
            sgn = data.get("m2m:sgn", {})
            # Keys inside sgn don't have m2m: prefix
            nev = sgn.get("nev", {})
            rep = nev.get("rep", {})
            cin = rep.get("m2m:cin", {})
            logger.info("   Detected nested m2m:sgn format")
            logger.info(f"   Navigated: sgn keys={list(sgn.keys())}, nev keys={list(nev.keys())}, rep keys={list(rep.keys())}")
        
        if not cin:
            logger.warning("No m2m:cin found in notification")
            return []
        
        # Extract classroom from pi (parent ID)
        pi = cin.get("pi", "unknown")
        classroom = CLASSROOM_CONFIG.get(pi, f"Unknown ({pi[:10]}...)")
        logger.info(f"   Classroom: {classroom} (pi: {pi})")
        
        # Extract 'con' field (can be array or string)
        con_raw = cin.get("con")
        
        if not con_raw:
            logger.warning("M2M notification missing 'con' field")
            return []
        
        # Parse 'con' field - handle both string and array formats
        logger.info(f"   con_raw type: {type(con_raw).__name__}")
        logger.info(f"   con_raw value: {repr(con_raw)[:200]}")
        
        if isinstance(con_raw, str):
            # String format: "['{\"stu123\":0}', '1765347761']"
            # Note: May have single quotes (Python style), need to convert to valid JSON
            logger.info(f"   con is string, parsing...")
            try:
                # Try parsing as-is first (in case it's valid JSON)
                con = json.loads(con_raw)
                logger.info(f"   Parsed to: {type(con).__name__} with {len(con) if isinstance(con, list) else '?'} elements")
            except json.JSONDecodeError:
                # If that fails, it might be Python-style with single quotes
                # Replace single quotes with double quotes for JSON compatibility
                logger.info(f"   First parse failed, trying with quote conversion...")
                try:
                    # Use ast.literal_eval which handles Python-style strings safely
                    import ast
                    con = ast.literal_eval(con_raw)
                    logger.info(f"   Parsed with ast.literal_eval to: {type(con).__name__}")
                except (ValueError, SyntaxError) as e:
                    logger.error(f"   Failed to parse con string: {e}")
                    return []
        else:
            # Already an array
            logger.info(f"   con is already {type(con_raw).__name__}")
            con = con_raw
        
        if not isinstance(con, list) or len(con) < 2:
            logger.warning(f"M2M notification 'con' must be array with 2 elements, got: {type(con)}")
            return []
        
        # Extract info and timestamp from con array
        info_str = con[0]  # First element: {"stu12":0,"stu123":1} or '{...}'
        timestamp_str = con[1]  # Second element: epoch time
        
        # Parse info JSON string if it's a string
        if isinstance(info_str, str):
            info_data = json.loads(info_str)
        else:
            info_data = info_str
        
        # Convert epoch timestamp to human-readable datetime and calculate latency
        try:
            timestamp_epoch = int(timestamp_str)
            timestamp_dt = datetime.fromtimestamp(timestamp_epoch)
            timestamp_formatted = timestamp_dt.strftime('%Y-%m-%d %H:%M:%S')
            
            # Calculate latency: time from ESP32 send to listener receive (in milliseconds)
            current_time_epoch = datetime.now().timestamp()
            latency_ms = int((current_time_epoch - timestamp_epoch) * 1000)
            logger.info(f"   Latency: {latency_ms}ms (ESP32→ctop→listener)")
        except (ValueError, TypeError):
            timestamp_formatted = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            latency_ms = None
            logger.warning(f"Could not parse timestamp: {timestamp_str}, using current time")
        
        # Parse each student from info
        # New format: "stu12":[0,-65] where 0=danger, -65=RSSI
        parsed_notifications = []
        for student_id_str, status_data in info_data.items():
            # Extract numeric ID from "stu12" -> 12, "stu123" -> 123
            if student_id_str.startswith("stu"):
                try:
                    student_id = int(student_id_str[3:])  # Remove "stu" prefix
                except ValueError:
                    logger.warning(f"Could not parse student ID from: {student_id_str}")
                    continue
            else:
                logger.warning(f"Invalid student ID format: {student_id_str}")
                continue
            
            # Parse status_data which can be:
            # - Array: [danger, rssi] (new format)
            # - Integer: danger only (old format)
            if isinstance(status_data, list) and len(status_data) >= 2:
                danger_status = int(status_data[0])
                rssi = int(status_data[1])
            elif isinstance(status_data, (int, str)):
                # Old format compatibility
                danger_status = int(status_data)
                rssi = None
            else:
                logger.warning(f"Invalid status data format for {student_id_str}: {status_data}")
                continue
            
            # Create notification for this student
            notification = {
                "server_id": student_id,
                "danger": danger_status,  # 0 = safe, 1 = danger
                "rssi": rssi,  # Signal strength (e.g., -65 dBm)
                "classroom": classroom,  # Classroom name
                "pi": pi,  # Parent ID for reference
                "timestamp": timestamp_formatted,
                "latency_ms": latency_ms,  # ESP32→ctop→listener latency
                "raw_data": data  # Keep original M2M data for reference
            }
            parsed_notifications.append(notification)
            logger.info(f"   Parsed: Student {student_id} in {classroom} - Danger: {danger_status}, RSSI: {rssi}")
        
        return parsed_notifications
        
    except Exception as e:
        logger.error(f"Error parsing M2M notification: {e}")
        return []


@app.post("/listener")
async def receive_notification(request: Request):
    """
    Receives subscription notifications from CoAP/MQTT.
    
    Supports two formats:
    
    1. OneM2M (M2M) format:
    {
      "m2m:sgn": {
        "m2m:nev": {
          "m2m:rep": {
            "m2m:cin": {
              "con": ["{\"stu12\":0,\"stu123\":1}", "1733745045"]
            }
          }
        }
      }
    }
    
    2. Legacy direct format:
    {
        "server_id": 1,
        "danger": 0
    }

    Args:
        request (Request): The request object containing the notification data.

    Returns:
        dict: Acknowledgment message.
    """
    try:
        data = await request.json()
        logger.info(f"📨 Received notification")
        logger.info(f"   Raw data keys: {list(data.keys())}")
        logger.info(f"   Full data: {json.dumps(data, indent=2)[:500]}...")
        
        # Check if this is M2M format (direct or nested)
        if "m2m:cin" in data or "m2m:sgn" in data:
            logger.info("   Detected OneM2M format, parsing...")
            parsed_notifications = parse_m2m_notification(data)
            
            if not parsed_notifications:
                logger.warning("   No students parsed from M2M notification")
                return {
                    "status": "error",
                    "message": "Could not parse M2M notification format",
                    "received_at": datetime.utcnow().isoformat() + 'Z'
                }
            
            # Clean up stale location data before processing
            cleanup_stale_location_data()
            
            # Update student_locations with RSSI data for each student
            from datetime import datetime as dt
            current_time = dt.now()
            
            for notification in parsed_notifications:
                student_id = notification['server_id']
                classroom = notification['classroom']
                rssi = notification['rssi']
                
                # Track RSSI for this student in this classroom with timestamp
                if student_id not in student_locations:
                    student_locations[student_id] = {}
                
                student_locations[student_id][classroom] = {
                    'rssi': rssi,
                    'danger': notification['danger'],
                    'timestamp': notification['timestamp'],
                    'latency_ms': notification['latency_ms'],
                    'pi': notification['pi'],
                    'raw_data': notification['raw_data'],
                    'last_update_time': current_time
                }
                logger.debug(f"   📍 Updated location data: Student {student_id} in {classroom} with RSSI {rssi}")
            
            # Determine best classroom for each student and queue ALL valid notifications
            # Strategy: Queue notification from best classroom + keep updating same student frequently
            student_count = 0
            for notification in parsed_notifications:
                student_id = notification['server_id']
                classroom = notification['classroom']
                rssi = notification['rssi']
                notifications.append(notification)
                asyncio.create_task(forward_to_backend(notification))


                # If RSSI is None, queue anyway (no filtering possible)
                if rssi is None:
                    notifications.append(notification)
                    student_count += 1
                    logger.debug(f"   ✅ Queued: Student {student_id} in {classroom} (no RSSI, default queue)")
                    continue
                
                # Get all classrooms with valid RSSI for this student
                classrooms_with_rssi = {
                    cr: data['rssi'] 
                    for cr, data in student_locations[student_id].items() 
                    if data['rssi'] is not None
                }
                
                if not classrooms_with_rssi:
                    # No RSSI data, queue anyway
                    notifications.append(notification)
                    student_count += 1
                    logger.debug(f"   ✅ Queued: Student {student_id} in {classroom} (no RSSI comparison data)")
                    continue
                
                # Find best classroom (highest RSSI = closest to 0)
                best_classroom = max(classrooms_with_rssi.items(), key=lambda x: x[1])[0]
                best_rssi = classrooms_with_rssi[best_classroom]
                
                # Queue if this is the best classroom OR if RSSI difference is small (< 10 dBm)
                # This prevents students from disappearing when RSSI fluctuates
                rssi_diff = abs(best_rssi - rssi)
                
                if classroom == best_classroom:
                    notifications.append(notification)
                    student_count += 1
                    logger.debug(f"   ✅ Queued: Student {student_id} in {classroom} (Best RSSI: {rssi} dBm)")
                elif rssi_diff < 10:
                    # RSSI is close enough, queue to prevent timeout
                    notifications.append(notification)
                    student_count += 1
                    logger.debug(f"   ✅ Queued: Student {student_id} in {classroom} (RSSI: {rssi} dBm, close to best {best_classroom}: {best_rssi} dBm)")
                else:
                    logger.debug(f"   ⏭️  Skipped: Student {student_id} in {classroom} (RSSI: {rssi} dBm, Best: {best_classroom} with {best_rssi} dBm, diff: {rssi_diff} dBm)")
            
            # Maintain queue size
            while len(notifications) > MAX_NOTIFICATIONS:
                removed = notifications.pop(0)
                logger.debug(f"Queue full, removed oldest notification")
            
            return {
                "status": "success",
                "message": f"M2M notification parsed, {student_count} students queued",
                "students_parsed": len(parsed_notifications),
                "students_queued": student_count,
                "received_at": datetime.utcnow().isoformat() + 'Z',
                "queue_size": len(notifications)
            }
        
        # Legacy format (direct server_id/danger)
        else:
            # Enrich notification with timestamp if not present
            if 'timestamp' not in data:
                data['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            # Store the data in memory queue
            notifications.append(data)

            # Maintain queue size
            if len(notifications) > MAX_NOTIFICATIONS:
                removed = notifications.pop(0)
                logger.debug(f"Queue full, removed oldest notification")

            return {
                "status": "success",
            "message": "Notification received successfully",
            "queue_size": len(notifications)
        }

    except Exception as e:
        logger.error(f"❌ Error processing notification: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid notification format: {str(e)}"
        )


@app.get("/notifications")
async def get_all_notifications():
    """
    Fetch all received notifications.

    Returns:
        dict: A list of all received notifications with metadata.
    """
    return {
        "count": len(notifications),
        "notifications": notifications
    }


@app.get("/notifications/latest")
async def get_latest_notification():
    """
    Fetch and remove the latest notification (consume pattern).
    This ensures the dashboard poller gets all notifications one by one.

    Returns:
        dict: The most recent notification or None if no notifications exist.
    """
    if not notifications:
        return {"notification": None, "message": "No notifications in queue"}
    
    # Pop the first notification (FIFO - First In First Out)
    latest = notifications.pop(0)
    logger.info(f"📤 Served notification for Student {latest.get('server_id')}, {len(notifications)} remaining in queue")
    
    return {
        "notification": latest,
        "timestamp": latest.get('timestamp', 'unknown'),
        "queue_size": len(notifications)
    }


@app.get("/notifications/clear")
async def clear_notifications():
    """
    Clear all stored notifications (reset queue).

    Returns:
        dict: Confirmation message with cleared count.
    """
    count = len(notifications)
    notifications.clear()
    logger.info(f"🔄 Cleared {count} notifications from queue")
    return {
        "message": f"Cleared {count} notifications",
        "count": count
    }


@app.get("/notifications/count")
async def get_notification_count():
    """
    Get the current count of queued notifications.

    Returns:
        dict: Current queue size.
    """
    return {
        "count": len(notifications),
        "max_size": MAX_NOTIFICATIONS
    }


@app.post("/notifications/pop")
async def pop_notification():
    """
    Pop and return the oldest notification from the queue.
    Used by Flask app to fetch notifications one by one.

    Returns:
        dict: The oldest notification or None if queue is empty.
    """
    if not notifications:
        return {
            "notification": None,
            "message": "Queue is empty"
        }
    
    notification = notifications.pop(0)
    logger.info(f"📤 Popped notification, {len(notifications)} remaining in queue")
    return {
        "notification": notification,
        "remaining_count": len(notifications)
    }


@app.post("/notifications/peek")
async def peek_notification():
    """
    Peek at the oldest notification without removing it.
    Useful for non-destructive reading.

    Returns:
        dict: The oldest notification or None if queue is empty.
    """
    if not notifications:
        return {
            "notification": None,
            "message": "Queue is empty"
        }
    
    notification = notifications[0]
    return {
        "notification": notification,
        "queue_position": 1,
        "total_in_queue": len(notifications)
    }


if __name__ == "__main__":
    logger.info("🚀 Starting IoT Listener Service...")
    logger.info("📍 HTTP Webhook: http://0.0.0.0:8018/listener")
    logger.info("📍 View notifications: http://localhost:8018/notifications")
    
    # Start MQTT client for local broker integration
    start_mqtt_client()
    
    logger.info("📍 Starting HTTP server...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8018,
        log_level="info"
    )

