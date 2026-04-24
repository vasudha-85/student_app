#!/bin/bash
# Startup script for Classroom BLE Monitor with Listener Support
# Usage: ./start_with_listener.sh

set -e

echo "========================================"
echo "Classroom BLE Monitor - Listener Mode"
echo "========================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python3 not found. Please install Python3.${NC}"
    exit 1
fi

# Check if virtual environment is available
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}⚠️  Virtual environment not found. Creating...${NC}"
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate || . .venv/Scripts/activate

echo -e "${GREEN}✅ Virtual environment activated${NC}"

# Install/update dependencies
echo ""
echo "📦 Installing dependencies..."
pip install -q -r requirements.txt

# Check if Excel file exists
if [ ! -f "students.xlsx" ]; then
    echo ""
    echo -e "${YELLOW}⚠️  students.xlsx not found. Creating sample data...${NC}"
    python3 create_students_excel.py
fi

# Start listener in background
echo ""
echo "🚀 Starting Listener Service..."
python3 listener.py &
LISTENER_PID=$!
echo -e "${GREEN}✅ Listener running (PID: $LISTENER_PID)${NC}"
echo "   📍 Listener URL: http://localhost:8018"

# Wait a moment for listener to start
sleep 2

# Check listener health
if curl -s http://localhost:8018/listener > /dev/null; then
    echo -e "${GREEN}✅ Listener health check passed${NC}"
else
    echo -e "${RED}⚠️  Listener health check failed${NC}"
fi

# Start Flask Dashboard
echo ""
echo "🏫 Starting Flask Dashboard..."
echo ""
export DATA_SOURCE=listener
export LISTENER_URL=http://localhost:8018
python3 app.py

# Cleanup on exit
trap "echo 'Cleaning up...'; kill $LISTENER_PID 2>/dev/null; exit" INT TERM
