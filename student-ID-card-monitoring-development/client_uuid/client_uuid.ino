#include <BLEDevice.h>

#include <BLEUtils.h>

#include <BLEScan.h>

#include <WiFi.h>

#include <PubSubClient.h>

#include <ArduinoJson.h>

#include <time.h>



// WiFi credentials

// const char* ssid = "SCRC_TEST";
// const char* password = "SCRC_iiith#$2025";

const char* ssid = "IIIT-Guest";
const char* password = "f6s68VHJ89mC";

// NTP Server for time synchronization

const char* ntpServer = "pool.ntp.org";
const long gmtOffset_sec = 19800;  // IST is UTC+5:30 (5.5 * 3600 = 19800)
const int daylightOffset_sec = 0;

// MQTT Configuration
const char* mqtt_server = "ctop.iiit.ac.in";
const int mqtt_port = 1883;

//---------------Class1 node---------------------//

// const char* mqtt_topic = "oneM2M/req/SM01-0032-0001"; 
// const char* mqtt_auth_token = "Bearer 8505f18dc7c511e543e367339ceaa228";
// const char* token_id = "97";

//---------------Class2 node---------------------//

const char* mqtt_topic = "oneM2M/req/SM01-0032-0002"; 
const char* mqtt_auth_token = "Bearer 687212c153e41c24d0ad6cdbf48c2b34";
const char* token_id = "103";

WiFiClient espClient;
PubSubClient mqttClient(espClient);



// Match this with the server service UUID so we only process our servers

#define SERVICE_UUID "12345678-1234-5678-1234-56789abcdef0"
#define MAX_STUDENTS 30  // Maximum number of students



BLEScan* pBLEScan;

// Store student data as simple arrays (more memory efficient than std::map)

uint8_t studentIDs[MAX_STUDENTS];
uint8_t studentStatus[MAX_STUDENTS];
int8_t studentRSSI[MAX_STUDENTS];
uint8_t studentCount = 0;

unsigned long lastPostTime = 0;
const unsigned long POST_INTERVAL = 2000; // 2 seconds

#define MSG_BUFFER_SIZE (1024)  // Buffer size for MQTT message
char msg[MSG_BUFFER_SIZE];

class MyAdvertisedDeviceCallbacks : public BLEAdvertisedDeviceCallbacks {

  void onResult(BLEAdvertisedDevice advertisedDevice) {


    // First check if device advertises our service UUID
    if (!advertisedDevice.haveServiceUUID()) return;
    if (!advertisedDevice.isAdvertisingService(BLEUUID(SERVICE_UUID))) return;
    // Now check manufacturer data
    if (!advertisedDevice.haveManufacturerData()) return;

    std::string mData = advertisedDevice.getManufacturerData();
    if (mData.size() < 2) return;


    uint8_t studentID = (uint8_t)mData[0];
    uint8_t status = (uint8_t)mData[1];
    int8_t rssi = advertisedDevice.getRSSI();


    // Additional validation: only accept student IDs in valid range (1-255)
    if (studentID < 1 || studentID > 255) return;

    // Store/update student data in arrays
    bool found = false;
    for (uint8_t i = 0; i < studentCount; i++) {
      if (studentIDs[i] == studentID) {
        studentStatus[i] = status;
        studentRSSI[i] = rssi;
        found = true;
        break;
      }
    }
    // Add new student if not found and space available
    if (!found && studentCount < MAX_STUDENTS) {
      studentIDs[studentCount] = studentID;
      studentStatus[studentCount] = status;
      studentRSSI[studentCount] = rssi;
      studentCount++;
    }

    // Print student ID, status, and RSSI
    Serial.print("Student ID: ");
    Serial.print(studentID);
    Serial.print(" | Status: ");
    Serial.print(status);
    Serial.print(" | RSSI: ");
    Serial.println(rssi);
  }
};


