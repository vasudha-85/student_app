#include <BLEDevice.h>
#include <BLEUtils.h>
#include <BLEScan.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <time.h>

// Debug mode - set to 0 for production (minimal serial output)
#define DEBUG_MODE 0

// WiFi credentials
const char* ssid = "IIIT-Guest";
const char* password = "f6s68VHJ89mC";

// NTP Server
const char* ntpServer = "pool.ntp.org";
const long gmtOffset_sec = 19800;
const int daylightOffset_sec = 0;

// MQTT Configuration
const char* mqtt_server = "10.3.1.106";
const int mqtt_port = 1883;


// Classroom Configuration
// Change these based on your classroom:
// Classroom 1: topic="classroom/1/students", pi="3-20260217125453300331"
// Classroom 2: topic="classroom/2/students", pi="3-20260121101318199168"

const char* mqtt_topic = "classroom/1/students";
const char* classroom_pi = "3-20260217125453300331";
const int classroom_number = 1;



// Debug print macros
#if DEBUG_MODE
  #define DEBUG_PRINT(x) Serial.print(x)
  #define DEBUG_PRINTLN(x) Serial.println(x)
#else
  #define DEBUG_PRINT(x)
  #define DEBUG_PRINTLN(x)
#endif

#define SERVICE_UUID "12345678-1234-5678-1234-56789abcdef0"
#define MAX_STUDENTS 30
#define POST_INTERVAL 2000
#define MSG_BUFFER_SIZE 1024

WiFiClient espClient;
PubSubClient mqttClient(espClient);
BLEScan* pBLEScan;

// Student data storage (array-based for efficiency)
uint8_t studentIDs[MAX_STUDENTS];
uint8_t studentStatus[MAX_STUDENTS];
int8_t studentRSSI[MAX_STUDENTS];
uint8_t studentCount = 0;

unsigned long lastPostTime = 0;
char msg[MSG_BUFFER_SIZE];

class MyAdvertisedDeviceCallbacks : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice advertisedDevice) {
    if (!advertisedDevice.haveServiceUUID() || 
        !advertisedDevice.isAdvertisingService(BLEUUID(SERVICE_UUID)) ||
        !advertisedDevice.haveManufacturerData()) return;

    std::string mData = advertisedDevice.getManufacturerData();
    if (mData.size() < 2) return;

    uint8_t studentID = (uint8_t)mData[0];
    if (studentID < 1) return;
    
    uint8_t status = (uint8_t)mData[1];
    int8_t rssi = advertisedDevice.getRSSI();

    // Update existing or add new student
    for (uint8_t i = 0; i < studentCount; i++) {
      if (studentIDs[i] == studentID) {
        studentStatus[i] = status;
        studentRSSI[i] = rssi;
        DEBUG_PRINT("Upd:"); DEBUG_PRINT(studentID); 
        DEBUG_PRINT(","); DEBUG_PRINT(status);
        DEBUG_PRINT(","); DEBUG_PRINTLN(rssi);
        return;
      }
    }
    
    if (studentCount < MAX_STUDENTS) {
      studentIDs[studentCount] = studentID;
      studentStatus[studentCount] = status;
      studentRSSI[studentCount] = rssi;
      studentCount++;
      DEBUG_PRINT("New:"); DEBUG_PRINT(studentID); 
      DEBUG_PRINT(","); DEBUG_PRINT(status);
      DEBUG_PRINT(","); DEBUG_PRINTLN(rssi);
    }
  }
};


void reconnect() {
  if (mqttClient.connected()) return;
  
  char clientId[32];
  snprintf(clientId, sizeof(clientId), "ESP32_C%d_%04X", classroom_number, random(0xffff));
  
  DEBUG_PRINT("MQTT...")
  if (mqttClient.connect(clientId)) {
    DEBUG_PRINTLN("OK");
  } else {
    Serial.print("MQTT ERR:");
    Serial.println(mqttClient.state());
    delay(3000);
  }
}


void postDataToLocalMQTT() {
  if (WiFi.status() != WL_CONNECTED || studentCount == 0) return;
  
  if (!mqttClient.connected()) reconnect();
  if (!mqttClient.connected()) return;

  time_t now = time(nullptr);
  // Fallback to millis if NTP not synced
  if (now < 100000) now = millis() / 1000;
  
  // Build JSON manually (lighter than ArduinoJson)
  char* ptr = msg;
  int remaining = MSG_BUFFER_SIZE;
  
  // Start with info field
  int written = snprintf(ptr, remaining, "{\"info\":\"{\\\"stu%d\\\":[%d,%d]",
                         studentIDs[0], studentStatus[0], studentRSSI[0]);
  ptr += written;
  remaining -= written;
  
  // Add remaining students
  for (uint8_t i = 1; i < studentCount && remaining > 50; i++) {
    written = snprintf(ptr, remaining, ",\\\"stu%d\\\":[%d,%d]",
                       studentIDs[i], studentStatus[i], studentRSSI[i]);
    ptr += written;
    remaining -= written;
  }
  
  // Close info and add timestamp and pi
  snprintf(ptr, remaining, "}\",\"timestamp\":\"%ld\",\"pi\":\"%s\"}",
           now, classroom_pi);
  
  DEBUG_PRINT("Pub:"); DEBUG_PRINTLN(studentCount);
  
  if (mqttClient.publish(mqtt_topic, msg)) {
    Serial.print(".");  // Progress indicator
  } else {
    Serial.println("PUB FAIL");
  }
}



void setup() {
  Serial.begin(115200);
  
  // WiFi connection (fast and efficient)
  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);
  
  uint8_t attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts++ < 40) {
    delay(250);
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("WiFi:"); Serial.println(WiFi.localIP());
    
    // NTP sync with timeout (don't block forever)
    configTime(gmtOffset_sec, daylightOffset_sec, ntpServer);
    uint8_t ntpAttempts = 0;
    while (time(nullptr) < 100000 && ntpAttempts++ < 20) {
      delay(200);
      Serial.print(".");
    }
    
    if (time(nullptr) >= 100000) {
      Serial.print("\nTime:"); Serial.println(time(nullptr));
    } else {
      Serial.println("\nNTP timeout, continuing...");
    }
  } else {
    Serial.println("WiFi FAIL");
  }
  
  // BLE initialization (optimized settings)
  BLEDevice::init("");
  esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_SCAN, ESP_PWR_LVL_N12);
  
  pBLEScan = BLEDevice::getScan();
  pBLEScan->setAdvertisedDeviceCallbacks(new MyAdvertisedDeviceCallbacks());
  pBLEScan->setActiveScan(true);
  pBLEScan->setInterval(100);
  pBLEScan->setWindow(99);
  
  // MQTT setup
  mqttClient.setServer(mqtt_server, mqtt_port);
  mqttClient.setBufferSize(MSG_BUFFER_SIZE);
  mqttClient.setKeepAlive(60);
  
  Serial.print("Broker:"); Serial.print(mqtt_server);
  Serial.print(":"); Serial.println(mqtt_port);
  Serial.print("Topic:"); Serial.println(mqtt_topic);
  Serial.print("Classroom:"); Serial.println(classroom_number);
  Serial.println("Ready");
  
  lastPostTime = millis();
}



void loop() {
  // Maintain MQTT (fast reconnect if needed)
  if (!mqttClient.connected()) reconnect();
  mqttClient.loop();
  
  // BLE scan (2 seconds)
  pBLEScan->start(2, false);
  
  // Post data every POST_INTERVAL
  if (millis() - lastPostTime >= POST_INTERVAL) {
    postDataToLocalMQTT();
    lastPostTime = millis();
  }
}