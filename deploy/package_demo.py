"""Produce a deterministic, allowlisted Docker build context on stdout."""
import hashlib
import io
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
APP = HERE.parent / "starter_app"
FILES = [
    "staging.py", "telemetry.py",
    "travel/__init__.py", "travel/engine.py", "travel/combinations.py",
    "travel/loyalty.py", "travel/airline_points.py", "travel/hotel_points.py", "travel/rates.py",
    "data/sample_offers.json", "data/airline_points.json", "data/hotel_points.json",
    "web/index.html", "web/app.js", "web/styles.css", "web/planner.js", "web/alerts.js",
]


def build():
    files = {name: HERE / name for name in ("Dockerfile", "requirements.lock")}
    files.update({"runtime/" + name: APP / name for name in FILES})
    target = io.BytesIO()
    with tarfile.open(fileobj=target, mode="w") as archive:
        for name, path in sorted(files.items()):
            data = path.read_bytes().replace(b"\r\n", b"\n")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return target.getvalue()


if __name__ == "__main__":
    bundle = build()
    print("Demo context SHA256", hashlib.sha256(bundle).hexdigest(), file=sys.stderr)
    sys.stdout.buffer.write(bundle)
