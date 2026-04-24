#!/usr/bin/env python3
"""
Test multi-classroom RSSI-based location tracking
Sends sample data from two classroom nodes to the listener
"""
import requests
import json
import time

LISTENER_URL = "http://localhost:8018/listener"

# Sample data from Classroom 1 (Node 1)
# pi: "3-20251209110520955196"
classroom1_data = {
    "m2m:cin": {
        "pi": "3-20251209110520955196",
        "con": "['{\"stu12\":[0,-65],\"stu123\":[0,-53]}', '1768202671']"
    }
}

# Sample data from Classroom 2 (Node 2)
# pi: "3-20260112064725093216"
# stu12 has better RSSI here (-49 > -65), so should show in Classroom 2
# stu123 has worse RSSI here (-62 < -53), so should show in Classroom 1
classroom2_data = {
    "m2m:cin": {
        "pi": "3-20260112064725093216",
        "con": "['{\"stu123\":[0,-62],\"stu12\":[1,-49]}', '1768203240']"
    }
}

def send_notification(data, classroom_name):
    """Send notification to listener"""
    try:
        print(f"\n📤 Sending data from {classroom_name}...")
        print(f"   Data: {json.dumps(data, indent=2)}")
        
        response = requests.post(LISTENER_URL, json=data)
        print(f"   ✅ Response: {response.status_code}")
        print(f"   {response.json()}")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")

def main():
    print("=" * 60)
    print("Multi-Classroom RSSI-Based Location Test")
    print("=" * 60)
    
    print("\n📋 Test Scenario:")
    print("  - stu12:")
    print("    * Classroom 1 (Node 1): danger=0, rssi=-65 dBm")
    print("    * Classroom 2 (Node 2): danger=1, rssi=-49 dBm ← BEST SIGNAL")
    print("    * Expected: Show in Classroom 2 (stronger signal)")
    print()
    print("  - stu123:")
    print("    * Classroom 1 (Node 1): danger=0, rssi=-53 dBm ← BEST SIGNAL")
    print("    * Classroom 2 (Node 2): danger=0, rssi=-62 dBm")
    print("    * Expected: Show in Classroom 1 (stronger signal)")
    
    # Send data from Classroom 1
    send_notification(classroom1_data, "Classroom 1")
    time.sleep(1)
    
    # Send data from Classroom 2
    send_notification(classroom2_data, "Classroom 2")
    time.sleep(1)
    
    print("\n" + "=" * 60)
    print("✅ Test data sent!")
    print("=" * 60)
    print("\n📊 Check the dashboard at: https://localhost:5000")
    print("   Expected results:")
    print("   ✓ Classroom tabs should show: 'All', 'Classroom 1', 'Classroom 2'")
    print("   ✓ stu12 should appear in Classroom 2 (RSSI: -49 dBm)")
    print("   ✓ stu123 should appear in Classroom 1 (RSSI: -53 dBm)")
    print("   ✓ RSSI values should be displayed on student cards")
    print("   ✓ Classroom location badge should show on each card")

if __name__ == "__main__":
    main()
