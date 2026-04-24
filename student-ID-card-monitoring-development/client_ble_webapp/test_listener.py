#!/usr/bin/env python3
"""
Test script for IoT Listener
Sends sample notifications to the listener service
Supports both legacy and OneM2M (M2M) formats
"""
import requests
import json
import time
import sys
from datetime import datetime

LISTENER_URL = "http://localhost:8018"

def send_notification(server_id, danger_status):
    """Send a notification to the listener (legacy format)"""
    try:
        url = f"{LISTENER_URL}/listener"
        data = {
            "server_id": server_id,
            "danger": danger_status,
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        response = requests.post(url, json=data)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Sent: Server {server_id} Data: {danger_status}")
            print(f"   Queue size: {result.get('queue_size', 'unknown')}")
            return True
        else:
            print(f"❌ Failed (HTTP {response.status_code})")
            print(f"   {response.text}")
            return False
    
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to listener at {LISTENER_URL}")
        print(f"   Make sure listener is running: python listener.py")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def send_m2m_notification(student_data):
    """
    Send a OneM2M (M2M) format notification.
    
    Args:
        student_data: Dict like {"stu12": 0, "stu123": 1}
    """
    try:
        url = f"{LISTENER_URL}/listener"
        
        # Create M2M format notification
        timestamp_epoch = int(time.time())
        
        data = {
            "m2m:sgn": {
                "m2m:nev": {
                    "m2m:rep": {
                        "m2m:cin": {
                            "rn": "test_node",
                            "ty": 4,
                            "ri": "resource_001",
                            "pi": "parent_001",
                            "ct": datetime.now().isoformat(),
                            "lt": datetime.now().isoformat(),
                            "lbl": ["classroom_monitor"],
                            "st": 0,
                            "cnf": "text/plain:0",
                            "cs": 6,
                            "con": [
                                json.dumps(student_data),  # Info as JSON string
                                str(timestamp_epoch)        # Timestamp as string
                            ]
                        }
                    },
                    "m2m:rss": 1
                },
                "m2m:sud": False,
                "m2m:sur": "subscription_001"
            }
        }
        
        response = requests.post(url, json=data)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ M2M Notification sent")
            print(f"   Students: {list(student_data.keys())}")
            print(f"   Parsed: {result.get('students_parsed', 0)} students")
            print(f"   Queue size: {result.get('queue_size', 'unknown')}")
            return True
        else:
            print(f"❌ Failed (HTTP {response.status_code})")
            print(f"   {response.text}")
            return False
    
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to listener at {LISTENER_URL}")
        print(f"   Make sure listener is running: python listener.py")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def check_health():
    """Check listener health"""
    try:
        url = f"{LISTENER_URL}/listener"
        response = requests.get(url)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Listener is running")
            print(f"   Status: {data.get('status')}")
            print(f"   Queue size: {data.get('notifications_count')}")
            return True
        else:
            print(f"❌ Listener returned error: {response.status_code}")
            return False
    
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to listener at {LISTENER_URL}")
        return False


def view_notifications():
    """View all queued notifications"""
    try:
        url = f"{LISTENER_URL}/notifications"
        response = requests.get(url)
        
        if response.status_code == 200:
            data = response.json()
            count = data.get('count', 0)
            notifications = data.get('notifications', [])
            
            print(f"📨 Total notifications: {count}")
            for i, notif in enumerate(notifications[-10:], 1):  # Show last 10
                print(f"\n   [{i}] {notif}")
        else:
            print(f"❌ Error: {response.status_code}")
    
    except Exception as e:
        print(f"❌ Error: {e}")


def clear_notifications():
    """Clear all notifications"""
    try:
        url = f"{LISTENER_URL}/notifications/clear"
        response = requests.get(url)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Cleared {data.get('count')} notifications")
        else:
            print(f"❌ Error: {response.status_code}")
    
    except Exception as e:
        print(f"❌ Error: {e}")


def interactive_mode():
    """Interactive mode for sending notifications"""
    print("\n" + "=" * 60)
    print("IoT Listener Test - Interactive Mode")
    print("=" * 60)
    print("\nCommands:")
    print("  send <id> <danger>  - Send notification (e.g., 'send 1 0')")
    print("  m2m                 - Send M2M format notification")
    print("  status              - Check listener status")
    print("  view                - View queued notifications")
    print("  clear               - Clear notification queue")
    print("  demo                - Send demo sequence")
    print("  m2m-demo            - Send M2M demo sequence")
    print("  exit                - Exit")
    print()
    
    while True:
        try:
            cmd = input("Enter command: ").strip().lower()
            
            if not cmd:
                continue
            
            elif cmd == 'exit':
                print("👋 Goodbye!")
                break
            
            elif cmd == 'status':
                check_health()
            
            elif cmd == 'view':
                view_notifications()
            
            elif cmd == 'clear':
                clear_notifications()
            
            elif cmd == 'demo':
                print("\n🎬 Running demo sequence...\n")
                demo_sequence()
            
            elif cmd == 'm2m-demo':
                print("\n🎬 Running M2M demo sequence...\n")
                m2m_demo_sequence()
            
            elif cmd == 'm2m':
                print("\nEnter student data (e.g., stu1:0,stu2:1,stu3:0):")
                student_input = input("  > ").strip()
                if student_input:
                    try:
                        # Parse input like "stu1:0,stu2:1"
                        student_data = {}
                        for pair in student_input.split(','):
                            stu_id, danger = pair.strip().split(':')
                            student_data[stu_id] = int(danger)
                        send_m2m_notification(student_data)
                    except Exception as e:
                        print(f"❌ Invalid format: {e}")
                        print("   Example: stu1:0,stu2:1,stu3:0")
            
            elif cmd.startswith('send'):
                parts = cmd.split()
                if len(parts) == 3:
                    try:
                        server_id = int(parts[1])
                        danger = int(parts[2])
                        send_notification(server_id, danger)
                    except ValueError:
                        print("❌ Invalid format. Use: send <id> <danger>")
                        print("   Example: send 1 0  or  send 3 1")
                else:
                    print("❌ Usage: send <id> <danger>")
            
            else:
                print(f"❌ Unknown command: {cmd}")
        
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}")


