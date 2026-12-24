"""Run with: python server.py. No third-party Python packages required."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from urllib.parse import unquote, urlsplit

from travel.engine import compare, demo_offers, validate
from travel.providers import ProviderError, SearchBudget, live_offers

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
        if key in {"SERPAPI_KEY", "PORT"} and key not in os.environ:
            os.environ[key] = value.strip().strip("\"'")


class Handler(BaseHTTPRequestHandler):
    def _json(self, status: int, payload: dict) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        path = unquote(urlsplit(self.path).path)
        if path == "/api/health":
            return self._json(200, {"ok": True, "app": "FareForge AI", "live_configured": bool(os.environ.get("SERPAPI_KEY"))})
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
        if self.path != "/api/search":
            return self._json(404, {"error": "Not found"})
        details = []
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 20000:
                raise ValueError("Invalid request size")
            supplied = json.loads(self.rfile.read(length).decode("utf-8"))
            query = validate(supplied)
            if query["mode"] == "demo":
                flights, hotels = demo_offers(query)
                warnings = []
            else:
                budget = SearchBudget()
                start = monotonic()
                try:
                    flights, hotels, warnings = live_offers(query, warning_details=details, budget=budget)
                except ProviderError as exc:
                    return self._json(502, {
                        "error": str(exc), "code": exc.code, "warning_details": details,
                        "provider_search": budget.report("failed", monotonic() - start),
                    })
                elapsed = monotonic() - start
            result = compare(query, flights, hotels, warnings)
            result["warning_details"] = details
            result["partial_results"] = any(
                d["code"] not in {"empty_results", "missing_leg", "unpriced_listing"} for d in details
            )
            if query["mode"] == "live":
                status = "complete" if flights or hotels else "empty"
                if result["partial_results"]:
                    status = "partial"
                result["provider_search"] = budget.report(status, elapsed)
            return self._json(200, result)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self._json(400, {"error": str(exc)[:400]})
        except Exception as exc:
            self.log_error("Request failed: %s", type(exc).__name__)
            return self._json(502, {"error": "Provider or server error. See terminal log and try again."})


def main() -> None:
    load_local_env()
    port = int(os.environ.get("PORT", "8000"))
    print(f"FareForge AI: http://127.0.0.1:{port}")
    print("Fictional demo available offline. Live listings require an authorized SerpApi key.")
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
