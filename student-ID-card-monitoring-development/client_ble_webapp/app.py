"""Flask Application for Classroom BLE Monitor Dashboard
Real-time monitoring of student data from ESP32 BLE devices or IoT listener
"""
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from datetime import datetime
import pytz
import sys
import os

# Import our student loader and listener poller
from student_loader import get_student_loader
from data_fetcher import get_listener_poller

# Set IST timezone
IST = pytz.timezone('Asia/Kolkata')

app = Flask(__name__)
app.config['SECRET_KEY'] = 'classroom_ble_monitor_secret_key_2025'
CORS(app)
# Force threading async mode to avoid eventlet/ssl issues in some environments
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize student data loader
student_loader = get_student_loader('students.xlsx')

# Global state
active_students = {}  # Store active students by their unique ID
student_history = []  # Store all student updates as history log (max 100)
connection_status = {
    'listener_active': True,
    'last_update': None
}
recent_alerts = []  # Store recent danger alerts
serial_reader = None
serial_monitor_thread = None
listener_poller = None  # For IoT listener polling
STUDENT_TIMEOUT = 60  # Remove students after 60 seconds of no updates (increased for reliability)

# Listener Configuration (CoAP/MQTT via listener service) - FORCED MODE
USE_LISTENER = True  # Always use listener mode
LISTENER_URL = os.getenv('LISTENER_URL', 'http://localhost:8018')  # Listener service URL
LISTENER_POLL_INTERVAL = float(os.getenv('LISTENER_POLL_INTERVAL', '0.2'))  # Poll every 0.2 seconds (optimized)


def get_student_id(student_data):
    """Generate unique student ID from roll number and name"""
    return f"{student_data['roll']}_{student_data['name']}"


def cleanup_inactive_students():
    """Remove students who haven't sent updates in STUDENT_TIMEOUT seconds"""
    try:
        current_time = datetime.now(IST)
        inactive_students = []
        
        for student_id, student in list(active_students.items()):
            last_seen = datetime.strptime(student['last_seen'], '%Y-%m-%d %H:%M:%S')
            # Make last_seen timezone-aware
            last_seen = IST.localize(last_seen)
            time_diff = (current_time - last_seen).total_seconds()
            
            if time_diff > STUDENT_TIMEOUT:
                inactive_students.append(student_id)
        
        # Remove inactive students
        for student_id in inactive_students:
            student = active_students.pop(student_id)
            print(f"🗑️  Removed inactive student: {student['name']} (last seen {STUDENT_TIMEOUT}s ago)")
            # Emit removal event to update frontend
            socketio.emit('student_removed', {'id': student_id}, namespace='/')
    
    except Exception as e:
        print(f"❌ Error cleaning up inactive students: {e}")





