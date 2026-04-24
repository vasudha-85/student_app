"""
Configuration file for Classroom BLE Monitor
Set environment variables or edit this file to configure the application
"""
import os

# ============================================================================
# DATA SOURCE CONFIGURATION
# ============================================================================

# Choose data source: 'listener' for CoAP/MQTT, 'serial' for ESP32 BLE
# Set via environment variable: DATA_SOURCE=listener or DATA_SOURCE=serial
DATA_SOURCE = os.getenv('DATA_SOURCE', 'serial')

# ============================================================================
# SERIAL MONITOR CONFIGURATION (when DATA_SOURCE='serial')
# ============================================================================

# Use demo mode (simulated data, no ESP32 needed)
USE_DEMO_MODE = os.getenv('USE_DEMO_MODE', 'false').lower() == 'true'

# Serial port for ESP32 (e.g., '/dev/ttyUSB0' on Linux, 'COM3' on Windows)
SERIAL_PORT = os.getenv('SERIAL_PORT', '/dev/ttyUSB0')

# Serial communication baud rate
SERIAL_BAUDRATE = int(os.getenv('SERIAL_BAUDRATE', '115200'))

# ============================================================================
# IOT LISTENER CONFIGURATION (when DATA_SOURCE='listener')
# ============================================================================

# Base URL of the listener service (FastAPI)
LISTENER_URL = os.getenv('LISTENER_URL', 'http://localhost:8018')

# Polling interval in seconds (how often to check for new notifications)
LISTENER_POLL_INTERVAL = float(os.getenv('LISTENER_POLL_INTERVAL', '1.0'))

# Enable listener polling
USE_LISTENER = (DATA_SOURCE.lower() == 'listener')

# ============================================================================
# STUDENT DATABASE CONFIGURATION
# ============================================================================

# Excel file path containing student information
STUDENT_DATABASE_FILE = os.getenv('STUDENT_DATABASE_FILE', 'students.xlsx')

# ============================================================================
# FLASK/DASHBOARD CONFIGURATION
# ============================================================================

# Flask secret key (for sessions)
SECRET_KEY = os.getenv('SECRET_KEY', 'classroom_ble_monitor_secret_key_2025')

# Dashboard host and port
DASHBOARD_HOST = os.getenv('DASHBOARD_HOST', '0.0.0.0')
DASHBOARD_PORT = int(os.getenv('DASHBOARD_PORT', '5000'))

# Enable HTTPS (requires cert.pem and key.pem in project root)
USE_HTTPS = os.getenv('USE_HTTPS', 'true').lower() == 'true'

# ============================================================================
# LISTENER SERVICE CONFIGURATION (for FastAPI listener.py)
# ============================================================================

# Listener service host and port
LISTENER_HOST = os.getenv('LISTENER_HOST', '0.0.0.0')
LISTENER_SERVICE_PORT = int(os.getenv('LISTENER_SERVICE_PORT', '8018'))

# Maximum notifications to keep in memory
MAX_NOTIFICATIONS = int(os.getenv('MAX_NOTIFICATIONS', '1000'))

# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================

# Log level (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_config_summary():
    """Get a summary of current configuration"""
    return {
        'data_source': DATA_SOURCE,
        'use_listener': USE_LISTENER,
        'use_demo_mode': USE_DEMO_MODE,
        'listener_url': LISTENER_URL if USE_LISTENER else None,
        'listener_poll_interval': LISTENER_POLL_INTERVAL if USE_LISTENER else None,
        'serial_port': SERIAL_PORT if not USE_LISTENER else None,
        'serial_baudrate': SERIAL_BAUDRATE if not USE_LISTENER else None,
        'student_database': STUDENT_DATABASE_FILE,
        'dashboard_url': f"{'https' if USE_HTTPS else 'http'}://localhost:{DASHBOARD_PORT}",
        'listener_service_url': f"http://localhost:{LISTENER_SERVICE_PORT}" if USE_LISTENER else None,
    }


if __name__ == '__main__':
    """Print current configuration"""
    print("=" * 60)
    print("CLASSROOM BLE MONITOR - CONFIGURATION")
    print("=" * 60)
    
    config = get_config_summary()
    for key, value in config.items():
        if value is not None:
            print(f"{key:.<40} {value}")
    
    print("\n" + "=" * 60)
    print("To change settings, set environment variables:")
    print("  DATA_SOURCE=listener  - Use IoT listener instead of serial")
    print("  LISTENER_URL=http://your-listener:8018")
    print("  SERIAL_PORT=/dev/ttyUSB0")
    print("  USE_DEMO_MODE=true")
    print("=" * 60)
