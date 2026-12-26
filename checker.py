"""
Santa Marina availability checker.
No endpoint is configured until the campsite/provider supplies an authorized API.
Do not scrape login-protected pages or bypass anti-bot controls.
"""
import os
import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen

PROFILE = {
    "property": "Santa Marina Boutique Camping",
    "accommodation": "Premium Family",
    "arrival": "2027-08-09",
    "departure": "2027-08-26",
    "adults": 2,
    "children": [{"age": 6}, {"age": 10}],
    "private_pool_required": False
}

def main():
    endpoint = os.getenv("SANTA_MARINA_API_URL", "").strip()
    if not endpoint:
        print(json.dumps({
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "status": "NOT_CONNECTED",
            "message": "No authorized availability API/feed configured.",
            "search": PROFILE
        }, indent=2))
        return

    # Expected endpoint contract must be confirmed with Santa Marina/provider.
    # Do not assume query parameters or response fields before receiving their docs.
    req = Request(endpoint, headers={"Accept": "application/json"})
    token = os.getenv("SANTA_MARINA_API_TOKEN", "").strip()
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urlopen(req, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    print(json.dumps({
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "RESPONSE_RECEIVED",
        "note": "Map provider response fields only after API documentation is confirmed.",
        "search": PROFILE,
        "provider_response": payload
    }, indent=2))

if __name__ == "__main__":
    main()