def process_student_data(data):
    """Process student data and emit updates"""
    try:
        student_id = get_student_id(data)
        timestamp = datetime.now(IST).strftime('%Y-%m-%d %H:%M:%S')
        
        # Convert danger to boolean if it's a string or int
        danger_flag = data['danger']
        if isinstance(danger_flag, str):
            danger_flag = danger_flag.lower() in ['true', '1', 'yes']
        elif isinstance(danger_flag, int):
            danger_flag = danger_flag == 1
        else:
            danger_flag = bool(danger_flag)
        
        # Check if this is actually a new update
        existing_student = active_students.get(student_id)
        is_new_student = existing_student is None
        danger_changed = False
        should_emit = False
        
        if existing_student:
            # Check if danger status changed
            danger_changed = existing_student['danger'] != danger_flag
        else:
            is_new_student = True
            danger_changed = False
        
        # Always emit for minimum latency
        should_emit = True
        
        # Update or add student (ALWAYS update to refresh last_seen timestamp)
        active_students[student_id] = {
            'id': student_id,
            'name': str(data['name']),
            'roll': str(data['roll']),
            'class': str(data['class']),
            'section': str(data['section']),
            'mobile': str(data['mobile']),
            'danger': danger_flag,
            'last_seen': timestamp,
            'latency_ms': data.get('latency_ms'),  # Store latency if available
            'classroom': data.get('classroom'),  # Classroom location
            'rssi': data.get('rssi')  # Signal strength
        }
        
        # Add to history log - ONLY log danger events
        if danger_flag:
            history_entry = {
                'timestamp': timestamp,
                'name': str(data['name']),
                'roll': str(data['roll']),
                'danger': danger_flag,
                'status': 'DANGER',
                'latency_ms': data.get('latency_ms'),  # Include latency in history
                'classroom': data.get('classroom'),  # Include classroom
                'rssi': data.get('rssi')  # Include RSSI
            }
            student_history.insert(0, history_entry)
            # Keep only last 100 entries
            if len(student_history) > 100:
                student_history.pop()
        
        # Track danger alerts (only when danger flag becomes true)
        if danger_flag and (is_new_student or danger_changed):
            alert = {
                'student_id': student_id,
                'name': str(data['name']),
                'roll': str(data['roll']),
                'timestamp': timestamp
            }
            recent_alerts.insert(0, alert)
            # Keep only last 20 alerts
            if len(recent_alerts) > 20:
                recent_alerts.pop()
            
            # Emit danger alert to all connected clients
            print(f"🚨 DANGER ALERT for {data['name']} (Roll: {data['roll']})")
            try:
                socketio.emit('danger_alert', alert, namespace='/')
            except Exception as e:
                print(f"   ❌ Error emitting danger alert: {e}")
        
        # Emit immediately for minimum latency
        socketio.emit('student_update', active_students[student_id], namespace='/')
        
        # Minimal logging for performance
        if is_new_student:
            print(f"📨 NEW: {data['name']} - Danger: {danger_flag}")
        elif danger_changed:
            print(f"🔄 {data['name']} - {'DANGER' if danger_flag else 'SAFE'}")
        
        # Clean up inactive students (no updates for STUDENT_TIMEOUT seconds)
        cleanup_inactive_students()
        
    except KeyError as e:
        print(f"Error processing notification: Missing key {e}")
        print(f"Received data: {data}")
    except Exception as e:
        print(f"Error processing notification: {e}")
        print(f"Received data: {data}")


def on_server_found(data):
    """Handle listener discovery (no longer used)"""
    pass


def on_connection(data):
    """Handle connection events (no longer used)"""
    pass


def on_error(data):
    """Handle errors (no longer used)"""
    pass


def on_listener_notification(data):
    """Handle notification from IoT listener service"""
    try:
        # Check if data has server_id format (new format)
        if 'server_id' in data:
            server_id = data['server_id']
            danger_status = data.get('danger', 0)
            
            # Lookup student from Excel
            student_info = student_loader.get_student(server_id)
            if student_info is None:
                print(f"⚠️ No student found for Server ID {server_id} in Excel")
                return
            
            # Merge listener data with Excel data
            full_data = {
                'name': student_info['name'],
                'roll': student_info['roll'],
                'class': student_info['class'],
                'section': student_info['section'],
                'mobile': student_info['mobile'],
                'danger': danger_status,
                'latency_ms': data.get('latency_ms'),  # Pass through latency from listener
                'classroom': data.get('classroom'),  # Pass classroom from listener
                'rssi': data.get('rssi')  # Pass RSSI from listener
            }
            
            classroom_info = f" in {data.get('classroom')}" if data.get('classroom') else ""
            rssi_info = f" RSSI: {data.get('rssi')}dBm" if data.get('rssi') is not None else ""
            print(f"🌐 Data from listener: Server {server_id} Data: {danger_status}{classroom_info}{rssi_info} Latency: {data.get('latency_ms')}ms")
            process_student_data(full_data)
        
        else:
            print(f"⚠️ Unknown listener data format: {data}")
    
    except Exception as e:
        print(f"❌ Error processing listener notification: {e}")


def on_listener_error(error_data):
    """Handle listener polling errors"""
    print(f"⚠️ Listener error: {error_data}")
    socketio.emit('listener_error', error_data, namespace='/')


def on_connection(data):
    """Handle connection events"""
    if data['status'] == 'connected':
        connection_status['servers_connected'] += 1
    elif data['status'] == 'scan_complete':
        connection_status['scanning'] = False
    
    connection_status['last_update'] = datetime.now(IST).strftime('%Y-%m-%d %H:%M:%S')
    socketio.emit('connection_status', connection_status, namespace='/')
    print(f"🔗 Connection: {data}")


