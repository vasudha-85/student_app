# Classroom BLE Monitor - Offline Mode Guide

## 🎯 Overview

The system now supports **TWO modes**:

### 1. **Offline Mode** (Recommended) 📱
- Each user connects to **their own ESP32** via browser
- Uses **Web Serial API** (Chrome/Edge only)
- Perfect for distributed monitoring (multiple classrooms, each with their own ESP32)
- No server-side serial connection needed
- Fully decentralized
- **Requires HTTPS** for network access

### 2. **Server Mode** 🌐
- Server connects to **one ESP32**
- All clients see the **same data**
- Uses WebSocket for real-time sync
- Works on any browser
- Centralized monitoring

---

## 🚀 Quick Start

### Starting the Server

```bash
cd /home/chandrashekar/projects/client_ble_webapp
source venv/bin/activate
python app.py
```

Server will run on: `https://10.3.1.106:5000` (HTTPS enabled)

---

## 📱 Using Offline Mode

### Step 1: Access the Dashboard
On any laptop in your local network, open **Chrome or Edge** browser:
```
https://10.3.1.106:5000/offline
```

### Step 2: Accept Security Warning
Since we're using a self-signed certificate, you'll see a security warning:

**Chrome:**
1. Click "Advanced"
2. Click "Proceed to 10.3.1.106 (unsafe)"

**Edge:**
1. Click "Advanced"
2. Click "Continue to 10.3.1.106 (unsafe)"

This is **safe** - it's your own local network server.

### Step 3: Browser Requirements
- **✅ Google Chrome** (recommended)
- **✅ Microsoft Edge**
- **❌ Firefox** (not supported - no Web Serial API)
- **❌ Safari** (not supported)

### Step 4: Connect ESP32
1. Connect your ESP32 to **this laptop** via USB
2. Click the **"Connect to ESP32"** button
3. A browser dialog will appear showing available serial ports
4. Select your ESP32 (usually shows as "CP2102" or "CH340")
5. Click "Connect"

### Step 5: Monitor Data
- Student data will appear automatically
- Danger alerts trigger popup notifications
- All data stays local to your browser

---

## 🔐 Why HTTPS is Required

**Web Serial API Security:**
- Web Serial API allows JavaScript to access USB devices
- For security, browsers only allow this over HTTPS (or localhost)
- Without HTTPS, you'll see: "Web Serial API not supported"

**Solution:**
- We've enabled HTTPS with a self-signed certificate
- This is secure for your local network
- You just need to accept the browser warning once

---

## 🌐 Using Server Mode

### Step 1: Access the Dashboard
```
https://10.3.1.106:5000/server
```

### Step 2: Connect ESP32 to Server
The server (10.3.1.106) must have an ESP32 connected via USB at `/dev/ttyUSB0` or `/dev/ttyUSB1`

### Step 3: View Data
- All clients see the same data from the server's ESP32
- Works on any browser
- Real-time sync via WebSocket

---

## 🔧 Architecture Differences

### Offline Mode Architecture:
```
Laptop 1 → ESP32 #1 (USB) → Browser (Web Serial API) → Dashboard
Laptop 2 → ESP32 #2 (USB) → Browser (Web Serial API) → Dashboard
Laptop 3 → ESP32 #3 (USB) → Browser (Web Serial API) → Dashboard
```

Each laptop monitors **its own ESP32**.

### Server Mode Architecture:
```
Server → ESP32 (USB) → Python Serial → Flask → WebSocket → All Browsers
```

All laptops see data from **one central ESP32**.

---

## 🆚 When to Use Which Mode?

### Use Offline Mode When:
- ✅ Multiple classrooms, each with their own ESP32
- ✅ Each teacher monitors their own students
- ✅ Independent monitoring stations
- ✅ No central data collection needed
- ✅ Maximum privacy and security

### Use Server Mode When:
- ✅ Single monitoring station
- ✅ Central security office monitoring all areas
- ✅ Need to view data on phones/tablets (no USB support)
- ✅ Want to record all data centrally
- ✅ Using browsers without Web Serial API support

---

## 🛠️ Troubleshooting Offline Mode

### "Web Serial API not supported"
**Causes:**
1. Using HTTP instead of HTTPS
2. Using unsupported browser (Firefox/Safari)

**Solutions:**
1. Use `https://10.3.1.106:5000/offline` (note the **https**)
2. Use Chrome or Edge browser
3. Accept the security warning when prompted

### "No ports found" when connecting
**Solution:** 
1. Make sure ESP32 is physically connected via USB to **this laptop**
2. Check if drivers are installed (CP2102 or CH340)
3. On Linux: Add user to `dialout` group:
   ```bash
   sudo usermod -a -G dialout $USER
   # Log out and log back in
   ```

### Port shows but connection fails
**Solution:**
1. Close Arduino IDE Serial Monitor (it locks the port)
2. Close any other program using the serial port
3. Unplug and replug the ESP32

### Data not appearing
**Solution:**
1. Check ESP32 is scanning for BLE devices
2. Open browser console (F12) to see logs
3. Verify JSON format from ESP32 matches expected format

### Security Warning Keeps Appearing
**Solution:**
- This is normal with self-signed certificates
- You'll need to accept it once per browser session
- For a production system, use a proper SSL certificate from Let's Encrypt

---

## 📊 Expected JSON Format

ESP32 should send data in this format:

```json
{"name":"Suresh","roll":456,"class":"9","section":"A","mobile":"9123456780","danger":false}
```

**Required fields:**
- `name`: Student name (string)
- `roll`: Roll number (number or string)
- `class`: Class (string)
- `section`: Section (string)
- `mobile`: Mobile number (string)
- `danger`: Danger flag (boolean, "true"/"false", or 1/0)

---

## 🔐 Security Notes

### Offline Mode:
- ✅ Data never leaves the browser
- ✅ No network transmission of student data
- ✅ Maximum privacy
- ✅ Each device is isolated
- ✅ HTTPS protects the connection

### Server Mode:
- ⚠️ Data transmitted over local network (encrypted with HTTPS)
- ⚠️ All clients see all data
- ✅ HTTPS encryption enabled

---

## 📞 Support

For issues or questions, check the console logs:
- **Browser Console:** Press `F12` → Console tab
- **Server Logs:** Check terminal where `python app.py` is running

---

## 🎓 Features

Both modes support:
- ✅ Real-time student monitoring
- ✅ Danger alert notifications
- ✅ Student cards with details
- ✅ Alert timeline
- ✅ Statistics dashboard
- ✅ Auto-reconnection
- ✅ Mobile-responsive design
- ✅ HTTPS encryption

---

## 🔄 URLs Summary

- **Landing Page:** `https://10.3.1.106:5000/`
- **Offline Mode:** `https://10.3.1.106:5000/offline` (Each client connects to their own ESP32)
- **Server Mode:** `https://10.3.1.106:5000/server` (All clients see server's ESP32)

**Important:** Use `https://` not `http://` for Web Serial API to work!
