# Network Access Guide

## 🌐 Accessing the Dashboard

The Flask web application is now **exposed on your local network**!

### Access URLs:

1. **Local Machine (this computer)**:
   - http://localhost:5000
   - http://127.0.0.1:5000

2. **From Other Devices on the Same Network**:
   - http://10.3.1.106:5000
   
   *(Replace `10.3.1.106` with your actual local IP if it changes)*

### How to Find Your Local IP Address:
```bash
# On Linux:
hostname -I | awk '{print $1}'

# Or:
ip addr show | grep "inet " | grep -v 127.0.0.1
```

---

## 🔌 Using the Port Selector

### Features:
1. **View Connected Ports Only**: The port selector now shows only actually connected USB serial devices
2. **Auto-Reconnect**: Automatically reconnects to the last successfully connected port
3. **Manual Selection**: Click "Ports" button to see and select available ports

### How to Use:

1. **Open the Dashboard**: 
   - Visit http://localhost:5000 or http://10.3.1.106:5000

2. **Click "Ports" Button**:
   - Located in the dashboard header
   - Opens a modal showing available serial ports

3. **Select Your Port**:
   - Currently available: `/dev/ttyUSB1`
   - Click on the port to connect
   - The currently connected port is highlighted

4. **Connection Status**:
   - **ESP32 Badge**: Shows serial hardware connection (green = connected, red = disconnected)
   - **WebSocket Badge**: Shows connection to Flask server (green = connected)

---

## 🔄 Auto-Reconnect Feature

### How It Works:
- Monitors connection every 2 seconds
- If ESP32 disconnects, automatically attempts to reconnect
- Uses exponential backoff: 5s → 10s → 15s → 20s → 25s → 30s (max)
- **Remembers last successful port** (e.g., if you connected to `/dev/ttyUSB1`, it will try to reconnect to `/dev/ttyUSB1`)

### Testing Auto-Reconnect:
1. Connect to a port via the port selector
2. Physically unplug the ESP32
3. Dashboard shows "Disconnected" in red
4. Wait a few seconds
5. Plug ESP32 back in
6. Dashboard automatically reconnects and shows "Connected" in green

---

## 🐛 Fixes Applied

### 1. Fixed "fileno() method" Error
- **Issue**: Error occurred when serial port disconnected but read loop still tried to read
- **Fix**: Added proper validation checks before reading from serial port
- **Result**: Clean disconnection handling without errors

### 2. Show Only Connected Ports
- **Issue**: Port list showed all ports, even inaccessible ones
- **Fix**: Modified `list_available_ports()` to test-open each port
- **Result**: Only shows ports that can actually be connected to

### 3. Remember Last Connected Port
- **Issue**: Auto-reconnect tried default port instead of user-selected port
- **Fix**: Added `last_connected_port` global variable to remember successful connections
- **Result**: Auto-reconnect uses the last port you manually connected to

### 4. Expose on Local Network
- **Already Working**: Server binds to `0.0.0.0` (all network interfaces)
- **Access**: Other devices can access via http://10.3.1.106:5000

---

## 📱 Accessing from Mobile Devices

### Requirements:
- Mobile device must be on the **same WiFi network** as this computer
- No firewall blocking port 5000

### Steps:
1. On this computer, note the IP address: `10.3.1.106`
2. On your mobile device:
   - Open web browser (Chrome, Safari, Firefox, etc.)
   - Enter: `http://10.3.1.106:5000`
   - Dashboard should load

### Troubleshooting:
If you can't access from mobile:

1. **Check Firewall**:
   ```bash
   # Allow port 5000 (Ubuntu/Debian)
   sudo ufw allow 5000/tcp
   
   # Check if firewall is active
   sudo ufw status
   ```

2. **Verify Network**:
   - Ensure mobile device is on same WiFi network
   - Try pinging the server IP from mobile (use ping apps)

3. **Check Server is Running**:
   ```bash
   # Should show Flask running on 0.0.0.0:5000
   netstat -tuln | grep 5000
   ```

---

## 🚀 Current Status

✅ Server running on: http://0.0.0.0:5000
✅ Local access: http://localhost:5000
✅ Network access: http://10.3.1.106:5000
✅ Available serial port: /dev/ttyUSB1
✅ Auto-reconnect enabled
✅ Port selector working
✅ Only connected ports shown

### Next Steps:
1. Open http://localhost:5000 in your browser
2. Click "Ports" button
3. Select `/dev/ttyUSB1` to connect
4. Start receiving ESP32 data!

---

## 📝 Notes

- The server IP `10.3.1.106` may change if you reconnect to the network
- To find the current IP, use: `hostname -I | awk '{print $1}'`
- For production use, consider using a proper WSGI server like Gunicorn instead of the Flask development server
