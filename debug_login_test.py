import json
import urllib.request
import urllib.error

url = "http://127.0.0.1:8000/api/v1/auth/login"
data = json.dumps({"email": "dilipkumar01837@gmail.com", "password": "Password123!"}).encode("utf-8")
req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
try:
    resp = urllib.request.urlopen(req)
    print("SUCCESS", resp.status)
    print(resp.read().decode())
except urllib.error.HTTPError as e:
    print("ERROR", e.code)
    print(e.read().decode())
except Exception as exc:
    print("EXC", exc)
