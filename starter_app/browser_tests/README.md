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
