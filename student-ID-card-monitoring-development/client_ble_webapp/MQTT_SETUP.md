# 🔌 MQTT Broker Integration Guide

## Overview

This project now supports **local MQTT broker** integration as a backup/alternative to ctop. MQTT provides:
- ⚡ **Lower latency**: ~143ms vs ctop's ~1500ms (10x faster!)
- 🏠 **Local network**: No internet dependency
- 🔄 **Hybrid mode**: Works alongside ctop for maximum reliability
- 📡 **Standard protocol**: Industry-standard MQTT v3.1/v5.0

## Architecture

```
ESP32 ──┬─→ MQTT Publish → Mosquitto Broker (10.3.1.106:1883)
        │                        ↓
        │                   Listener:8018 (subscribes)
        │                        ↓
        │                   Dashboard:5000
        │
        └─→ HTTP POST → ctop.iiit.ac.in (backup/cloud storage)
                             ↓
                        Listener:8018 (webhook)
```

## Components

### 1. Mosquitto MQTT Broker (Server)

**Status**: ✅ Installed and running on `10.3.1.106:1883`

**Configuration**: `/etc/mosquitto/conf.d/local.conf`
```
listener 1883 0.0.0.0
allow_anonymous true
protocol mqtt
```

**Management Commands**:
```bash
# Check status
systemctl status mosquitto

# Restart broker
sudo systemctl restart mosquitto

# View logs
sudo tail -f /var/log/mosquitto/mosquitto.log

# Test with pub/sub
mosquitto_sub -h 10.3.1.106 -t "classroom/+/students" -v
mosquitto_pub -h 10.3.1.106 -t "classroom/1/students" -m '{"test":"data"}'
```

### 2. Listener (Python Subscriber)

**Status**: ✅ Running with MQTT support enabled

**Configuration in `listener.py`**:
```python
MQTT_BROKER_HOST = "10.3.1.106"
MQTT_BROKER_PORT = 1883
MQTT_TOPICS = [
    "classroom/+/students",  # Wildcard for all classrooms
    "classroom/1/students",
    "classroom/2/students"
]
MQTT_ENABLED = True  # Set via env var: MQTT_ENABLED=true
```

**Environment Variables**:
```bash
export MQTT_BROKER_HOST="10.3.1.106"
export MQTT_BROKER_PORT=1883
export MQTT_ENABLED=true
```

**Logs**:
```bash
# Check MQTT connection
tail -f /tmp/listener.log | grep MQTT

# Should see:
# ✅ MQTT: Connected to broker at 10.3.1.106:1883
# 📡 MQTT: Subscribed to topic: classroom/+/students
```

### 3. ESP32 (MQTT Publisher)

**Required Library**: `PubSubClient` by Nick O'Leary

**Installation**:
1. Open Arduino IDE
2. Go to: Tools → Manage Libraries
3. Search: "PubSubClient"
4. Install version 2.8 or later

**Example Code**: See [client_mqtt_backup/client_mqtt_backup.ino](client_mqtt_backup/client_mqtt_backup.ino)

## Data Format

### MQTT Topic Structure

```
classroom/<classroom_id>/students
```

**Examples**:
- `classroom/1/students` - Classroom 1 data
- `classroom/2/students` - Classroom 2 data
- `classroom/+/students` - Wildcard (all classrooms)

### MQTT Message Payload

**Format 1: M2M-compatible JSON** (Recommended)
```json
{
  "info": "{\"stu12\":[0,-65],\"stu123\":[1,-58]}",
  "timestamp": "1771338416",
  "pi": "3-20260217125453300331"
}
```

**Format 2: Direct data array**
```json
{
  "con": ["{\"stu12\":[0,-65],\"stu123\":[1,-58]}", "1771338416"],
  "pi": "3-20260217125453300331"
}
```

**Student Data Format**:
```json
"stu<ID>": [danger, rssi]
```
- `ID`: Student ID number (e.g., 12, 123)
- `danger`: 0 = safe, 1 = danger
- `rssi`: Signal strength in dBm (e.g., -65)

**Classroom Mapping (pi field)**:
| pi (Parent ID) | Classroom Name |
|----------------|----------------|
| 3-20260217125453300331 | Classroom 1 |
| 3-20260121101318199168 | Classroom 2 |

## ESP32 Implementation

### Basic MQTT Setup

