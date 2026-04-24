#include <BLEDevice.h>
#include <BLEUtils.h>
#include <BLEScan.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <time.h>

// WiFi credentials
const char* ssid = "SCRC_TEST";
const char* password = "SCRC_iiith#$2025";

// NTP Server for time synchronization
const char* ntpServer = "pool.ntp.org";
const long gmtOffset_sec = 19800;  // IST is UTC+5:30 (5.5 * 3600 = 19800)
const int daylightOffset_sec = 0;

// Match this with the server service UUID so we only process our servers
#define SERVICE_UUID "12345678-1234-5678-1234-56789abcdef0"
#define MAX_STUDENTS 30  // Maximum number of students

BLEScan* pBLEScan;

// Store student data as simple arrays (more memory efficient than std::map)
uint8_t studentIDs[MAX_STUDENTS];
uint8_t studentStatus[MAX_STUDENTS];
uint8_t studentCount = 0;

unsigned long lastPostTime = 0;
const unsigned long POST_INTERVAL = 5000; // 5 seconds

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

    // Additional validation: only accept student IDs in valid range (1-255)
    if (studentID < 1 || studentID > 255) return;

    // Store/update student data in arrays
    bool found = false;
    for (uint8_t i = 0; i < studentCount; i++) {
      if (studentIDs[i] == studentID) {
        studentStatus[i] = status;
        found = true;
        break;
      }
    }
    
    // Add new student if not found and space available
    if (!found && studentCount < MAX_STUDENTS) {
      studentIDs[studentCount] = studentID;
      studentStatus[studentCount] = status;
      studentCount++;
    }

    // Print student ID and status
    Serial.print("Student ID: ");
    Serial.print(studentID);
    Serial.print(" | Status: ");
    Serial.println(status);
  }
};

// Function to post data to CTOP
void postDataToCTOP() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi not connected.");
    return;
  }

  if (studentCount == 0) {
    Serial.println("No student data.");
    return;
  }

  HTTPClient http;
  http.begin("https://ctop.iiit.ac.in/api/nodes/create-cin/97");
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", "Bearer 8505f18dc7c511e543e367339ceaa228");
  
  // Get current Unix timestamp
  time_t now;
  time(&now);
  
  // Build info as a JSON string (CTOP expects info to be a string, not object)
  String infoString = "{";
  for (uint8_t i = 0; i < studentCount; i++) {
    if (i > 0) infoString += ",";
    infoString += "\\\"stu" + String(studentIDs[i]) + "\\\":" + String(studentStatus[i]);
  }
  infoString += "}";
  
  // Build the full request body with info and timestamp as strings
  String requestBody = "{\"info\":\"" + infoString + "\",\"timestamp\":\"" + String(now) + "\"}";
  
  Serial.println("Posting:");
  Serial.println(requestBody);
  
  int httpResponseCode = http.POST(requestBody);
  if (httpResponseCode > 0) {
    String response = http.getString();
    Serial.print("Response: ");
    Serial.println(httpResponseCode);
    Serial.println(response);
  } else {
    Serial.print("Error: ");
    Serial.println(httpResponseCode);
  }
  http.end();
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
  
  Serial.println("Client started");
  lastPostTime = millis();
}

void loop() {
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