def on_error(data):
    """Handle errors"""
    socketio.emit('error', data, namespace='/')
    print(f"❌ Error: {data}")


@app.route('/')
def index():
    """Redirect to listener dashboard"""
    return render_template('dashboard.html')


@app.route('/offline')
def offline():
    """Render the offline dashboard (client-side Web Serial API)"""
    return render_template('dashboard_offline.html')


@app.route('/api/students')
def get_students():
    """API endpoint to get all active students"""
    return jsonify({
        'students': list(active_students.values()),
        'count': len(active_students)
    })


@app.route('/api/students/excel')
def get_excel_students():
    """API endpoint to get all students from Excel file"""
    all_students = student_loader.get_all_students()
    return jsonify({
        'students': list(all_students.values()),
        'count': len(all_students)
    })


@app.route('/api/students/reload', methods=['POST'])
def reload_students():
    """API endpoint to reload student data from Excel file"""
    try:
        student_loader.reload()
        return jsonify({
            'success': True,
            'message': f'Reloaded {student_loader.student_count()} students',
            'count': student_loader.student_count()
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/alerts')
def get_alerts():
    """API endpoint to get recent alerts"""
    return jsonify({
        'alerts': recent_alerts,
        'count': len(recent_alerts)
    })


@app.route('/api/history')
def get_history():
    """API endpoint to get student update history"""
    return jsonify({
        'history': student_history,
        'count': len(student_history)
    })


@app.route('/api/students/classroom/<classroom_name>')
def get_students_by_classroom(classroom_name):
    """API endpoint to get students filtered by classroom"""
    filtered_students = {
        student_id: student_data 
        for student_id, student_data in active_students.items()
        if student_data.get('classroom') == classroom_name
    }
    return jsonify({
        'classroom': classroom_name,
        'students': filtered_students,
        'count': len(filtered_students)
    })


@app.route('/api/classrooms')
def get_classrooms():
    """API endpoint to get list of all active classrooms"""
    classrooms = set()
    for student_data in active_students.values():
        if student_data.get('classroom'):
            classrooms.add(student_data.get('classroom'))
    return jsonify({
        'classrooms': sorted(list(classrooms))
    })


@app.route('/api/status')
def get_status():
    """API endpoint to get connection status"""
    status = connection_status.copy()
    
    # Add listener health if enabled
    if USE_LISTENER and listener_poller:
        status['listener_health'] = listener_poller.get_health()
    
    return jsonify(status)


@app.route('/api/listener/status')
def get_listener_status():
    """API endpoint to get listener service status"""
    if listener_poller:
        health = listener_poller.get_health()
        return jsonify({
            'status': health.get('status'),
            'listener_url': LISTENER_URL,
            'poll_interval': LISTENER_POLL_INTERVAL,
            'queue_size': health.get('queue_size', 0)
        })
    return jsonify({'status': 'not_initialized', 'listener_url': LISTENER_URL}), 500


@app.route('/api/listener/notifications', methods=['GET'])
def get_listener_notifications():
    """API endpoint to get notifications from listener queue"""
    if listener_poller:
        return jsonify({
            'notifications': listener_poller.get_notifications(),
            'count': listener_poller.get_queue_size()
        })
    return jsonify({'notifications': [], 'count': 0})


@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print('🔌 Client connected')
    # Send current state to newly connected client
    # Only send students and connection status, not old alerts
    emit('initial_state', {
        'students': list(active_students.values()),
        'alerts': [],  # Don't send old alerts on page refresh
        'connection': connection_status
    })


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print('🔌 Client disconnected')


@socketio.on('request_refresh')
def handle_refresh():
    """Handle refresh request from client"""
    emit('initial_state', {
        'students': list(active_students.values()),
        'alerts': [],  # Don't send old alerts on manual refresh
        'connection': connection_status
    })


def initialize_serial_reader():
    """Initialize and start the serial reader"""
    global serial_reader, serial_monitor_thread, last_connected_port
    
    try:
        if USE_DEMO_MODE:
            print("🎭 Starting in DEMO mode...")
            serial_reader = DemoSerialReader()
            connection_status['serial_connected'] = True
            connection_status['serial_port'] = 'Demo Mode'
        else:
            print(f"📱 Connecting to ESP32 on {SERIAL_PORT}...")
            serial_reader = SerialReader(port=SERIAL_PORT, baudrate=BAUDRATE)
            connection_status['serial_port'] = SERIAL_PORT
        
        # Register callbacks
        serial_reader.on('notification', on_notification)
        serial_reader.on('server_found', on_server_found)
        serial_reader.on('connection', on_connection)
        serial_reader.on('error', on_error)
        
        # Start reading
        if serial_reader.start():
            print("✅ Serial reader started successfully")
            connection_status['serial_connected'] = True
            connection_status['last_update'] = datetime.now(IST).strftime('%Y-%m-%d %H:%M:%S')
            last_connected_port = SERIAL_PORT  # Remember successful connection
            socketio.emit('connection_status', connection_status, namespace='/')
            
            # Start monitoring thread only once
            if serial_monitor_thread is None or not serial_monitor_thread.is_alive():
                import threading
                serial_monitor_thread = threading.Thread(target=monitor_serial_connection, daemon=True)
                serial_monitor_thread.start()
            return True
        else:
            print("❌ Failed to start serial reader")
            connection_status['serial_connected'] = False
            socketio.emit('connection_status', connection_status, namespace='/')
            return False
            
    except Exception as e:
        print(f"❌ Error initializing serial reader: {e}")
        connection_status['serial_connected'] = False
        socketio.emit('connection_status', connection_status, namespace='/')
        return False


def initialize_listener():
    """Initialize and start the listener poller"""
    global listener_poller
    
    if not USE_LISTENER:
        print("⚠️ Listener polling is disabled (USE_LISTENER=false)")
        return False
    
    try:
        print(f"🌐 Initializing listener poller (URL: {LISTENER_URL})...")
        listener_poller = get_listener_poller(
            listener_url=LISTENER_URL,
            poll_interval=LISTENER_POLL_INTERVAL,
            enabled=True
        )
        
        # Register callbacks
        listener_poller.on('notification', on_listener_notification)
        listener_poller.on('error', on_listener_error)
        
        # Start polling
        listener_poller.start()
        
        print("✅ Listener poller started successfully")
        socketio.emit('connection_status', connection_status, namespace='/')
        return True
        
    except Exception as e:
        print(f"❌ Error initializing listener: {e}")
        return False


def cleanup():
    """Cleanup function to stop listener"""
    global listener_poller
    
    if listener_poller:
        listener_poller.stop()
        print("🛑 Listener poller stopped")


if __name__ == '__main__':
    print("=" * 50)
    print("🏫 Classroom BLE Monitor Dashboard")
    print("=" * 50)
    
    # Always use listener mode (serial removed)
    print(f"\n🌐 Mode: IoT Listener (receiving from {LISTENER_URL})")
    print(f"   Poll Interval: {LISTENER_POLL_INTERVAL}s")
    
    try:
        # Initialize listener
        initialize_listener()
        
        # Check if SSL certificates exist
        import socket
        cert_file = 'cert.pem'
        key_file = 'key.pem'
        use_ssl = os.path.exists(cert_file) and os.path.exists(key_file)
        
        # Get local IP
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        
        # Start Flask-SocketIO server
        print("\n🌐 Starting web server...")
        if use_ssl:
            print(f"📍 Dashboard URL (HTTPS): https://{local_ip}:5000")
            print(f"📍 Dashboard URL (HTTPS): https://localhost:5000")
            print("⚠️  You may see a security warning - click 'Advanced' and proceed")
            print("🔐 HTTPS enabled (required for Web Serial API over network)")
        else:
            print(f"📍 Dashboard URL: http://{local_ip}:5000")
            print(f"📍 Dashboard URL: http://localhost:5000")
            print("⚠️  Web Serial API only works on localhost without HTTPS")
        print("🔄 Press Ctrl+C to stop\n")
        
        if use_ssl:
            socketio.run(app, debug=True, host='0.0.0.0', port=5000, 
                        ssl_context=(cert_file, key_file), allow_unsafe_werkzeug=True)
        else:
            socketio.run(app, debug=True, host='0.0.0.0', port=5000, allow_unsafe_werkzeug=True)
        
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down...")
    finally:
        cleanup()