```cpp
#include <WiFi.h>
#include <PubSubClient.h>

// WiFi credentials
const char* ssid = "YourWiFiSSID";
const char* password = "YourPassword";

// MQTT Broker
const char* mqtt_server = "10.3.1.106";
const int mqtt_port = 1883;
const char* mqtt_topic = "classroom/1/students";

// Classroom identification
const char* classroom_pi = "3-20260217125453300331";  // Classroom 1

WiFiClient espClient;
PubSubClient mqttClient(espClient);

void setup() {
  Serial.begin(115200);
  
  // Connect to WiFi
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected");
  
  // Setup MQTT
  mqttClient.setServer(mqtt_server, mqtt_port);
  mqttClient.setCallback(mqttCallback);  // Optional: for receiving messages
}

void loop() {
  // Maintain MQTT connection
  if (!mqttClient.connected()) {
    reconnect();
  }
  mqttClient.loop();
  
  // Publish student data every 5 seconds
  unsigned long now = millis();
  static unsigned long lastPublish = 0;
  if (now - lastPublish > 5000) {
    publishStudentData();
    lastPublish = now;
  }
}

void reconnect() {
  while (!mqttClient.connected()) {
    Serial.print("Connecting to MQTT...");
    if (mqttClient.connect("ESP32_Classroom1")) {
      Serial.println("connected");
    } else {
      Serial.print("failed, rc=");
      Serial.print(mqttClient.state());
      delay(5000);
    }
  }
}

void publishStudentData() {
  // Example: Student 12 (safe, RSSI -65), Student 123 (danger, RSSI -58)
  int student12_danger = 0;
  int student12_rssi = -65;
  int student123_danger = 1;
  int student123_rssi = -58;
  
  // Build JSON payload
  String payload = "{";
  payload += "\"info\":\"{";
  payload += "\\\"stu12\\\":[" + String(student12_danger) + "," + String(student12_rssi) + "],";
  payload += "\\\"stu123\\\":[" + String(student123_danger) + "," + String(student123_rssi) + "]";
  payload += "}\",";
  payload += "\"timestamp\":\"" + String(millis() / 1000) + "\",";
  payload += "\"pi\":\"" + String(classroom_pi) + "\"";
  payload += "}";
  
  // Publish
  if (mqttClient.publish(mqtt_topic, payload.c_str())) {
    Serial.println("✅ Published: " + payload);
  } else {
    Serial.println("❌ Publish failed");
  }
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  // Optional: Handle incoming messages
  Serial.print("Message received on topic: ");
  Serial.println(topic);
}
```

### Hybrid Mode (MQTT + ctop)

```cpp
void publishData() {
  String jsonData = buildStudentJSON();
  
  // Try MQTT first (local, fast)
  if (mqttClient.connected()) {
    if (mqttClient.publish(mqtt_topic, jsonData.c_str())) {
      Serial.println("✅ MQTT: Published");
      return;
    }
  }
  
  // Fallback to ctop (cloud, slow but reliable)
  Serial.println("⚠️ MQTT failed, trying ctop...");
  publishToCtop(jsonData);
}
```

## Testing

### 1. Test Broker Connectivity

```bash
# Subscribe to all classroom topics
mosquitto_sub -h 10.3.1.106 -t "classroom/+/students" -v
```

### 2. Publish Test Message

```bash
# Publish test data for Classroom 1
mosquitto_pub -h 10.3.1.106 -t "classroom/1/students" \
  -m '{"info":"{\"stu12\":[0,-65],\"stu123\":[1,-58]}","timestamp":"'$(date +%s)'","pi":"3-20260217125453300331"}'
```

### 3. Verify Listener Reception

```bash
# Check listener logs
tail -f /tmp/listener.log | grep MQTT

# Expected output:
# 📨 MQTT: Received message on topic 'classroom/1/students'
# ✅ MQTT: Processed 2/2 students, queue size: 2
```

### 4. Check Dashboard

```bash
# Query dashboard API
curl -sk https://localhost:5000/api/students | python3 -m json.tool
```

**Expected result**:
- Students appear in dashboard
- `latency_ms` should be < 200ms (vs ~1500ms for ctop)
- Classroom correctly identified

### 5. Monitor End-to-End Latency

```bash
# Test script
for i in {1..10}; do
  echo "=== Test $i ===" 
  mosquitto_pub -h 10.3.1.106 -t "classroom/1/students" \
    -m '{"info":"{\"stu12\":[0,-65]}","timestamp":"'$(date +%s)'","pi":"3-20260217125453300331"}'
  sleep 1
  curl -sk https://localhost:5000/api/students | grep latency_ms
  sleep 2
done
```

## Troubleshooting

### MQTT Broker Issues

**Problem**: Broker not starting
```bash
# Check logs
sudo journalctl -u mosquitto -f

# Check config syntax
mosquitto -c /etc/mosquitto/mosquitto.conf -v

# Test port availability
netstat -tuln | grep 1883
```

**Problem**: Connection refused from ESP32
```bash
# Check firewall
sudo ufw status
sudo ufw allow 1883/tcp

# Test from another machine
mosquitto_pub -h 10.3.1.106 -t "test" -m "hello"
```

### Listener Issues

**Problem**: MQTT not connecting
```bash
# Check listener logs
tail -f /tmp/listener.log | grep -E "(MQTT|Error)"

# Verify broker is running
telnet 10.3.1.106 1883

# Check environment variables
echo $MQTT_ENABLED
echo $MQTT_BROKER_HOST
```

