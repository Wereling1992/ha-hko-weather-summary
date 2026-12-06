"""Unit tests for the pure HKO warning helpers.

Run with: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONST_PATH = ROOT / "custom_components" / "hko_weather" / "const.py"

spec = importlib.util.spec_from_file_location("hko_const", CONST_PATH)
const = importlib.util.module_from_spec(spec)
sys.modules["hko_const"] = const
spec.loader.exec_module(const)


# A representative HKO RSS title per warning type.
REAL_TITLES = {
    "Standby #1": "Standby Signal No. 1",
    "Strong Wind #3": "Strong Wind Signal No. 3",
    "No.8 NE": "No. 8 Northeast Gale or Storm Signal",
    "No.8 NW": "No. 8 Northwest Gale or Storm Signal",
    "No.8 SE": "No. 8 Southeast Gale or Storm Signal",
    "No.8 SW": "No. 8 Southwest Gale or Storm Signal",
    "No.9": "Increasing Gale or Storm Signal No. 9",
    "No.10": "Hurricane Signal No. 10",
    "Amber Rainstorm": "Amber Rainstorm Warning",
    "Red Rainstorm": "Red Rainstorm Warning",
    "Black Rainstorm": "Black Rainstorm Warning",
    "Thunderstorm": "Thunderstorm Warning",
    "Special Announcement on Flooding in Northern New Territories": (
        "Special Announcement on Flooding in the northern New Territories"
    ),
    "Landslip Warning": "Landslip Warning",
    "Strong Monsoon": "Strong Monsoon Signal",
    "Frost": "Frost Warning",
    "Cold": "Cold Weather Warning",
    "Very Hot": "Very Hot Weather Warning",
    "Yellow Fire Danger": "Yellow Fire Danger Warning",
    "Red Fire Danger": "Red Fire Danger Warning",
    "Tsunami": "Tsunami Warning",
}


class TestParseTitles(unittest.TestCase):
    def test_parses_item_titles(self):
        xml = (
            "<rss><channel><item><title>Amber Rainstorm Warning</title></item>"
            "<item><title>  Tsunami Warning  </title></item></channel></rss>"
        )
        self.assertEqual(
            const.parse_titles(xml), ["Amber Rainstorm Warning", "Tsunami Warning"]
        )

    def test_invalid_xml_returns_empty(self):
        self.assertEqual(const.parse_titles("<not-xml"), [])


class TestWarningMatching(unittest.TestCase):
    def test_each_definition_matches_its_real_title(self):
        definitions = dict(const.WARNING_DEFINITIONS)
        self.assertEqual(set(definitions), set(REAL_TITLES))
        for name, title in REAL_TITLES.items():
            with self.subTest(warning=name):
                self.assertTrue(const.is_warning_active(definitions[name], [title]))

    def test_no_cross_matching(self):
        # Each real title should trigger exactly one warning definition.
        for name, title in REAL_TITLES.items():
            active = [
                other
                for other, keywords in const.WARNING_DEFINITIONS
                if const.is_warning_active(keywords, [title])
            ]
            with self.subTest(title=title):
                self.assertEqual(active, [name])

    def test_inactive_when_no_warning(self):
        self.assertFalse(
            const.is_warning_active(("tsunami",), ["There is no warning in force"])
        )


class TestSelectDefinitions(unittest.TestCase):
    def test_all_returns_21_unique(self):
        names = [n for n, _ in const.select_definitions("all", None)]
        self.assertEqual(len(names), 21)
        self.assertEqual(len(set(names)), 21)

    def test_simple_returns_five(self):
        names = [n for n, _ in const.select_definitions("simple", None)]
        self.assertEqual(len(names), 5)
        self.assertEqual(set(names), set(const.SIMPLE_KEYS))

    def test_custom_filters(self):
        names = [
            n for n, _ in const.select_definitions("custom", ["Tsunami", "No.10"])
        ]
        self.assertEqual(names, ["No.10", "Tsunami"])

    def test_tiered_order(self):
        names = [n for n, _ in const.select_definitions("tiered", None)]
        self.assertEqual(tuple(names[: len(const.TIER_ORDER)]), const.TIER_ORDER)
        self.assertEqual(len(names), 21)


class TestSlugify(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(const.slugify("Standby #1"), "standby_1")
        self.assertEqual(const.slugify("No.8 NE"), "no_8_ne")
        self.assertEqual(const.slugify("Very Hot"), "very_hot")


class TestScanInterval(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(const.parse_scan_interval("hourly").total_seconds(), 3600)
        self.assertEqual(const.parse_scan_interval("daily").total_seconds(), 86400)
        self.assertIsNone(const.parse_scan_interval("manual"))

    def test_unknown_falls_back_to_daily(self):
        self.assertEqual(
            const.parse_scan_interval("30m").total_seconds(),
            const.SCAN_INTERVAL_OPTIONS["daily"].total_seconds(),
        )


if __name__ == "__main__":
    unittest.main()
