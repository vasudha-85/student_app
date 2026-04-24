#!/bin/bash
# Check and Run Script for Classroom BLE Monitor

SERIAL_PORT="/dev/ttyUSB0"

echo "🔍 Checking serial port status..."
echo ""

# Check if port exists
if [ ! -e "$SERIAL_PORT" ]; then
    echo "❌ Error: Serial port $SERIAL_PORT not found!"
    echo ""
    echo "Available ports:"
    ls -l /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "  No USB serial ports found"
    echo ""
    echo "💡 Make sure your ESP32 is connected via USB"
    exit 1
fi

# Check if something is using the port
PROCESSES=$(lsof "$SERIAL_PORT" 2>/dev/null)
if [ -n "$PROCESSES" ]; then
    echo "⚠️  Warning: Another process is using $SERIAL_PORT"
    echo ""
    echo "$PROCESSES"
    echo ""
    echo "Would you like to close these processes? (y/n)"
    read -r response
    if [ "$response" = "y" ]; then
        echo "Closing processes..."
        lsof -t "$SERIAL_PORT" | xargs -r kill -9 2>/dev/null
        sleep 1
        echo "✓ Processes closed"
    else
        echo "❌ Cannot start - port is busy"
        exit 1
    fi
fi

# Check permissions
if [ ! -r "$SERIAL_PORT" ] || [ ! -w "$SERIAL_PORT" ]; then
    echo "❌ Error: No permission to access $SERIAL_PORT"
    echo ""
    echo "Run: sudo usermod -a -G dialout $USER"
    echo "Then logout and login again"
    exit 1
fi

echo "✓ Serial port $SERIAL_PORT is ready"
echo ""

# Start the application
echo "🚀 Starting Classroom BLE Monitor with real ESP32 data..."
echo ""
venv/bin/python app.py
