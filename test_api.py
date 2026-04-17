import requests

try:
    response = requests.get('http://127.0.0.1:8000/system-status', timeout=5)
    if response.status_code == 200:
        data = response.json()
        print("API Response successful!")
        print("Prediction Agent:", data.get('prediction_agent', {}))
        print("Production Planning:", data.get('coordinator_agent', {}).get('production_planning', {}))
    else:
        print(f"API Error: {response.status_code}")
except Exception as e:
    print(f"Error: {e}")