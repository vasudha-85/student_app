LED pin = P0.17
BUTTON pin = P0.06


production sample code:

prj.conf :

# --- BLUETOOTH CONFIGURATION ---
CONFIG_BT=y
CONFIG_BT_PERIPHERAL=y
CONFIG_BT_DEVICE_NAME="SCRC_Tag"
# 0dBm is the sweet spot for CR2032 (range vs power)
CONFIG_BT_CTLR_TX_PWR_0=y

# --- CLOCK CONFIGURATION (CRITICAL FOR BATTERY) ---
# Use External Crystal (32.768kHz) for precision
CONFIG_CLOCK_CONTROL_NRF_K32SRC_XTAL=y
# Explicitly disable Internal RC to prevent calibration wake-ups
CONFIG_CLOCK_CONTROL_NRF_K32SRC_RC=n
CONFIG_CLOCK_CONTROL_NRF_K32SRC_RC_CALIBRATION=n

# --- POWER MANAGEMENT ---
CONFIG_PM=y
CONFIG_DEVICE_POWER_MANAGEMENT=y
CONFIG_GPIO=y

# --- SILENCE IS GOLDEN (DISABLE LOGGING) ---
# Disabling these saves ~500uA to 2mA constant drain
CONFIG_SERIAL=n
CONFIG_UART_CONSOLE=n
CONFIG_CONSOLE=n
CONFIG_LOG=n
CONFIG_PRINTK=n
CONFIG_USE_SEGGER_RTT=n
CONFIG_LOG_BACKEND_RTT=n

Tag code main.c :

/*
 * SCRC Industrial Tag Firmware
 * Hardware: nRF52820 | P0.06 (Button) | P0.17 (LED) | External Crystal
 * Logic: Safe (10s interval) -> Button -> Danger (5s interval for 16s)
 */

#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/hci.h>

/* --- USER CONFIGURATION --- */
#define STUDENT_ID       42    // <--- CHANGE THIS FOR EACH TAG
#define BUTTON_PIN       6     // P0.06 (Input Pull-Up)
#define LED_PIN          17    // P0.17 (Active High)

/* --- TIMING CONSTANTS --- */
// Safe Mode: Advertise every 10 seconds (10000ms)
// Min/Max range allows the radio to jitter slightly to avoid collisions
#define ADV_INTERVAL_SAFE   BT_LE_ADV_PARAM(BT_LE_ADV_OPT_NONE, \
                                            BT_MS_TO_TICKS(10000), \
                                            BT_MS_TO_TICKS(10050), NULL)

// Danger Mode: Advertise every 5 seconds (5000ms)
#define ADV_INTERVAL_DANGER BT_LE_ADV_PARAM(BT_LE_ADV_OPT_NONE, \
                                            BT_MS_TO_TICKS(5000), \
                                            BT_MS_TO_TICKS(5050), NULL)

// Lockout Duration: 16 seconds (Ensures 3 packets: 0s, 5s, 10s, + buffer)
#define DANGER_DURATION     K_SECONDS(16)

/* --- GLOBALS --- */
static const struct device *gpio_dev = DEVICE_DT_GET(DT_NODELABEL(gpio0));
static struct gpio_callback button_cb_data;

// Lock to prevent button re-triggering during the danger window
static bool danger_mode_active = false;

// Work item to handle the timeout (Revert to Safe)
static struct k_work_delayable revert_work;

/* --- BLUETOOTH DATA STRUCTURE --- */
// Packet format: [Company ID (2B)] [Student ID (1B)] [Status (1B)]
struct manufacturer_data {
    uint16_t company_id; 
    uint8_t  id;
    uint8_t  status; // 0 = Safe, 1 = Danger
} __packed;

// Default Data: Company ID 0xFFFF (Test), Student ID, Status 0
static struct manufacturer_data m_data = { 
    .company_id = 0xFFFF, 
    .id = STUDENT_ID, 
    .status = 0 
};

static const struct bt_data ad[] = {
    BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
    BT_DATA(BT_DATA_MANUFACTURER_DATA, &m_data, sizeof(m_data)),
};

/* --- FUNCTION: Revert to Safe Mode --- */
/* Executed automatically by the system timer after 16 seconds */
void revert_to_safe(struct k_work *item)
{
    // 1. Reset Status
    m_data.status = 0; 
    
    // 2. Stop Danger Advertising
    bt_le_adv_stop();

    // 3. Update Packet & Restart with SLOW interval (10s)
    bt_le_adv_update_data(ad, ARRAY_SIZE(ad), NULL, 0);
    bt_le_adv_start(ADV_INTERVAL_SAFE, ad, ARRAY_SIZE(ad), NULL, 0);

    // 4. Unlock Button & Turn off LED (Just in case)
    gpio_pin_set(gpio_dev, LED_PIN, 0);
    danger_mode_active = false;
}

/* --- FUNCTION: Button Interrupt Handler --- */
/* Runs immediately when button is pressed */
void button_handler(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
    // If locked, ignore this press completely
    if (danger_mode_active) {
        return;
    }

    // Verify button is actually pressed (Low)
    if (gpio_pin_get(dev, BUTTON_PIN) == 0) {
        
        // 1. Set Lock
        danger_mode_active = true;

        // 2. Set Danger Status
        m_data.status = 1;

        // 3. Visual Feedback (Optional - Flash LED briefly? Or keep OFF for power?)
        // Currently keeping OFF to save battery as per request.
        // gpio_pin_set(dev, LED_PIN, 1); 

        // 4. Stop Safe Advertising
        bt_le_adv_stop();

        // 5. Restart with FAST interval (5s)
        bt_le_adv_update_data(ad, ARRAY_SIZE(ad), NULL, 0);
        bt_le_adv_start(ADV_INTERVAL_DANGER, ad, ARRAY_SIZE(ad), NULL, 0);

        // 6. Start the 16-second countdown
        k_work_schedule(&revert_work, DANGER_DURATION);
    }
}

int main(void)
{
    if (!device_is_ready(gpio_dev)) return 0;

    // A. Initialize the Timer
    k_work_init_delayable(&revert_work, revert_to_safe);

    // B. Configure Pins (Anti-Leak Setup)
    // LED: Output, initialized to 0 (OFF)
    gpio_pin_configure(gpio_dev, LED_PIN, GPIO_OUTPUT_INACTIVE);
    
    // Button: Input, Pull-Up, Interrupt on Falling Edge (Press)
    gpio_pin_configure(gpio_dev, BUTTON_PIN, GPIO_INPUT | GPIO_PULL_UP);
    gpio_pin_interrupt_configure(gpio_dev, BUTTON_PIN, GPIO_INT_EDGE_FALLING);
    
    gpio_init_callback(&button_cb_data, button_handler, BIT(BUTTON_PIN));
    gpio_add_callback(gpio_dev, &button_cb_data);

    // C. Start Bluetooth
    bt_enable(NULL);

    // D. Start "Safe Mode" Advertising
    bt_le_adv_start(ADV_INTERVAL_SAFE, ad, ARRAY_SIZE(ad), NULL, 0);

    // E. Enter System ON Sleep (Forever)
    // The CPU will now sleep until the Button Interrupt or BLE Timer wakes it.
    return 0;
}