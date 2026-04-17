import requests
import time

# Test the new intelligent automation system
base_url = "http://127.0.0.1:8000"

def test_endpoints():
    print("🧪 Testing Intelligent Automation System...")

    # Test automation status
    try:
        response = requests.get(f"{base_url}/automation-status")
        print(f"✅ Automation Status: {response.json()}")
    except Exception as e:
        print(f"❌ Automation Status Error: {e}")

    # Test single intelligent cycle
    try:
        response = requests.post(f"{base_url}/run-automatic-cycle")
        result = response.json()
        print(f"✅ Intelligent Cycle: {result.get('message', 'Success')}")
        if 'ai_decision_summary' in result:
            print(f"🤖 AI Summary: {result['ai_decision_summary'].strip()}")
    except Exception as e:
        print(f"❌ Intelligent Cycle Error: {e}")

    # Test starting automation
    try:
        response = requests.post(f"{base_url}/start-automatic-management", json={
            "cycles": 3,
            "interval_seconds": 10,
            "adaptive_mode": True
        })
        result = response.json()
        print(f"✅ Start Automation: {result.get('message', 'Started')}")
        print(f"🎯 Features: {', '.join(result.get('features', []))}")
    except Exception as e:
        print(f"❌ Start Automation Error: {e}")

    # Wait a bit then check status
    time.sleep(5)
    try:
        response = requests.get(f"{base_url}/automation-status")
        status = response.json()
        if status.get('status') == 'running':
            print(f"📊 Automation Running: Cycle {status.get('current_cycle', 0)}/{status.get('total_cycles', 0)}")
        else:
            print("🔄 Automation not running")
    except Exception as e:
        print(f"❌ Status Check Error: {e}")

if __name__ == "__main__":
    test_endpoints()