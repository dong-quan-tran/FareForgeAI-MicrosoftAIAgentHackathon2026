"""Run with: python server.py. No third-party Python packages required."""
from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from telemetry import RequestLog
from travel.engine import compare, demo_offers, validate
from travel.matrix import check_arrival, plan, search_matrix
from travel.providers import ProviderError
from travel import rates
from travel.search import LiveSearch, partial

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
MIME = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}


def load_local_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key in {"FAREFORGE_DISABLE_LIVE", "FAREFORGE_RATE_FILE", "SERPAPI_KEY", "PORT", "FAREFORGE_CACHE_SECONDS", "FAREFORGE_WORKERS", "FAREFORGE_DEADLINE"} and key not in os.environ:
            os.environ[key] = value.strip().strip("\"'")


def live_disabled():
    return os.getenv("FAREFORGE_DISABLE_LIVE", "0") != "0"


class Handler(BaseHTTPRequestHandler):
    searches = LiveSearch()

    def log_message(self, format, *args):
        # The default access log includes the request target and client address.
        pass

    def _json(self, status: int, payload: dict) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        report = payload.get("provider_search") if isinstance(payload, dict) else None
        error = payload.get("code") or HTTPStatus(status).name if status >= 400 else None
        self.event.finish(status, error, report)
        self.send_response(status)
        self.send_header("X-Request-ID", self.event.id)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        self.event = RequestLog()
        path = unquote(urlsplit(self.path).path)
        if path == "/api/health":
            return self._json(200, {"ok": True, "app": "FareForge AI", "live_configured": not live_disabled() and bool(os.environ.get("SERPAPI_KEY"))})
        if path == "/":
            path = "/index.html"
        file_path = (WEB / path.lstrip("/")).resolve()
        if not file_path.is_relative_to(WEB.resolve()) or not file_path.is_file():
            return self._json(404, {"error": "Not found"})
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(file_path.suffix, "application/octet-stream") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        self.event = RequestLog()
        if self.path not in ("/api/search", "/api/plan", "/api/transfers"):
            return self._json(404, {"error": "Not found"})
        details = []
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 20000:
                raise ValueError("Invalid request size")
            supplied = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/api/transfers":
                with rates.snapshot():
                    return self._json(200, rates.refresh(supplied))
            query = validate(supplied)
            self.event.mode = query["mode"]
            if query["mode"] == "live" and live_disabled():
                return self._json(403, {"code": "live_disabled", "error": "Live listings disabled."})
            refresh = supplied.get("refresh", False)
            if not isinstance(refresh, bool) or (refresh and query["mode"] != "live"):
                raise ValueError("Refresh requires a live search and a boolean flag.")
            if query["mode"] == "demo":
                if self.path == "/api/plan" or any(supplied.get(k) for k in
                                                   ("flex_days", "origin_metro", "destination_metro")):
                    raise ValueError("Flexible searches require live mode.")
                flights, hotels = demo_offers(query)
                warnings = []
            else:
                matrix = plan({**supplied, **query})
                if self.path == "/api/plan":
                    return self._json(200, matrix)
                if len(matrix["rows"]) > 1:
                    with rates.snapshot():
                        return self._json(200, search_matrix(self.searches, query, matrix, refresh=refresh))
                row = matrix["rows"][0]
                query.update(origin=row["origin"], destination=row["destination"])
                listings = self.searches.search(query, refresh=refresh)
                details = listings.details
                if listings.error:
                    return self._json(502, {
                        "error": listings.error, "code": "upstream_failure", "warning_details": details,
                        "provider_search": listings.report,
                    })
                flights, hotels, warnings = listings.flights, listings.hotels, listings.warnings
            with rates.snapshot():
                result = compare(query, flights, hotels, warnings)
            result["warning_details"] = details
            result["partial_results"] = partial(details)
            if query["mode"] == "live":
                result["provider_search"] = listings.report
                check_arrival(result)
            return self._json(200, result)
        except ProviderError as exc:
            return self._json(502, {"error": str(exc), "code": exc.code, "warning_details": []})
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self._json(400, {"error": str(exc)[:400]})
        except Exception:
            return self._json(502, {"error": "Provider or server error. See terminal log and try again."})


def main() -> None:
    load_local_env()
    port = int(os.environ.get("PORT", "8000"))
    Handler.searches = LiveSearch(ttl=int(os.getenv("FAREFORGE_CACHE_SECONDS", "0")),
                                  workers=int(os.getenv("FAREFORGE_WORKERS", "3")),
                                  deadline=float(os.getenv("FAREFORGE_DEADLINE", "20")))
    print(f"FareForge AI: http://127.0.0.1:{port}")
    print("Fictional demo available offline. Live listings require an authorized SerpApi key.")
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        try:
            server.serve_forever()
        finally:
            Handler.searches.close()


if __name__ == "__main__":
    main()
