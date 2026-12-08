"""Unit tests for the pure HKO merged-warning helpers.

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

BY_KEY = {definition.key: definition for definition in const.WARNING_SENSORS}

# A representative HKO RSS title -> expected (sensor key, state).
OLD_21_TITLES = {
    "Standby Signal No. 1": ("typhoon_signal", "standby_1"),
    "Strong Wind Signal No. 3": ("typhoon_signal", "strong_wind_3"),
    "No. 8 Northeast Gale or Storm Signal": ("typhoon_signal", "no_8_ne"),
    "No. 8 Northwest Gale or Storm Signal": ("typhoon_signal", "no_8_nw"),
    "No. 8 Southeast Gale or Storm Signal": ("typhoon_signal", "no_8_se"),
    "No. 8 Southwest Gale or Storm Signal": ("typhoon_signal", "no_8_sw"),
    "Increasing Gale or Storm Signal No. 9": ("typhoon_signal", "no_9"),
    "Hurricane Signal No. 10": ("typhoon_signal", "no_10"),
    "Amber Rainstorm Warning": ("rainstorm", "amber"),
    "Red Rainstorm Warning": ("rainstorm", "red"),
    "Black Rainstorm Warning": ("rainstorm", "black"),
    "Thunderstorm Warning": ("thunderstorm", "active"),
    "Special Announcement on Flooding in the northern New Territories": (
        "flooding",
        "active",
    ),
    "Landslip Warning": ("landslip", "active"),
    "Strong Monsoon Signal": ("strong_monsoon", "active"),
    "Frost Warning": ("frost", "active"),
    "Cold Weather Warning": ("cold", "active"),
    "Very Hot Weather Warning": ("very_hot", "active"),
    "Yellow Fire Danger Warning": ("fire_danger", "yellow"),
    "Red Fire Danger Warning": ("fire_danger", "red"),
    "Tsunami Warning": ("tsunami", "active"),
}

NO_WARNING = "There is no warning in force"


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


class TestNoWarnings(unittest.TestCase):
    def test_all_sensors_none(self):
        for definition in const.WARNING_SENSORS:
            with self.subTest(sensor=definition.key):
                self.assertEqual(const.resolve_state(definition, [NO_WARNING]), "none")


class TestSingleWarning(unittest.TestCase):
    def test_old_title_samples_classify(self):
        for title, (key, expected) in OLD_21_TITLES.items():
            active = {
                definition.key: const.resolve_state(definition, [title])
                for definition in const.WARNING_SENSORS
            }
            non_none = {k: v for k, v in active.items() if v != "none"}
            with self.subTest(title=title):
                if key is None:
                    self.assertEqual(non_none, {})
                else:
                    self.assertEqual(non_none, {key: expected})


class TestPriority(unittest.TestCase):
    def test_rainstorm_priority(self):
        d = BY_KEY["rainstorm"]
        self.assertEqual(
            const.resolve_state(
                d,
                [
                    "Amber Rainstorm Warning",
                    "Red Rainstorm Warning",
                    "Black Rainstorm Warning",
                ],
            ),
            "black",
        )
        self.assertEqual(
            const.resolve_state(d, ["Amber Rainstorm Warning", "Red Rainstorm Warning"]),
            "red",
        )
        self.assertEqual(
            const.resolve_state(d, ["Amber Rainstorm Warning"]), "amber"
        )

    def test_typhoon_priority(self):
        d = BY_KEY["typhoon_signal"]
        self.assertEqual(
            const.resolve_state(
                d,
                [
                    "Standby Signal No. 1",
                    "Strong Wind Signal No. 3",
                    "No. 8 Southeast Gale or Storm Signal",
                    "Increasing Gale or Storm Signal No. 9",
                    "Hurricane Signal No. 10",
                ],
            ),
            "no_10",
        )
        self.assertEqual(
            const.resolve_state(
                d,
                [
                    "Standby Signal No. 1",
                    "Strong Wind Signal No. 3",
                    "No. 8 Southeast Gale or Storm Signal",
                    "Increasing Gale or Storm Signal No. 9",
                ],
            ),
            "no_9",
        )
        state = const.resolve_state(
            d,
            [
                "Strong Wind Signal No. 3",
                "No. 8 Northeast Gale or Storm Signal",
            ],
        )
        self.assertTrue(state.startswith("no_8_"))
        self.assertEqual(
            const.resolve_state(d, ["Standby Signal No. 1", "Strong Wind Signal No. 3"]),
            "strong_wind_3",
        )

    def test_fire_priority(self):
        d = BY_KEY["fire_danger"]
        self.assertEqual(
            const.resolve_state(
                d, ["Yellow Fire Danger Warning", "Red Fire Danger Warning"]
            ),
            "red",
        )
        self.assertEqual(
            const.resolve_state(d, ["Yellow Fire Danger Warning"]), "yellow"
        )


class TestFlooding(unittest.TestCase):
    FLOODING_TITLE = (
        "Special Announcement on Flooding in the northern New Territories"
    )

    def test_flooding_active_alone(self):
        definition = BY_KEY["flooding"]
        self.assertEqual(
            const.resolve_state(definition, [self.FLOODING_TITLE]), "active"
        )
        # No other sensor should react to the flooding title alone.
        for other in const.WARNING_SENSORS:
            if other.key == "flooding":
                continue
            with self.subTest(sensor=other.key):
                self.assertEqual(
                    const.resolve_state(other, [self.FLOODING_TITLE]), "none"
                )

    def test_flooding_none_without_warning(self):
        self.assertEqual(
            const.resolve_state(BY_KEY["flooding"], [NO_WARNING]), "none"
        )


class TestDisplayModes(unittest.TestCase):
    def test_all_returns_eleven(self):
        sensors = const.select_sensors("all")
        self.assertEqual(len(sensors), 11)
        self.assertEqual([s.key for s in sensors], list(const.SENSOR_KEYS))

    def test_simple_returns_three(self):
        keys = [s.key for s in const.select_sensors("simple")]
        self.assertEqual(
            set(keys), {"typhoon_signal", "rainstorm", "fire_danger"}
        )
        self.assertEqual(len(keys), 3)

    def test_tiered_order(self):
        keys = [s.key for s in const.select_sensors("tiered")]
        self.assertEqual(tuple(keys), const.TIER_ORDER)

    def test_custom_filters(self):
        keys = [s.key for s in const.select_sensors("custom", ["tsunami", "rainstorm"])]
        self.assertEqual(keys, ["rainstorm", "tsunami"])

    def test_unknown_mode_returns_all(self):
        self.assertEqual(len(const.select_sensors("bogus")), 11)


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


class TestDefinitions(unittest.TestCase):
    def test_eleven_unique_sensors(self):
        keys = [d.key for d in const.WARNING_SENSORS]
        self.assertEqual(len(keys), 11)
        self.assertEqual(len(set(keys)), 11)

    def test_states_include_none_and_priority_subset(self):
        for definition in const.WARNING_SENSORS:
            with self.subTest(sensor=definition.key):
                self.assertEqual(definition.states[0], "none")
                for state in definition.priority:
                    self.assertIn(state, definition.states)
                for rule in definition.rules:
                    self.assertIn(rule.state, definition.states)


if __name__ == "__main__":
    unittest.main()
