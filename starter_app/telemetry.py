"""Allowlisted request metadata shared by the local and staging launchers."""
import json
from time import monotonic
from uuid import uuid4


def write_event(event):
    print(json.dumps(event, separators=(",", ":")), flush=True)


class RequestLog:
    def __init__(self):
        self.id = uuid4().hex
        self.started = monotonic()
        self.mode = "none"

    def finish(self, status, error=None, report=None, emit=write_event):
        report = report or {}
        emit({"request_id": self.id, "mode": self.mode, "status": status,
              "elapsed_ms": round((monotonic() - self.started) * 1000),
              "provider": report.get("status", "disabled" if status == 403 else "unused"),
              "calls": report.get("request_count", 0), "cache_hit": report.get("cache") == "hit",
              "error": error})
