"""Offline integrity checks for the source bundle, including exported copies."""
from datetime import date
import json
import math
import os
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

from travel.engine import demo_offers, validate

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "starter_app" / "data"


def sources(suffix):
    for directory, subdirs, files in os.walk(ROOT):
        subdirs[:] = [d for d in subdirs if d not in {".git", ".venv", "venv", "node_modules", "__pycache__"}]
        for name in sorted(files):
            if name.endswith(suffix):
                yield Path(directory) / name


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def reject_constant(_):
    raise ValueError("non-finite JSON number")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys,
                      parse_constant=reject_constant)


def relative_links(markdown):
    """Inline destinations and reference definitions outside fenced code."""
    fence = None
    for line_no, line in enumerate(markdown.splitlines(), 1):
        marker = line.lstrip()[:3]
        if marker in ("```", "~~~") and fence in (None, marker):
            fence = None if fence else marker
            continue
        if fence:
            continue
        for match in re.finditer(r'(?:\]\(\s*|^\s*\[[^\]]+\]:\s*)(?:<([^>]+)>|([^\s)]+))', line):
            target = urlsplit(match[1] or match[2])
            if not target.scheme and not target.netloc:
                yield line_no, unquote(target.path), unquote(target.fragment)


class RepositoryTests(unittest.TestCase):
    def test_traveler_entry_points(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        page = (ROOT / "starter_app/web/index.html").read_text(encoding="utf-8")
        self.assertNotRegex(page.lower(), r"student|hackathon|judge points")
        self.assertIn("docs/PROJECT_HISTORY.md", readme)
        for trip in ("New York", "Tokyo", "Las Vegas"):
            self.assertIn(trip, readme)
            self.assertIn(trip, page)


    def test_json_sources(self):
        for path in sources(".json"):
            with self.subTest(path=path.relative_to(ROOT)):
                read_json(path)

    def test_local_documentation_links(self):
        for path in sources(".md"):
            for line, dest, fragment in relative_links(path.read_text(encoding="utf-8")):
                with self.subTest(file=path.relative_to(ROOT), line=line):
                    target = (path.parent / dest).resolve() if dest else path
                    self.assertTrue(target.is_relative_to(ROOT) and target.exists(), "Missing local target")
                    if fragment and target.suffix == ".md":
                        headings = re.findall(r"^#{1,6} +(.+)$", target.read_text(encoding="utf-8"), re.M)
                        anchors = {re.sub(r"[^\w -]", "", h.lower()).strip().replace(" ", "-") for h in headings}
                        self.assertTrue(fragment in anchors, "Missing Markdown heading")

    def test_unique_fixture_ids_and_matching_inventory(self):
        offers = read_json(DATA / "sample_offers.json")
        cases = read_json(ROOT / "evaluation/test_scenarios.json")["cases"]
        for records in (cases, offers["flights"] + offers["hotels"]):
            ids = [row["id"] for row in records]
            self.assertTrue(all(isinstance(key, str) and key.strip() for key in ids))
            self.assertEqual(len(ids), len(set(ids)), "Duplicate fixture ID")
        matched = set()
        for case in cases:
            if case["id"] == "JUDGE_SURPRISE":
                continue
            with self.subTest(scenario=case["id"]):
                flights, hotels = demo_offers(validate(case))
                self.assertTrue(flights, "No matching flights")
                self.assertTrue(hotels, "No matching hotel with sufficient occupancy")
                matched.update(item["id"] for item in flights + hotels)
        all_offers = {item["id"] for item in offers["flights"] + offers["hotels"]}
        self.assertEqual(matched, all_offers, "Unreachable demo offers")

    def test_browser_lock_matches_local_playwright_version(self):
        folder = ROOT / "starter_app" / "browser_tests"
        pin = (folder / "requirements.txt").read_text(encoding="utf-8").strip()
        lock = (folder / "requirements-ci.lock").read_text(encoding="utf-8").splitlines()
        self.assertTrue(any(line.startswith(pin + " --hash=sha256:") for line in lock))

    def test_catalog_sources_are_dated_and_traceable(self):
        for name in ("airline", "hotel"):
            catalog = read_json(DATA / f"{name}_points.json")
            checked = date.fromisoformat(catalog["checked_on"])
            valuation = catalog["valuation_source"]
            sources = [(valuation["url"], valuation["published"])]
            sources.extend((card["source_url"], card["source_updated"])
                           for card in catalog["cards"].values())
            for index, (url, updated) in enumerate(sources):
                with self.subTest(catalog=name, source=index):
                    parsed = urlsplit(url)
                    self.assertTrue(parsed.scheme == "https" and parsed.hostname)
                    self.assertLessEqual(date.fromisoformat(updated), checked)

    def test_transfer_references_and_rates(self):
        for name in ("airline", "hotel"):
            catalog = read_json(DATA / f"{name}_points.json")
            programs = catalog["programs"]
            for program, entry in programs.items():
                with self.subTest(catalog=name, program=program):
                    value = entry["cents_per_point"]
                    self.assertIn(type(value), (int, float))
                    self.assertTrue(math.isfinite(value) and value > 0)
            for card, entry in catalog["cards"].items():
                with self.subTest(catalog=name, card=card):
                    partners = entry["partners"]
                    ids = [p["program"] for p in partners]
                    self.assertEqual(len(ids), len(set(ids)), "Duplicate card partner")
                    self.assertFalse(set(ids) - programs.keys(), "Unknown transfer partner")
                    self.assertIs(type(entry["increment"]), int)
                    self.assertGreater(entry["increment"], 0)
                    for partner in partners:
                        for value in (partner["points"], partner["program_points"],
                                      partner.get("increment", entry["increment"]), partner.get("minimum", 1)):
                            self.assertIs(type(value), int)
                            self.assertGreater(value, 0)
            for airline in catalog.get("airlines", []):
                ids = set(airline["partner_programs"])
                if airline["own_program"] is not None:
                    ids.add(airline["own_program"])
                self.assertFalse(ids - programs.keys(), "Unknown airline program")