**Problem**: Messages received but not queued
```bash
# Enable debug logging (edit listener.py)
logging.basicConfig(level=logging.DEBUG)

# Check parse errors
grep "parse" /tmp/listener.log
grep "Error" /tmp/listener.log
```

### ESP32 Issues

**Problem**: PubSubClient buffer overflow
```cpp
// Increase buffer size in PubSubClient.h or before setup():
mqttClient.setBufferSize(512);  // Default is 256
```

**Problem**: MQTT connection drops
```cpp
// Increase keepalive timeout
mqttClient.setKeepAlive(60);  // seconds

// Add reconnection logic in loop()
if (!mqttClient.connected()) {
  reconnect();
}
mqttClient.loop();  // Must call regularly!
```

**Problem**: Wrong topic or format
```cpp
// Debug: Print before publishing
Serial.println("Topic: " + String(mqtt_topic));
Serial.println("Payload: " + payload);

// Subscribe to test topic on ESP32 to verify broker works
mqttClient.subscribe("test/echo");
```

## Performance Comparison

| Method | Average Latency | Pros | Cons |
|--------|----------------|------|------|
| **MQTT (Local)** | ~143ms | Fast, local, no internet | Requires local broker setup |
| **ctop (Cloud)** | ~1500ms | Cloud storage, no local setup | High latency, internet required |
| **Hybrid** | ~143-1500ms | Best of both, reliable | More complex setup |

## Network Requirements

### Firewall Rules

```bash
# Allow MQTT broker port
sudo ufw allow 1883/tcp comment 'MQTT Broker'

# Allow listener HTTP
sudo ufw allow 8018/tcp comment 'Listener Webhook'

# Allow dashboard HTTPS
sudo ufw allow 5000/tcp comment 'Dashboard'
```

### ESP32 Network Configuration

- **WiFi SSID**: Must match 10.x.x.x network
- **IP Range**: 10.3.1.0/24 (typical)
- **Broker IP**: 10.3.1.106 (static recommended)
- **DNS**: Not required for local MQTT

### Network Topology

```
10.3.1.0/24 (Local Network)
├── 10.3.1.1     (Router/Gateway)
├── 10.3.1.106   (Server: Mosquitto + Listener + Dashboard)
├── 10.3.1.50    (ESP32 Classroom 1) 
├── 10.3.1.51    (ESP32 Classroom 2)
└── 10.3.1.x     (Client devices accessing dashboard)
```

## Security Considerations

### Current Setup (Development)
- ✅ Anonymous connections allowed
- ❌ No encryption (plain MQTT)
- ❌ No authentication required

### Production Recommendations
1. **Enable Authentication**:
   ```bash
   # Create password file
   sudo mosquitto_passwd -c /etc/mosquitto/passwd dashboard_user
   
   # Update config
   allow_anonymous false
   password_file /etc/mosquitto/passwd
   ```

2. **Enable TLS Encryption**:
   ```bash
   # Use port 8883 for MQTTS
   listener 8883
   cafile /etc/mosquitto/ca_certificates/ca.crt
   certfile /etc/mosquitto/certs/server.crt
   keyfile /etc/mosquitto/certs/server.key
   ```

3. **Access Control Lists (ACL)**:
   ```
   # /etc/mosquitto/acl
   user esp32_classroom1
   topic write classroom/1/students
   
   user listener_service
   topic read classroom/#
   ```

## Maintenance

### Regular Tasks

```bash
# Check broker health
systemctl status mosquitto

# Monitor connections
mosquitto_sub -h 10.3.1.106 -t '$SYS/#' -v | grep clients

# Check disk space (logs)
sudo du -sh /var/log/mosquitto/

# Backup configuration
sudo cp /etc/mosquitto/conf.d/local.conf ~/mqtt_backup_$(date +%Y%m%d).conf
```

### Log Rotation

```bash
# Create logrotate rule: /etc/logrotate.d/mosquitto
/var/log/mosquitto/*.log {
    daily
    rotate 7
    compress
    delaycompress
    notifempty
    missingok
    postrotate
        systemctl reload mosquitto > /dev/null 2>&1 || true
    endscript
}
```

## References

- **Mosquitto Documentation**: https://mosquitto.org/documentation/
- **PubSubClient Library**: https://github.com/knolleary/pubsubclient
- **MQTT Protocol**: https://mqtt.org/
- **ESP32 MQTT Examples**: https://github.com/espressif/arduino-esp32/tree/master/libraries/PubSubClient

## Support

For issues or questions:
1. Check listener logs: `/tmp/listener.log`
2. Check Mosquitto logs: `/var/log/mosquitto/mosquitto.log`
3. Test broker connectivity: `mosquitto_pub/sub`
4. Verify network connectivity: `ping 10.3.1.106`

---

**Status**: ✅ **MQTT Integration Active and Tested**
- Broker: Running on 10.3.1.106:1883
- Listener: Subscribed to classroom topics
- Dashboard: Receiving data via MQTT with ~143ms latency
- Test message successfully processed: 2 students queued and displayed
