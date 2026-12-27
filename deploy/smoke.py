"""Run inside the network-isolated container or against a loopback rehearsal."""
import json
import os
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

base = "http://127.0.0.1:" + os.getenv("PORT", "8080")
trip = dict(origin="DALLAS", destination="NYC", travelers=1, depart_date="2027-03-11",
            return_date="2027-03-15", mode="demo")


def request(path, body=None, status=200):
    data = json.dumps(body).encode() if body else None
    try:
        response = urlopen(Request(base + path, data=data), timeout=2)
    except HTTPError as exc:
        response = exc
    with response:
        if response.status != status or not response.headers.get("X-Request-ID"):
            raise RuntimeError(f"{path} returned {response.status} or missing request ID")
        return response.read()


outage = "--outage" in sys.argv
deadline = monotonic() + 15
while True:
    try:
        if json.loads(request("/api/health"))["ok"]:
            break
    except (URLError, RuntimeError):
        pass
    if monotonic() > deadline:
        raise RuntimeError("Startup timeout")
    sleep(0.2)

if outage:
    request("/api/ready", status=503)
    request("/api/search", trip, status=503)
    print("PASS missing inventory fails readiness and search while health stays available")
    sys.exit(0)

if not json.loads(request("/api/ready"))["ok"]:
    raise RuntimeError("Demo unavailable")
if json.loads(request("/api/health"))["live_configured"] or b'value="live"' in request("/"):
    raise RuntimeError("Expected a demo-only deployment")
for asset in ("/alerts.js", "/planner.js", "/app.js", "/styles.css"):
    request(asset)
for path in ("/api/search", "/api/plan", "/api/transfers"):
    request(path, dict(trip, mode="live"), 403)
result = json.loads(request("/api/search", trip))
if result["summary"]["modeled_trip_cash_usd"] != 1003 or result["query"]["mode"] != "demo":
    raise RuntimeError("Unexpected demo total")
print("PASS readiness, assets, live disabled, NYC demo $1003")