def demo_sequence():
    """Send a demo sequence of notifications"""
    demo_data = [
        (1, 0, "Rajesh Kumar - Safe"),
        (2, 0, "Priya Sharma - Safe"),
        (3, 0, "Amit Patel - Safe"),
        (1, 1, "Rajesh Kumar - DANGER!"),
        (2, 0, "Priya Sharma - Safe"),
        (3, 1, "Amit Patel - DANGER!"),
        (1, 0, "Rajesh Kumar - Safe (recovered)"),
        (3, 0, "Amit Patel - Safe (recovered)"),
    ]
    
    for server_id, danger, desc in demo_data:
        print(f"📨 {desc}")
        send_notification(server_id, danger)
        time.sleep(1)
    
    print("\n✅ Demo sequence complete!")


def m2m_demo_sequence():
    """Send a demo sequence of M2M format notifications"""
    print("🎬 M2M Demo Sequence - Simulating IoT Platform Notifications\n")
    
    # Sequence 1: All students safe
    print("📨 [1/5] All students safe...")
    send_m2m_notification({
        "stu1": 0,
        "stu2": 0,
        "stu3": 0,
        "stu4": 0
    })
    time.sleep(2)
    
    # Sequence 2: Student 1 in danger
    print("\n📨 [2/5] Student 1 in danger!")
    send_m2m_notification({
        "stu1": 1,
        "stu2": 0,
        "stu3": 0,
        "stu4": 0
    })
    time.sleep(2)
    
    # Sequence 3: Multiple students in danger
    print("\n📨 [3/5] Students 1 and 3 in danger!")
    send_m2m_notification({
        "stu1": 1,
        "stu2": 0,
        "stu3": 1,
        "stu4": 0
    })
    time.sleep(2)
    
    # Sequence 4: Student 1 recovered, student 3 still in danger
    print("\n📨 [4/5] Student 1 recovered...")
    send_m2m_notification({
        "stu1": 0,
        "stu2": 0,
        "stu3": 1,
        "stu4": 0
    })
    time.sleep(2)
    
    # Sequence 5: All students safe again
    print("\n📨 [5/5] All students safe!")
    send_m2m_notification({
        "stu1": 0,
        "stu2": 0,
        "stu3": 0,
        "stu4": 0
    })
    
    print("\n✅ M2M Demo sequence complete!")
    print("   Check dashboard at https://localhost:5000 to see updates")


def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        cmd = sys.argv[1].lower()
        
        if cmd == 'demo':
            print("=" * 60)
            print("IoT Listener Test - Demo Sequence")
            print("=" * 60)
            
            # Check health first
            print("\n🔍 Checking listener health...")
            if not check_health():
                print("\n❌ Please start the listener first:")
                print("   python listener.py")
                return
            
            # Run demo
            print()
            demo_sequence()
        
        elif cmd == 'm2m-demo':
            print("=" * 60)
            print("IoT Listener Test - M2M Demo Sequence")
            print("=" * 60)
            
            # Check health first
            print("\n🔍 Checking listener health...")
            if not check_health():
                print("\n❌ Please start the listener first:")
                print("   python listener.py")
                return
            
            # Run M2M demo
            print()
            m2m_demo_sequence()
        
        elif cmd == 'status':
            print("\n🔍 Listener Status")
            check_health()
        
        elif cmd == 'clear':
            clear_notifications()
        
        elif cmd == 'view':
            view_notifications()
        
        else:
            print("Usage:")
            print(f"  {sys.argv[0]} demo       - Run demo sequence (legacy format)")
            print(f"  {sys.argv[0]} m2m-demo   - Run M2M demo sequence")
            print(f"  {sys.argv[0]} status     - Check listener status")
            print(f"  {sys.argv[0]} view       - View notifications")
            print(f"  {sys.argv[0]} clear      - Clear notifications")
            print(f"  {sys.argv[0]}            - Interactive mode")
    
    else:
        # Interactive mode
        interactive_mode()


if __name__ == '__main__':
    main()
