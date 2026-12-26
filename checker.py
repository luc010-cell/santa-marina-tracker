"""Santa Marina Premium Family tracker.
Arrival window 9-12 Aug 2027, fixed departure 26 Aug 2027,
minimum 14 nights, 2 adults and children aged 6 and 10.

No live availability or prices are claimed until an authorized
Santa Marina/PHOBS API or feed and its response schema are supplied.
"""
import json
from datetime import date, datetime, timezone

PROFILE = {
    "property": "Santa Marina Boutique Camping",
    "accommodation": "Premium Family (4+1)",
    "arrival_from": "2027-08-09",
    "arrival_to": "2027-08-12",
    "fixed_departure": "2027-08-26",
    "minimum_nights": 14,
    "adults": 2,
    "children_ages": [6, 10],
    "market_comparison": "European markets, only where supported by the authorized provider"
}

def candidate_stays():
    start = date.fromisoformat(PROFILE["arrival_from"])
    end = date.fromisoformat(PROFILE["arrival_to"])
    departure = date.fromisoformat(PROFILE["fixed_departure"])
    stays = []
    current = start
    while current <= end:
        nights = (departure - current).days
        if nights >= PROFILE["minimum_nights"]:
            stays.append({
                "arrival": current.isoformat(),
                "departure": departure.isoformat(),
                "nights": nights
            })
        current = date.fromordinal(current.toordinal() + 1)
    return stays

def main():
    result = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "NOT_CONNECTED",
        "message": "No authorized PHOBS/Santa Marina API or feed is configured. No live availability or prices were checked.",
        "search": PROFILE,
        "candidate_stays": candidate_stays(),
        "european_market_comparison": "PENDING_PROVIDER_API_AND_SUPPORTED_MARKET_PARAMETERS",
        "alerts": "NOT_CONFIGURED"
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
