# 🏫 Classroom BLE Monitor Dashboard

A real-time web dashboard for monitoring student data from ESP32 BLE devices in a classroom environment.

## 🆕 What's New - Serial Format Update

**New simplified serial format support!** Your ESP32 can now send just:
```
Server 1 Data: 0
Server 3 Data: 1
```

Student details are automatically fetched from `students.xlsx`. See [SERIAL_FORMAT_UPDATE.md](SERIAL_FORMAT_UPDATE.md) for details.

**Benefits:**
- ✅ Simpler ESP32 code
- ✅ Less serial bandwidth
- ✅ Easy to update student info (just edit Excel)
- ✅ Backward compatible (old JSON format still works)

## 📋 Features

### Phase 1 (Current Implementation)
- ✅ **Real-time Monitoring**: Live updates via WebSocket (Socket.IO)
- ✅ **Two Operating Modes**: Server mode (centralized) and Offline mode (decentralized)
- ✅ **Excel-based Student Database**: Manage students in `students.xlsx`
- ✅ **Simplified Serial Format**: Just send Server ID + Danger status
- ✅ **Student Cards**: Display active students with their information
- ✅ **Danger Alerts**: Visual and audio alerts when student is in danger
- ✅ **Connection Status**: Shows BLE server connection status
- ✅ **Responsive Design**: Mobile-friendly interface
- ✅ **Demo Mode**: Test without actual ESP32 hardware
- ✅ **Modern UI**: Dark theme with smooth animations
- ✅ **HTTPS Support**: Required for Web Serial API on LAN

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)

### Installation

1. **Install Dependencies**
```bash
pip install -r requirements.txt
```

2. **Setup Student Database**
```bash
# Generate sample Excel file with 10 students
python create_students_excel.py
```

3. **Run the Application**
```bash
# Run with HTTPS (required for offline mode on LAN)
python app.py
```

4. **Open Dashboard**
```
https://localhost:5000  (or https://<your-ip>:5000)
```

Choose your mode:
- **Offline Mode**: Each device connects to its own ESP32 via browser
- **Server Mode**: Server connects to one ESP32, all clients see same data

## 📊 Student Database

Student information is stored in `students.xlsx`:

| id | name          | roll  | class | section | mobile      |
|----|---------------|-------|-------|---------|-------------|
| 1  | Rajesh Kumar  | CS101 | 10    | A       | 9876543210  |
| 2  | Priya Sharma  | CS102 | 10    | A       | 9876543211  |
| 3  | Amit Patel    | CS103 | 10    | B       | 9876543212  |

**To add/edit students:**
1. Edit `students.xlsx` directly, OR
2. Modify `create_students_excel.py` and regenerate
3. Reload: `curl -X POST https://localhost:5000/api/students/reload`

## 📁 Project Structure

```
client_ble_webapp/
├── app.py                      # Main Flask application
├── serial_reader.py            # ESP32 serial communication
├── requirements.txt            # Python dependencies
├── templates/
│   └── dashboard.html          # Dashboard UI
├── static/
│   ├── css/
│   │   └── dashboard.css       # Styling
│   └── js/
│       └── dashboard.js        # Real-time updates logic
└── README.md                   # This file
```

## 🎮 Usage

### Dashboard Features

#### 1. Stats Cards
- **BLE Servers**: Number of connected ESP32 devices
- **Active Students**: Total students currently monitored
- **Active Alerts**: Students currently in danger
- **Last Update**: Current time (updates every second)

#### 2. Student Cards
Each card shows:
- Student name and avatar
- Roll number
- Class and section
- Mobile number (partially masked)
- Safety status (Safe ✅ or Danger 🚨)
- Last seen timestamp

#### 3. Alert Timeline
- Shows recent danger alerts
- Displays student name, roll, and timestamp
- Auto-scrollable list

#### 4. Real-time Updates
- Automatic updates without page refresh
- Socket.IO based communication
- Visual animations for new data

### Demo Mode
The demo mode simulates BLE data with:
- 3 sample students (Suresh, Vivek, Priya)
- Random danger flags (15% chance)
- Updates every 3 seconds
- Simulated connection events

## 🔧 Configuration

### Serial Port Configuration
Edit `app.py` to change serial settings:

