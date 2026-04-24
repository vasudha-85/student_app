#!/bin/bash
# Stop all services (MQTT Dashboard and Listener)
# Usage: ./stop_services.sh

echo "🛑 Stopping Classroom BLE Monitor services..."
echo ""

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Stop Dashboard
if [ -f /tmp/dashboard.pid ]; then
    PID=$(cat /tmp/dashboard.pid)
    if kill -0 $PID 2>/dev/null; then
        kill $PID
        echo -e "${GREEN}✅ Dashboard stopped (PID: $PID)${NC}"
    else
        echo -e "${YELLOW}⚠️  Dashboard not running${NC}"
    fi
    rm /tmp/dashboard.pid
else
    pkill -f "python.*app.py" && echo -e "${GREEN}✅ Dashboard stopped${NC}" || echo -e "${YELLOW}⚠️  Dashboard not running${NC}"
fi

# Stop Listener
if [ -f /tmp/listener.pid ]; then
    PID=$(cat /tmp/listener.pid)
    if kill -0 $PID 2>/dev/null; then
        kill $PID
        echo -e "${GREEN}✅ Listener stopped (PID: $PID)${NC}"
    else
        echo -e "${YELLOW}⚠️  Listener not running${NC}"
    fi
    rm /tmp/listener.pid
else
    pkill -f "python.*listener.py" && echo -e "${GREEN}✅ Listener stopped${NC}" || echo -e "${YELLOW}⚠️  Listener not running${NC}"
fi

# MQTT broker (optional - usually left running)
read -p "Stop MQTT broker? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo systemctl stop mosquitto 2>/dev/null && echo -e "${GREEN}✅ MQTT broker stopped${NC}" || echo -e "${YELLOW}⚠️  Could not stop MQTT broker${NC}"
fi

echo ""
echo "✅ Services stopped"