// Function to connect to MQTT broker
void reconnect() {
  while (!mqttClient.connected()) {
    Serial.print("Attempting MQTT connection...");
    String clientId = "ESP32Client-";
    clientId += String(random(0xffff), HEX);
    
    if (mqttClient.connect(clientId.c_str())) {  // No authentication
      Serial.println("Connected to MQTT Broker");
    } else {
      Serial.print("Failed, rc=");
      Serial.print(mqttClient.state());
      Serial.println(" Trying again in 5 seconds...");
      delay(5000);
    }
  }
}


// Function to post data to CTOP via MQTT
void postDataToCTOP() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi not connected.");
    return;
  }

  if (studentCount == 0) {
    Serial.println("No student data.");
    return;
  }

  // Ensure MQTT connection
  if (!mqttClient.connected()) {
    reconnect();
  }

  // Get current Unix timestamp
  time_t now;
  time(&now);

  // Create JSON document
  StaticJsonDocument<1024> doc;
  
  // Construct JSON payload
  doc["Authentication"] = mqtt_auth_token;
  doc["token_id"] = token_id;

  JsonObject data = doc.createNestedObject("data");
  
  // Build info string with student data
  String infoStr = "{";
  for (uint8_t i = 0; i < studentCount; i++) {
    if (i > 0) infoStr += ",";
    infoStr += "\"stu" + String(studentIDs[i]) + "\":[" + 
               String(studentStatus[i]) + "," + String(studentRSSI[i]) + "]";
  }
  infoStr += "}";
  
  data["info"] = infoStr;
  data["timestamp"] = String(now);

  // Serialize JSON to a char array
  serializeJson(doc, msg, MSG_BUFFER_SIZE);
  Serial.print("Publishing message: ");
  Serial.println(msg);
  mqttClient.publish(mqtt_topic, msg);
}



void setup() {

  Serial.begin(115200);



  // Connect to WiFi

  Serial.println("Connecting WiFi...");

  WiFi.begin(ssid, password);

  int attempts = 0;

  while (WiFi.status() != WL_CONNECTED && attempts < 20) {

    delay(500);

    Serial.print(".");

    attempts++;

  }

  

  if (WiFi.status() == WL_CONNECTED) {

    Serial.println("\nWiFi connected");

    Serial.println(WiFi.localIP());



    // Configure time with NTP server and block until we have a real epoch

    configTime(gmtOffset_sec, daylightOffset_sec, ntpServer);

    Serial.print("Syncing time");



    // Block (indefinitely) until epoch time is available

    while (time(nullptr) < 100000) {

      delay(500);

      Serial.print(".");

    }

    Serial.println();



    time_t now = time(nullptr);

    Serial.print("Time synced! Current timestamp: ");

    Serial.println(now);

  } else {

    Serial.println("\nWiFi failed!");

  }



  // Initialize BLE

  BLEDevice::init("");

  esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_SCAN, ESP_PWR_LVL_N12);



  pBLEScan = BLEDevice::getScan();

  pBLEScan->setAdvertisedDeviceCallbacks(new MyAdvertisedDeviceCallbacks());

  pBLEScan->setActiveScan(true);

  pBLEScan->setInterval(100);

  pBLEScan->setWindow(99);

  

  // Initialize MQTT
  mqttClient.setServer(mqtt_server, mqtt_port);
  mqttClient.setBufferSize(1024);  // Increase buffer size for larger messages
  
  Serial.println("Client started");

  lastPostTime = millis();

}



void loop() {

  // Maintain MQTT connection
  if (!mqttClient.connected()) {
    reconnect();
  }
  mqttClient.loop();

  // Scan for BLE devices

  pBLEScan->start(2, false);

  delay(300);

  

  // Check if it's time to post data to CTOP

  unsigned long currentTime = millis();

  if (currentTime - lastPostTime >= POST_INTERVAL) {

    postDataToCTOP();

    lastPostTime = currentTime;

  }

}