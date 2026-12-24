# FareForge browser regression tests

Run these commands from the repository root in a Python virtual environment on Linux.

```bash
python -m pip install -r starter_app/browser_tests/requirements.txt
python -m playwright install --with-deps --only-shell chromium
cd starter_app
python -m unittest discover -s browser_tests -v
```

On macOS or Windows, omit `--with-deps`. Installing browsers requires network access. Tests run against a temporary loopback server with no live credentials. The browser suite is separate from the standard library tests.

Both desktop and mobile Chromium layouts exercise the NYC baggage toggle, points sorting, and restoration of the flight award. For the three known fee cases, the tests supply a fictional award bag charge and remove competing hotel awards. The application still handles the HTTP request, computes prices, and renders the comparison.

To reproduce a failure, read the mobile and fee values in the failing subtest. Run the same command with `-k unknown_checked_bag` or `-k known_award_bag` to isolate one test.

## Check the comparison

From `starter_app`, run `python -m unittest discover -s browser_tests -k filters -v` for the filtered comparison and evidence cases. The tests hide selected offers, restore a single list by keyboard, and check unknown fees and program information. The narrow layout uses a 320 CSS pixel viewport. A separate 200% CSS zoom case includes an unbroken carrier name and no images.

## Review the fictional demo

The layout test checks for horizontal overflow at 320, 375, 768 and 1440 CSS pixels. To save the full page and comparison panel at each width, run this from `starter_app` after installing the browser dependencies.

```bash
FAREFORGE_DEMO_SCREENSHOTS=/tmp/fareforge-demo python -m unittest discover -s browser_tests -k demo_layouts
```

Review the fictional New York totals before copying `comparison-1440.png` to `docs/new-york-demo.png`. The default run saves no screenshots.

## Continuous integration

The offline command `python scripts/portability_check.py` runs from the repository root without installing Playwright. It checks required files, JSON syntax and duplicate keys, demo inventory, conversion parameters and partner references, plus local Markdown file and heading links. It skips external URLs and fenced code. It does not verify live rates or external sites.

The separate Chromium job runs the real app on a temporary port. It covers keyboard navigation, sorting, bag charges, partial searches, recovery and preset changes. Paid calls are disabled. GitHub Actions uploads `browser-events` only on failure and retains it for three days. Each JSON line records a test name, mobile flag, event type and optional HTTP status. It excludes response bodies, URLs, screenshots and credentials. Set `FAREFORGE_TEST_TRACE` to a writable path to opt in locally.

For a randomized pairing failure, the unittest subtest records the seed and case index. From `starter_app`, rerun `python -m unittest discover -s tests -k bounded_pairing -v` with the same seed.

### Refresh the CI lock

The hashed lock targets Python 3.13 on Linux x86_64. Use the regular requirements file for other platforms. After changing the Playwright pin, run the following from this directory on the CI platform with an empty wheel directory.

```bash
wheel_dir=$(mktemp -d)
python -m pip download --only-binary=:all: -r requirements.txt -d "$wheel_dir"
python - "$wheel_dir" > requirements-ci.lock <<'PY'
import hashlib
import pathlib
import sys

print("# Python 3.13, Ubuntu x86_64. Regeneration instructions in README.md.")
for wheel in sorted(pathlib.Path(sys.argv[1]).glob("*.whl")):
    name, version = wheel.name.split("-")[:2]
    print(f"{name}=={version} --hash=sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}")
PY
python -m pip install --only-binary=:all: --require-hashes -r requirements-ci.lock
```

Review the package versions and hashes in the diff. Update the runner and lock together if the target platform changes.
