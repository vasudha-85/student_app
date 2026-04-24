"""
Serial Reader Module for ESP32 BLE Monitor
Reads serial data from ESP32 and parses student notifications
"""
import serial
import serial.tools.list_ports
import json
import re
import threading
import time
from typing import Callable, Optional, Dict, Any


class SerialReader:
    def __init__(self, port: Optional[str] = None, baudrate: int = 115200):
        """
        Initialize serial reader
        
        Args:
            port: Serial port path (e.g., '/dev/ttyUSB0', 'COM3')
            baudrate: Serial communication speed (default: 115200)
        """
        self.port = port
        self.baudrate = baudrate
        self.serial_connection: Optional[serial.Serial] = None
        self.is_running = False
        self.thread: Optional[threading.Thread] = None
        self.callbacks = {
            'notification': [],
            'server_found': [],
            'connection': [],
            'error': []
        }
        
    @staticmethod
    def list_available_ports():
        """List only connected serial ports (that can be opened)"""
        ports = serial.tools.list_ports.comports()
        available = []
        for port in ports:
            try:
                # Try to open the port briefly to verify it's actually available
                test_conn = serial.Serial(port.device, timeout=0.1)
                test_conn.close()
                available.append({"port": port.device, "description": port.description})
            except (OSError, serial.SerialException):
                # Port exists but can't be opened (permissions or in use)
                pass
        return available
    
    def connect(self) -> bool:
        """
        Connect to the serial port
        
        Returns:
            bool: True if connected successfully, False otherwise
        """
        try:
            if self.serial_connection and self.serial_connection.is_open:
                self.serial_connection.close()
            
            self.serial_connection = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=1
            )
            time.sleep(2)  # Wait for connection to stabilize
            print(f"✓ Connected to {self.port} at {self.baudrate} baud")
            return True
        except Exception as e:
            print(f"✗ Failed to connect to {self.port}: {e}")
            self._trigger_callback('error', {'type': 'connection', 'message': str(e)})
            return False
    
    def disconnect(self):
        """Disconnect from serial port"""
        self.stop()
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.close()
            print("✓ Disconnected from serial port")
    
    def on(self, event: str, callback: Callable):
        """
        Register a callback for an event
        
        Args:
            event: Event name ('notification', 'server_found', 'connection', 'error')
            callback: Function to call when event occurs
        """
        if event in self.callbacks:
            self.callbacks[event].append(callback)
    
    def _trigger_callback(self, event: str, data: Any):
        """Trigger all callbacks for an event"""
        for callback in self.callbacks.get(event, []):
            try:
                callback(data)
            except Exception as e:
                print(f"Error in callback: {e}")
    
    def _parse_line(self, line: str):
        """Parse a line from serial output and extract relevant data"""
        line = line.strip()
        
        # NEW FORMAT: Parse "Server X Data: Y" format
        # Example: "Server 1 Data: 1" (danger) or "Server 2 Data: 0" (safe)
        server_match = re.search(r'Server\s+(\d+)\s+Data:\s+(\d+)', line, re.IGNORECASE)
        if server_match:
            try:
                server_id = int(server_match.group(1))
                danger_status = int(server_match.group(2))
                
                # Trigger callback with server ID and danger status
                # Student details will be fetched from Excel by the app
                self._trigger_callback('notification', {
                    'server_id': server_id,
                    'danger': danger_status
                })
                return  # Successfully processed
            except Exception as e:
                pass  # Silently ignore parsing errors
        
        # LEGACY FORMAT: Parse JSON notifications (kept for backward compatibility)
        if "Received JSON:" in line or "{" in line:
            try:
                # Try to extract JSON with better pattern matching
                # Look for a complete JSON object with braces
                json_match = re.search(r'\{[^{}]*"name"[^{}]*"roll"[^{}]*"class"[^{}]*"section"[^{}]*"mobile"[^{}]*"danger"[^{}]*\}', line)
                
                if json_match:
                    json_str = json_match.group(0)
                    
                    # Clean up the JSON string
                    json_str = json_str.strip()
                    
                    # Try to parse JSON
                    try:
                        data = json.loads(json_str)
                        
                        # Validate required fields
                        required_fields = ['name', 'roll', 'class', 'section', 'mobile', 'danger']
                        missing_fields = [field for field in required_fields if field not in data]
                        
                        if missing_fields:
                            return  # Silently skip incomplete data
                        
                        # Trigger callback with validated data
                        self._trigger_callback('notification', data)
                        return  # Successfully processed
                        
                    except json.JSONDecodeError:
                        pass  # Try alternative extraction below
                
                # Alternative: Try simpler extraction if above fails
                if "Received JSON:" in line:
                    json_match = re.search(r'Received JSON:\s*(\{.*?\})', line)
                    if json_match:
                        json_str = json_match.group(1)
                        try:
                            data = json.loads(json_str)
                            
                            # Validate required fields
                            required_fields = ['name', 'roll', 'class', 'section', 'mobile', 'danger']
                            if all(field in data for field in required_fields):
                                self._trigger_callback('notification', data)
                                return
                        except json.JSONDecodeError:
                            pass
                        
            except Exception as e:
                pass  # Silently ignore parsing errors
        
        # Parse server found events
        elif "New BLE Server Found" in line:
            self._trigger_callback('server_found', {'message': 'New BLE server detected'})
        
        # Parse connection events
        elif "Connecting to server #" in line:
            match = re.search(r'server #(\d+)', line)
            if match:
                server_num = int(match.group(1))
                self._trigger_callback('connection', {
                    'status': 'connecting',
                    'server': server_num
                })
        
        elif "✔ Connected!" in line or "Connected!" in line:
            self._trigger_callback('connection', {'status': 'connected'})
        
        # Parse server count
        elif "Servers found:" in line:
            match = re.search(r'Servers found: (\d+)', line)
            if match:
                count = int(match.group(1))
                self._trigger_callback('connection', {
                    'status': 'scan_complete',
                    'count': count
                })
    
    def _read_loop(self):
        """Main reading loop (runs in separate thread)"""
        print("📖 Started reading serial data...")
        buffer = ""
        consecutive_buffer_errors = 0
        last_buffer_error_time = 0
        
        while self.is_running:
            try:
                # Check if serial connection is valid before reading
                if not self.serial_connection or not self.serial_connection.is_open:
                    time.sleep(0.1)
                    continue
                
                # Read all available data without delay to avoid missing data
                if self.serial_connection.in_waiting:
                    try:
                        # Read all available bytes
                        bytes_to_read = self.serial_connection.in_waiting
                        data = self.serial_connection.read(bytes_to_read)
                        if data:
                            decoded = data.decode('utf-8', errors='ignore')
                            buffer += decoded
                            
                            # Process all complete lines immediately
                            while '\n' in buffer:
                                line, buffer = buffer.split('\n', 1)
                                if line.strip():
                                    self._parse_line(line)
                            
                            consecutive_buffer_errors = 0  # Reset on successful read
                            # If we read data, check immediately for more (don't sleep)
                            continue
                        else:
                            # Empty read - buffer timing issue
                            consecutive_buffer_errors += 1
                            time.sleep(0.001)  # Very short delay to let buffer fill
                    except Exception as read_error:
                        error_msg = str(read_error)
                        # Suppress repetitive "device reports readiness" errors
                        if 'device reports readiness' in error_msg or 'returned no data' in error_msg:
                            consecutive_buffer_errors += 1
                            current_time = time.time()
                            # Only log once per 5 seconds for buffer errors
                            if current_time - last_buffer_error_time > 5:
                                print(f"⚠️ Buffer timing issue (suppressing repeated messages)")
                                last_buffer_error_time = current_time
                            time.sleep(0.01)  # Small delay after buffer error
                        else:
                            # Log other types of read errors normally
                            print(f"Error reading serial data: {read_error}")
                            self._trigger_callback('error', {'type': 'read', 'message': error_msg})
                            time.sleep(0.1)
                        continue
                
                # Only sleep if no data was available
                time.sleep(0.01)  # 10ms polling - balanced between responsiveness and CPU usage
                
            except Exception as e:
                # Only log error if we're still supposed to be running
                if self.is_running and self.serial_connection:
                    print(f"Error reading serial data: {e}")
                    self._trigger_callback('error', {'type': 'read', 'message': str(e)})
                time.sleep(1)
    
    def start(self) -> bool:
        """
        Start reading from serial port in background thread
        
        Returns:
            bool: True if started successfully, False otherwise
        """
        if not self.serial_connection or not self.serial_connection.is_open:
            if not self.connect():
                return False
        
        if self.is_running:
            print("⚠ Serial reader already running")
            return True
        
        self.is_running = True
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()
        return True
    
    def stop(self):
        """Stop reading from serial port"""
        self.is_running = False
        if self.thread:
            self.thread.join(timeout=2)
        print("✓ Serial reader stopped")


