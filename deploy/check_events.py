"""Verify the rehearsal's stdout metadata without printing request data."""
import json
import sys

fields = set("request_id mode status elapsed_ms provider calls cache_hit error".split())
expected = {(503, "demo_unavailable"), (503, "unavailable")} if "--outage" in sys.argv else {
    (403, "live_disabled"), (200, None)}
seen = set()
for line in sys.stdin:
    event = json.loads(line)
    if set(event) != fields or event["calls"] != 0 or event["request_id"] in seen:
        raise SystemExit("Unexpected demo request metadata")
    seen.add(event["request_id"])
    expected.discard((event["status"], event["error"]))
if expected:
    raise SystemExit("Missing rehearsal events")
print("PASS request IDs, event fields and zero provider calls")
