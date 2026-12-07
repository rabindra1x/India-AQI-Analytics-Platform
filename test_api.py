"""Quick manual connectivity probe for the data.gov.in API.

Reads the API key from the environment (or .env) instead of hard-coding it.
Usage:  python test_api.py
"""

import os
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("DATA_GOV_IN_API_KEY")
if not api_key:
    print("[FATAL] DATA_GOV_IN_API_KEY is not set. Add it to .env first.")
    sys.exit(1)

url = (
    "https://api.data.gov.in/resource/"
    "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
    f"?api-key={api_key}&format=json&offset=0&limit=5"
)

for attempt in range(3):
    try:
        print("Attempt", attempt + 1, "- connecting...")
        r = requests.get(url, timeout=60)
        print("STATUS:", r.status_code)
        print(r.text[:3000])
        break
    except Exception as exc:  # noqa: BLE001 - probe script
        print("ERROR attempt", attempt + 1, ":", repr(exc))
        time.sleep(3)
