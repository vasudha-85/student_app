#!/bin/bash
# Startup script for Classroom BLE Monitor with MQTT Support
# Starts: MQTT Broker + Listener + Dashboard
# Usage: ./start_mqtt.sh

set -e

echo "=========================================="
echo "  Classroom BLE Monitor - MQTT Mode"
echo "=========================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
MQTT_BROKER_HOST="10.3.1.106"
MQTT_BROKER_PORT="1883"
LISTENER_PORT="8018"
DASHBOARD_PORT="5000"

# Function to check if service is running
is_running() {
    pgrep -f "$1" > /dev/null 2>&1
}

# Function to stop services
cleanup() {
    echo ""
    echo -e "${YELLOW}🛑 Stopping services...${NC}"
    
    if [ -f /tmp/dashboard.pid ]; then
        kill $(cat /tmp/dashboard.pid) 2>/dev/null || true
        rm /tmp/dashboard.pid
        echo -e "${GREEN}✅ Dashboard stopped${NC}"
    fi
    
    if [ -f /tmp/listener.pid ]; then
        kill $(cat /tmp/listener.pid) 2>/dev/null || true
        rm /tmp/listener.pid
        echo -e "${GREEN}✅ Listener stopped${NC}"
    fi
    
    exit 0
}

trap cleanup INT TERM

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python3 not found${NC}"
    exit 1
fi

# Check Mosquitto
if ! command -v mosquitto &> /dev/null; then
    echo -e "${RED}❌ Mosquitto not found. Install: sudo apt install mosquitto${NC}"
    exit 1
fi

# Virtual environment
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}⚠️  Creating virtual environment...${NC}"
    python3 -m venv .venv
fi

source .venv/bin/activate

echo -e "${GREEN}✅ Virtual environment activated${NC}"

# Install dependencies
echo ""
echo -e "${BLUE}📦 Installing dependencies...${NC}"
pip install -q -r requirements.txt

# Check students.xlsx
if [ ! -f "students.xlsx" ]; then
    echo ""
    echo -e "${YELLOW}⚠️  Creating students.xlsx...${NC}"
    python3 create_students_excel.py
fi

# Start Mosquitto MQTT Broker
echo ""
echo -e "${BLUE}🚀 Starting MQTT Broker...${NC}"

# Check if mosquitto is running using systemctl
if systemctl is-active --quiet mosquitto 2>/dev/null; then
    echo -e "${GREEN}✅ MQTT broker already running${NC}"
elif pgrep -x "mosquitto" > /dev/null 2>&1; then
    echo -e "${GREEN}✅ MQTT broker already running (manual)${NC}"
else
    sudo systemctl start mosquitto 2>/dev/null || sudo mosquitto -c /etc/mosquitto/mosquitto.conf -d
    sleep 1
    
    if systemctl is-active --quiet mosquitto 2>/dev/null || pgrep -x "mosquitto" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ MQTT broker started${NC}"
    else
        echo -e "${RED}❌ Failed to start MQTT broker${NC}"
        exit 1
    fi
fi

echo -e "   📍 MQTT Broker: ${MQTT_BROKER_HOST}:${MQTT_BROKER_PORT}"

# Test MQTT connection
echo -e "${BLUE}🔍 Testing MQTT connection...${NC}"
if timeout 2 mosquitto_sub -h ${MQTT_BROKER_HOST} -t test -C 1 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ MQTT connection successful${NC}"
else
    echo -e "${YELLOW}⚠️  MQTT connection test timeout (broker may still work)${NC}"
fi

# Start Listener
echo ""
echo -e "${BLUE}🚀 Starting Listener Service...${NC}"

if [ -f /tmp/listener.pid ] && kill -0 $(cat /tmp/listener.pid) 2>/dev/null; then
    echo -e "${YELLOW}⚠️  Listener already running (PID: $(cat /tmp/listener.pid))${NC}"
    echo -e "${YELLOW}   Restarting...${NC}"
    kill $(cat /tmp/listener.pid) 2>/dev/null || true
    sleep 1
fi

nohup python3 listener.py > /tmp/listener.log 2>&1 &
LISTENER_PID=$!
echo $LISTENER_PID > /tmp/listener.pid

echo -e "${GREEN}✅ Listener started (PID: $LISTENER_PID)${NC}"
echo -e "   📍 Listener URL: http://localhost:${LISTENER_PORT}"
echo -e "   📄 Log file: /tmp/listener.log"

# Wait for listener
sleep 2

# Health check
if curl -s http://localhost:${LISTENER_PORT}/listener > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Listener health check passed${NC}"
else
    echo -e "${YELLOW}⚠️  Listener health check failed (may need more time)${NC}"
fi

# Start Dashboard
echo ""
echo -e "${BLUE}🏫 Starting Dashboard...${NC}"

if [ -f /tmp/dashboard.pid ] && kill -0 $(cat /tmp/dashboard.pid) 2>/dev/null; then
    echo -e "${YELLOW}⚠️  Dashboard already running (PID: $(cat /tmp/dashboard.pid))${NC}"
    echo -e "${YELLOW}   Restarting...${NC}"
    kill $(cat /tmp/dashboard.pid) 2>/dev/null || true
    sleep 1
fi

export DATA_SOURCE=listener
export LISTENER_URL=http://localhost:${LISTENER_PORT}

nohup python3 app.py > /tmp/dashboard.log 2>&1 &
DASHBOARD_PID=$!
echo $DASHBOARD_PID > /tmp/dashboard.pid

echo -e "${GREEN}✅ Dashboard started (PID: $DASHBOARD_PID)${NC}"
echo -e "   📍 Dashboard URL: https://localhost:${DASHBOARD_PORT}"
echo -e "   📄 Log file: /tmp/dashboard.log"

# Wait for dashboard
sleep 3

# System status
echo ""
echo "=========================================="
echo -e "${GREEN}✅ All services started successfully!${NC}"
echo "=========================================="
echo ""
echo "📊 System Status:"
echo "  ├─ MQTT Broker: ${MQTT_BROKER_HOST}:${MQTT_BROKER_PORT}"
echo "  ├─ Listener:    http://localhost:${LISTENER_PORT}"
echo "  └─ Dashboard:   https://localhost:${DASHBOARD_PORT}"
echo ""
echo "📝 Log Files:"
echo "  ├─ Listener:  /tmp/listener.log"
echo "  └─ Dashboard: /tmp/dashboard.log"
echo ""
echo "🔍 Monitor logs:"
echo "  tail -f /tmp/listener.log"
echo "  tail -f /tmp/dashboard.log"
echo ""
echo "🔌 Test MQTT subscription:"
echo "  mosquitto_sub -h ${MQTT_BROKER_HOST} -t 'classroom/+/students' -v"
echo ""
echo "🛑 Stop services:"
echo "  Press Ctrl+C or run: pkill -f 'python.*app.py|python.*listener.py'"
echo ""
echo -e "${BLUE}Monitoring logs... (Ctrl+C to stop all services)${NC}"
echo ""

# Monitor both logs
tail -f /tmp/listener.log /tmp/dashboard.log
