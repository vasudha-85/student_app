#!/bin/bash
# Quick start script for Classroom BLE Monitor Dashboard

echo "================================"
echo "🏫 Classroom BLE Monitor"
echo "================================"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
    echo ""
    
    echo "📥 Installing dependencies..."
    venv/bin/pip install -r requirements.txt
    echo "✓ Dependencies installed"
    echo ""
fi

# Parse command line arguments
MODE="demo"
PORT=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --real)
            MODE="real"
            shift
            ;;
        --port)
            PORT="$2"
            shift 2
            ;;
        --help)
            echo "Usage: ./start.sh [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --real          Run with real ESP32 (default: demo mode)"
            echo "  --port PORT     Serial port for ESP32 (e.g., /dev/ttyUSB0)"
            echo "  --help          Show this help message"
            echo ""
            echo "Examples:"
            echo "  ./start.sh                      # Run in demo mode"
            echo "  ./start.sh --real --port /dev/ttyUSB0  # Run with ESP32"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# Start the application
echo "🚀 Starting dashboard..."
echo ""

if [ "$MODE" = "real" ]; then
    if [ -z "$PORT" ]; then
        echo "❌ Error: --port required when using --real mode"
        echo "Example: ./start.sh --real --port /dev/ttyUSB0"
        exit 1
    fi
    echo "📱 Mode: Real ESP32"
    echo "📍 Port: $PORT"
    echo ""
    venv/bin/python app.py --port "$PORT"
else
    echo "🎭 Mode: Demo (simulated data)"
    echo ""
    venv/bin/python app.py
fi