# Test/Demo mode for when no serial device is connected
class DemoSerialReader(SerialReader):
    """Demo version that simulates serial data for testing"""
    
    def __init__(self):
        super().__init__()
        self.demo_data = [
            {"name": "Suresh", "roll": 456, "class": "9", "section": "A", "mobile": "9123456780", "danger": False},
            {"name": "Vivek", "roll": 123, "class": "10", "section": "B", "mobile": "9876543210", "danger": False},
            {"name": "Priya", "roll": 789, "class": "9", "section": "B", "mobile": "9111222333", "danger": False},
        ]
        self.demo_index = 0
    
    def connect(self) -> bool:
        print("✓ Demo mode activated (no real serial connection)")
        return True
    
    def _read_loop(self):
        """Simulate serial data"""
        print("📖 Started demo mode - simulating serial data...")
        
        # Simulate initial scan
        time.sleep(1)
        self._trigger_callback('connection', {'status': 'scan_complete', 'count': 0})
        time.sleep(2)
        self._trigger_callback('server_found', {'message': 'New BLE server detected'})
        time.sleep(0.5)
        self._trigger_callback('server_found', {'message': 'New BLE server detected'})
        time.sleep(1)
        self._trigger_callback('connection', {'status': 'connecting', 'server': 1})
        time.sleep(0.5)
        self._trigger_callback('connection', {'status': 'connected'})
        time.sleep(0.3)
        self._trigger_callback('connection', {'status': 'connecting', 'server': 2})
        time.sleep(0.5)
        self._trigger_callback('connection', {'status': 'connected'})
        
        # Simulate periodic notifications
        while self.is_running:
            for student in self.demo_data:
                if not self.is_running:
                    break
                
                # Randomly set danger flag (10% chance)
                import random
                student_copy = student.copy()
                student_copy['danger'] = random.random() < 0.15
                
                self._trigger_callback('notification', student_copy)
                time.sleep(3)  # Send notification every 3 seconds


if __name__ == "__main__":
    # Test the serial reader
    print("Available serial ports:")
    ports = SerialReader.list_available_ports()
    for i, port_info in enumerate(ports):
        print(f"  {i + 1}. {port_info['port']} - {port_info['description']}")
    
    # Use demo mode for testing
    print("\nStarting in demo mode...")
    reader = DemoSerialReader()
    
    def on_notification(data):
        print(f"📨 Notification: {data['name']} - Danger: {data['danger']}")
    
    def on_server_found(data):
        print(f"📡 {data['message']}")
    
    def on_connection(data):
        print(f"🔗 Connection: {data}")
    
    reader.on('notification', on_notification)
    reader.on('server_found', on_server_found)
    reader.on('connection', on_connection)
    
    reader.start()
    
    try:
        print("\nPress Ctrl+C to stop...")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\nStopping...")
        reader.stop()
        reader.disconnect()
