import requests
import json
import os
import time

url = "http://127.0.0.1:5000/api/encrypt"
keys = []

print("Starting batch encryption test...")

for i in range(1, 7):
    resp = requests.post(url, json={"message": f"Message {i}", "master_password": "test", "ttl": 5})
    if resp.status_code == 200:
        with open("master.json", "r") as f:
            master = json.load(f)
            keys.append(master["universal_master_key"])
            print(f"Encryption {i}: Count={master['usage_count']}, Key={master['universal_master_key']}")
    else:
        print(f"Error at {i}: {resp.text}")

if len(keys) == 6:
    if keys[0] != keys[5]:
        print("\nSUCCESS: God Key rotated after 5 messages!")
    else:
        print("\nFAILURE: God Key did not rotate.")
else:
    print("\nERROR: Could not complete 6 encryptions.")
