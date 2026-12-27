"""Demo-only WSGI entry point. The staging image omits the live adapters."""
import json
import os
import signal
from http import HTTPStatus
from pathlib import Path
from threading import Lock, Timer
from time import monotonic

from telemetry import RequestLog, write_event
from travel.engine import compare, demo_offers, validate

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {"index.html": "text/html", "app.js": "text/javascript",
          "alerts.js": "text/javascript", "planner.js": "text/javascript", "styles.css": "text/css"}
PROBE = dict(origin="DALLAS", destination="NYC", depart_date="2027-03-11",
             return_date="2027-03-15", mode="demo", travelers=1)


class Window:
    """Global search quota for a single staging process."""
    def __init__(self, limit, clock=monotonic):
        if not 1 <= limit <= 600:
            raise ValueError("Search limit must be 1–600 per minute.")
        self.limit, self.clock = limit, clock
        self.start, self.used = clock(), 0
        self.lock = Lock()

    def admit(self):
        with self.lock:
            now = self.clock()
            if now - self.start >= 60:
                self.start, self.used = now, 0
            if self.used >= self.limit:
                return False
            self.used += 1
            return True


class Application:
    def __init__(self, limit=60, emit=write_event):
        self.window = Window(limit)
        self.emit = emit
        self.draining = False
        self.assets = {name: (WEB / name).read_bytes() for name in ASSETS}
        self.assets["index.html"] = self.assets["index.html"].replace(
            b'<option value="live">Live listing \xe2\x80\xa2 API key required</option>',
            b'<option disabled>Demo staging only</option>')
        if b'value="live"' in self.assets["index.html"]:
            raise RuntimeError("Unexpected live selector in demo build")

    def __call__(self, env, start_response):
        log = RequestLog()

        def reply(status, payload, error=None, mime="application/json"):
            body = payload if isinstance(payload, bytes) else json.dumps(payload, allow_nan=False).encode()
            start_response(f"{status} {HTTPStatus(status).phrase}", [
                ("Content-Type", mime + "; charset=utf-8"), ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                ("X-Request-ID", log.id)])
            log.finish(status, error, emit=self.emit)
            return [body]

        path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
        try:
            if method == "GET" and path == "/api/health":
                return reply(200, {"ok": True, "live_configured": False})
            if self.draining:
                return reply(503, {"error": "Draining"}, "draining")
            if method == "GET":
                if path == "/api/ready":
                    try:
                        query = validate(PROBE)
                        result = compare(query, *demo_offers(query))
                        ready = result["summary"]["modeled_trip_cash_usd"] == 1003
                    except Exception:
                        ready = False
                    if not ready:
                        return reply(503, {"ok": False}, "demo_unavailable")
                    return reply(200, {"ok": True, "mode": "demo"})
                name = "index.html" if path == "/" else path[1:]
                if name in ASSETS:
                    return reply(200, self.assets[name], mime=ASSETS[name])
            if path in ("/api/plan", "/api/transfers"):
                return reply(403, {"error": "Demo only"}, "live_disabled")
            if method != "POST" or path != "/api/search":
                return reply(404, {"error": "Not found"}, "not_found")
            if not self.window.admit():
                return reply(429, {"error": "Try again in a minute."}, "limit")
            length = int(env.get("CONTENT_LENGTH") or 0)
            if not 0 < length <= 20000:
                return reply(413, {"error": "Invalid size"}, "size")
            data = json.loads(env["wsgi.input"].read(length))
            if not isinstance(data, dict):
                return reply(400, {"error": "Expected search fields"}, "invalid")
            if data.get("mode", "demo") != "demo":
                log.mode = "live" if data.get("mode") == "live" else "invalid"
                return reply(403, {"error": "Demo only"}, "live_disabled")
            log.mode = "demo"
            if any(data.get(k) for k in ("refresh", "flex_days", "origin_metro", "destination_metro")):
                return reply(400, {"error": "Unsupported demo options"}, "invalid")
            query = validate(data)
        except (ValueError, TypeError, OverflowError, RecursionError):
            return reply(400, {"error": "Check your search fields."}, "invalid")
        except Exception:
            return reply(503, {"error": "Demo unavailable"}, "unavailable")
        try:
            result = compare(query, *demo_offers(query))
            return reply(200, dict(result, warning_details=[], partial_results=False))
        except Exception:
            return reply(503, {"error": "Demo unavailable"}, "unavailable")


def main():
    from waitress import create_server

    os.environ.pop("FAREFORGE_RATE_FILE", None)
    app = Application(int(os.getenv("DEMO_SEARCHES_PER_MINUTE", "60")))
    server = create_server(app, host=os.getenv("DEMO_HOST", "127.0.0.1"),
                           port=int(os.getenv("PORT", "8080")), threads=4,
                           connection_limit=32, channel_timeout=10, cleanup_interval=2,
                           max_request_body_size=20001, max_request_header_size=8192)

    def drain(*_):
        if not app.draining:
            app.draining = True
            # Fail readiness while current responses finish, then stop Waitress.
            Timer(2, lambda: os.kill(os.getpid(), signal.SIGINT)).start()

    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, drain)
    try:
        server.run()
    finally:
        server.close()


if __name__ == "__main__":
    main()
