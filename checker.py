"""Multi-source public-listing monitor for Santa Marina Premium Family.
This first phase verifies that the exact accommodation is listed by public
provider pages. It deliberately does NOT infer date-specific availability
or prices from a listing page.
"""
import json
import re
import urllib.request
from datetime import date, datetime, timezone
from html import unescape

PROFILE = {
    "property": "Santa Marina Boutique Camping",
    "accommodation": "Premium Family (4+1)",
    "arrival_from": "2027-08-09",
    "arrival_to": "2027-08-12",
    "fixed_departure": "2027-08-26",
    "minimum_nights": 14,
    "adults": 2,
    "children_ages": [6, 10],
}
SOURCES = [
    {
        "name": "PiNCAMP / ADAC",
        "url": "https://www.pincamp.com/campings/santa-marina-boutique-camping",
        "terms": ["Premium Family (4+1)"],
    },
    {
        "name": "ANWB Camping",
        "url": "https://www.anwbcamping.nl/campings/santa-marina-boutique-camping",
        "terms": ["Premium Familie (4+1)", "Premium Family (4+1)"],
    },
    {
        "name": "Campsited",
        "url": "https://www.campsited.com/en/campsites-croatia/istria/santa-marina-boutique-camping",
        "terms": ["Mobil home Premium Family", "Premium Family"],
    },
]

def candidate_stays():
    start = date.fromisoformat(PROFILE["arrival_from"])
    end = date.fromisoformat(PROFILE["arrival_to"])
    departure = date.fromisoformat(PROFILE["fixed_departure"])
    result = []
    for offset in range((end - start).days + 1):
        arrival = date.fromordinal(start.toordinal() + offset)
        nights = (departure - arrival).days
        if nights >= PROFILE["minimum_nights"]:
            result.append({"arrival": arrival.isoformat(), "departure": departure.isoformat(), "nights": nights})
    return result

def fetch_source(source):
    request = urllib.request.Request(
        source["url"],
        headers={"User-Agent": "Mozilla/5.0 (compatible; SantaMarinaTracker/1.0; public-page-check)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            raw = response.read(3_000_000).decode("utf-8", errors="replace")
            page_text = unescape(re.sub(r"<[^>]+>", " ", raw))
            page_text = re.sub(r"\\s+", " ", page_text).casefold()
            matched = [term for term in source["terms"] if term.casefold() in page_text]
            return {
                "source": source["name"], "url": source["url"],
                "http_status": response.status,
                "premium_family_listed": bool(matched),
                "matched_label": matched[0] if matched else None,
                "observation": "LISTED_NOT_AVAILABILITY" if matched else "NOT_FOUND_OR_PAGE_CHANGED",
                "checked_at": datetime.now(timezone.utc).isoformat(),
            }
    except Exception as exc:
        return {
            "source": source["name"], "url": source["url"],
            "premium_family_listed": None, "observation": "SOURCE_ERROR",
            "error": str(exc)[:240],
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

def main():
    observations = [fetch_source(source) for source in SOURCES]
    result = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "SOURCE_MONITORING_ONLY",
        "message": "Public listing pages checked. A listing is not proof of date-specific availability or a live price.",
        "search": PROFILE,
        "candidate_stays": candidate_stays(),
        "observations": observations,
        "availability": "NOT_CHECKED",
        "prices": "NOT_CHECKED",
        "european_market_comparison": "NOT_CHECKED",
        "alerts": "NOT_CONFIGURED",
    }
    with open("state.json", "w", encoding="utf-8") as output:
        json.dump(result, output, indent=2, ensure_ascii=False)
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
