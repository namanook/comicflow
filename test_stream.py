import requests
import sys

project_id = "6937ec856b634c0f6f4a0da6"
url = f"http://localhost:5000/api/v1/stream/script/generate/{project_id}"

print(f"Testing streaming endpoint: {url}")
print("-" * 50)

try:
    response = requests.get(url, stream=True)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        for line in response.iter_lines():
            if line:
                decoded = line.decode('utf-8')
                if decoded.startswith('data: '):
                    print(decoded[6:])  # Remove 'data: ' prefix
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Exception: {e}")
