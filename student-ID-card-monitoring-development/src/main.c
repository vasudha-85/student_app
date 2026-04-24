#include <zephyr/kernel.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/uuid.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/logging/log.h>

LOG_MODULE_REGISTER(tag_scanner_compat, LOG_LEVEL_INF);

#define STUDENT_ID 123   
#define BUTTON_PIN 6     // P0.06 - Safe for nRF52820
#define LED_PIN 17       // P0.17 - Safe for nRF52820 (onboard LED)
#define DANGER_DURATION_MS 2500  // 2.5 seconds burst mode

static const struct device *gpio_dev = DEVICE_DT_GET(DT_NODELABEL(gpio0));

// Custom 128-bit UUID matching ESP32 client: 12345678-1234-5678-1234-56789abcdef0
static const uint8_t student_tag_uuid[16] = {
    0xf0, 0xde, 0xbc, 0x9a, 0x78, 0x56, 0x34, 0x12,
    0x78, 0x56, 0x34, 0x12, 0x78, 0x56, 0x34, 0x12
};

// Manufacturer data: Student ID (1 byte) + Status (1 byte) - NO Company ID
static uint8_t mfg_data[] = {
    STUDENT_ID,      // Student ID - byte [0]
    0x00             // Status: 0=safe, 1=danger - byte [1]
};

static const struct bt_data ad[] = {
    BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
    BT_DATA(BT_DATA_UUID128_ALL, student_tag_uuid, sizeof(student_tag_uuid)),
    BT_DATA(BT_DATA_MANUFACTURER_DATA, mfg_data, sizeof(mfg_data)),
};

// Normal mode: 5 second interval
static struct bt_le_adv_param adv_param_normal = {
    .id = BT_ID_DEFAULT,
    .sid = 0,
    .secondary_max_skip = 0,
    .options = BT_LE_ADV_OPT_NONE,
    .interval_min = 8000, // 5000ms / 0.625ms = 8000
    .interval_max = 8000, 
    .peer = NULL,
};

// Danger mode: 500ms interval
static struct bt_le_adv_param adv_param_danger = {
    .id = BT_ID_DEFAULT,
    .sid = 0,
    .secondary_max_skip = 0,
    .options = BT_LE_ADV_OPT_NONE,
    .interval_min = 800,  // 500ms / 0.625ms = 800
    .interval_max = 800, 
    .peer = NULL,
};

void update_advertising(uint8_t new_status) {
    mfg_data[1] = new_status;  // Update status byte at index 1
    bt_le_adv_update_data(ad, ARRAY_SIZE(ad), NULL, 0);
    gpio_pin_set(gpio_dev, LED_PIN, new_status);
}

void switch_advertising_mode(bool danger_mode) {
    int err;
    
    // Stop current advertising
    err = bt_le_adv_stop();
    if (err) {
        LOG_ERR("Failed to stop advertising (err %d)", err);
        return;
    }
    
    // Start with new parameters
    if (danger_mode) {
        err = bt_le_adv_start(&adv_param_danger, ad, ARRAY_SIZE(ad), NULL, 0);
        LOG_WRN("DANGER mode: 500ms x 2.5s");
    } else {
        err = bt_le_adv_start(&adv_param_normal, ad, ARRAY_SIZE(ad), NULL, 0);
        LOG_INF("NORMAL mode: 5s");
    }
    
    if (err) {
        LOG_ERR("Failed to restart advertising (err %d)", err);
    }
}

void trigger_immediate_advertisement(void) {
    // Force immediate advertisement by restarting with same params
    int err = bt_le_adv_stop();
    if (!err) {
        bt_le_adv_start(&adv_param_danger, ad, ARRAY_SIZE(ad), NULL, 0);
        LOG_WRN("Immediate DANGER broadcast!");
    }
}

int main(void) {
    int err;
    int64_t danger_start_time = 0;
    bool danger_active = false;

    // Wait for device initialization
    k_msleep(100);

    // Check if GPIO device is ready
    if (!device_is_ready(gpio_dev)) {
        printk("ERROR: GPIO device not ready\n");
        return -1;
    }

    // Configure LED pin (output)
    err = gpio_pin_configure(gpio_dev, LED_PIN, GPIO_OUTPUT_INACTIVE);
    if (err) {
        printk("ERROR: Failed to configure LED pin %d (err %d)\n", LED_PIN, err);
        return -1;
    }

    // Configure button pin (input with pull-up)
    err = gpio_pin_configure(gpio_dev, BUTTON_PIN, GPIO_INPUT | GPIO_PULL_UP);
    if (err) {
        printk("ERROR: Failed to configure button pin %d (err %d)\n", BUTTON_PIN, err);
        return -1;
    }

    // Initialize Bluetooth
    err = bt_enable(NULL);
    if (err) {
        printk("ERROR: Bluetooth init failed (err %d)\n", err);
        return -1;
    }

    // Small delay after BT init
    k_msleep(100);

    // Start advertising in normal mode
    err = bt_le_adv_start(&adv_param_normal, ad, ARRAY_SIZE(ad), NULL, 0);
    if (err) {
        printk("ERROR: Advertising failed to start (err %d)\n", err);
        return -1;
    }

    LOG_INF("Tag Online (5s Heartbeat). ID: %d", STUDENT_ID);
    LOG_INF("GPIO: Button=P0.%d, LED=P0.%d", BUTTON_PIN, LED_PIN);

    while (1) {
        int64_t now = k_uptime_get();
        int btn_pressed = (gpio_pin_get(gpio_dev, BUTTON_PIN) == 0);

        if (btn_pressed && !danger_active) {
            // Button pressed AND not already in danger mode
            LOG_WRN("DANGER BUTTON PRESSED!");
            danger_active = true;
            danger_start_time = now;
            
            // Immediate actions
            update_advertising(1);              // Set status to danger
            trigger_immediate_advertisement();  // Send IMMEDIATELY
            switch_advertising_mode(true);      // Continue at 500ms
        }
        
        // Auto-clear danger after 2.5sc seconds (ignore button state)
        if (danger_active && (now - danger_start_time >= DANGER_DURATION_MS)) {
            LOG_INF("✓ 2.5s burst complete - Back to SAFE");
            update_advertising(0);
            switch_advertising_mode(false);  // Back to 5s
            danger_active = false;
        }

        k_msleep(50); // Poll every 50ms for button detection
    }
    return 0;
}