```python
USE_DEMO_MODE = True        # Set to False for real ESP32
SERIAL_PORT = '/dev/ttyUSB0'  # Your ESP32 port
BAUDRATE = 115200           # Serial baud rate
```

### Finding Your ESP32 Port

**Linux/Mac:**
```bash
ls /dev/tty*
# Look for /dev/ttyUSB0, /dev/ttyACM0, etc.
```

**Windows:**
- Check Device Manager → Ports (COM & LPT)
- Look for COM3, COM4, etc.

## 📊 Data Format

The ESP32 should send JSON data in this format:

```json
{
  "name": "Suresh",
  "roll": 456,
  "class": "9",
  "section": "A",
  "mobile": "9123456780",
  "danger": false
}
```

### Serial Output Format
The application parses these patterns from serial output:
- `Received JSON: {json_data}`
- `New BLE Server Found`
- `Connecting to server #N`
- `✔ Connected!`
- `Servers found: N`

## 🎨 UI Features

### Animations
- Smooth fade-in for new students
- Pulse animation for danger alerts
- Hover effects on cards
- Slide-in alerts

### Color Scheme
- **Primary**: Indigo (#4f46e5)
- **Success**: Green (#10b981)
- **Danger**: Red (#ef4444)
- **Background**: Dark slate (#0f172a)

### Responsive Breakpoints
- Mobile: < 768px (single column)
- Tablet: 768px - 1024px
- Desktop: > 1024px (multi-column grid)

## 🔔 Alert System

When a student's danger flag is `true`:
1. Student card turns red with pulsing animation
2. Modal popup appears with danger message
3. Alert sound plays (if enabled)
4. Alert added to timeline
5. Stats updated in real-time

## 🐛 Troubleshooting

### Port Permission Error (Linux)
```bash
sudo usermod -a -G dialout $USER
# Logout and login again
```

### Module Not Found Error
```bash
pip install -r requirements.txt --upgrade
```

### Connection Issues
- Check if ESP32 is connected
- Verify correct serial port
- Check baud rate (default: 115200)
- Try demo mode first

### Browser Not Updating
- Hard refresh: Ctrl+Shift+R (Windows/Linux) or Cmd+Shift+R (Mac)
- Check browser console for errors
- Verify server is running

## 📝 API Endpoints

### REST API
- `GET /` - Dashboard page
- `GET /api/students` - Get all active students
- `GET /api/alerts` - Get recent alerts
- `GET /api/status` - Get connection status
- `GET /api/ports` - List available serial ports

### WebSocket Events
**Server → Client:**
- `initial_state` - Initial data on connection
- `student_update` - Student data updated
- `danger_alert` - Danger alert triggered
- `server_found` - BLE server discovered
- `connection_status` - Connection status change
- `error` - Error occurred

**Client → Server:**
- `request_refresh` - Request data refresh

## 🚧 Future Enhancements (Phase 2 & 3)

- [ ] Database integration (SQLite/PostgreSQL)
- [ ] Student attendance tracking
- [ ] SMS/Email alert notifications
- [ ] Analytics dashboard
- [ ] Export reports (CSV/PDF)
- [ ] Multi-classroom support
- [ ] User authentication
- [ ] Historical data visualization

## 📄 License

MIT License - Feel free to use and modify

## 🤝 Contributing

Contributions welcome! Please test thoroughly before submitting PRs.

## 📧 Support

For issues or questions, please check the troubleshooting section or create an issue.

---

**Made with ❤️ for classroom safety monitoring**
  

commands to run listener and web app:


nohup .venv/bin/python3 listener.py > /tmp/listener.log 2>&1 & echo $! > /tmp/listener.pid && sleep 2 && echo "✅ Listener started"

nohup .venv/bin/python3 app.py > /tmp/dashboard.log 2>&1 & echo $! > /tmp/dashboard.pid && sleep 3 && echo "✅ Dashboard started"

http://10.3.1.106:8018/listener

pkill -9 -f 'python.*listener.py' && pkill -9 -f 'python.*app.py' && sleep 2 && nohup .venv/bin/python3 listener.py > /tmp/listener.log 2>&1 & echo $! > /tmp/listener.pid && sleep 3 && nohup .venv/bin/python3 app.py > /tmp/dashboard.log 2>&1 & echo $! > /tmp/dashboard.pid && sleep 3 && echo "✅ Both services restarted on correct ports"

