"""Unit tests for the pure HKO merged-warning helpers.

Run with: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone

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

XML_SAMPLE = (
    "<rss><channel><item><title>Amber Rainstorm Warning</title></item>"
    "<item><title>  Tsunami Warning  </title></item></channel></rss>"
)


class TestFixedElevenSensors(unittest.TestCase):
    def test_eleven_unique_sensors_in_canonical_order(self):
        keys = [d.key for d in const.WARNING_SENSORS]
        self.assertEqual(len(keys), 11)
        self.assertEqual(len(set(keys)), 11)
        self.assertEqual(tuple(keys), const.SENSOR_KEYS)
        self.assertEqual(len(const.SENSOR_KEYS), 11)


class TestParseTitles(unittest.TestCase):
    def test_parses_item_titles(self):
        self.assertEqual(
            const.parse_titles(XML_SAMPLE), ["Amber Rainstorm Warning", "Tsunami Warning"]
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


class TestCancellationNotices(unittest.TestCase):
    COLD_CANCEL_XML = (
        "<rss><channel><pubDate>Tue, 22 Dec 2026 09:45:39 +0800</pubDate>"
        "<item><title><![CDATA[Cold Weather Warning cancelled "
        "(09:45 HKT 22/12/2026) ]]></title></item>"
        "</channel></rss>"
    )

    def _states(self, titles):
        return {
            definition.key: const.resolve_state(definition, titles)
            for definition in const.WARNING_SENSORS
        }

    def test_cancel_only_feed_leaves_all_sensors_none(self):
        titles = const.parse_titles(self.COLD_CANCEL_XML)
        self.assertEqual(
            titles, ["Cold Weather Warning cancelled (09:45 HKT 22/12/2026)"]
        )
        states = self._states(titles)
        self.assertEqual(states["cold"], "none")
        self.assertEqual({k: v for k, v in states.items() if v != "none"}, {})

    def test_in_force_title_still_activates_cold(self):
        titles = ["Cold Weather Warning is in force"]
        self.assertEqual(const.resolve_state(BY_KEY["cold"], titles), "active")

    def test_mixed_active_and_cancelled_titles_are_independent(self):
        titles = [
            "Amber Rainstorm Warning issued (10:00 HKT 22/12/2026)",
            "Cold Weather Warning cancelled (09:45 HKT 22/12/2026)",
        ]
        states = self._states(titles)
        self.assertEqual(states["rainstorm"], "amber")
        self.assertEqual(states["cold"], "none")

    def test_cancellation_wording_variants(self):
        for title in (
            "Cold Weather Warning cancelled (09:45 HKT 22/12/2026)",
            "Cold Weather Warning canceled (09:45 HKT 22/12/2026)",
            "Cold Weather Warning no longer in force",
        ):
            with self.subTest(title=title):
                self.assertEqual(
                    const.resolve_state(BY_KEY["cold"], [title]), "none"
                )


class TestConditionalGet(unittest.TestCase):
    def test_initial_cache_sends_no_conditional_headers(self):
        cache = const.ConditionalFeedCache()
        self.assertEqual(cache.request_headers(), {})

    def test_200_stores_validators_and_headers(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(
            200,
            {"ETag": '"abc"', "Last-Modified": "Wed, 09 Dec 2026 00:00:00 GMT"},
            XML_SAMPLE,
            "2026-12-09T08:00:00+08:00",
        )
        self.assertEqual(
            cache.titles, ["Amber Rainstorm Warning", "Tsunami Warning"]
        )
        self.assertEqual(cache.last_fetch_local, "2026-12-09T08:00:00+08:00")
        self.assertTrue(cache.has_data)
        self.assertEqual(
            cache.request_headers(),
            {
                "If-None-Match": '"abc"',
                "If-Modified-Since": "Wed, 09 Dec 2026 00:00:00 GMT",
            },
        )

    def test_304_reuses_titles_and_last_fetch_local(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(
            200,
            {"ETag": '"abc"'},
            XML_SAMPLE,
            "2026-12-09T08:00:00+08:00",
        )
        cache.handle_response(
            304, {}, "<rss><channel><item><title>Bogus</title></item></channel></rss>",
            "2026-12-09T09:00:00+08:00",
        )
        self.assertEqual(
            cache.titles, ["Amber Rainstorm Warning", "Tsunami Warning"]
        )
        self.assertEqual(cache.last_fetch_local, "2026-12-09T08:00:00+08:00")

    def test_304_refreshes_validators_when_present(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(200, {"ETag": '"old"'}, XML_SAMPLE, "t1")
        cache.handle_response(
            304, {"etag": '"new"', "last-modified": "Wed, 09 Dec 2026 01:00:00 GMT"},
            None,
            "t2",
        )
        self.assertEqual(cache.etag, '"new"')
        self.assertEqual(
            cache.last_modified, "Wed, 09 Dec 2026 01:00:00 GMT"
        )
        self.assertEqual(cache.last_fetch_local, "t1")

    def test_subsequent_200_replaces_cached_data(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(200, {"ETag": '"a"'}, XML_SAMPLE, "t1")
        cache.handle_response(
            200,
            {
                "ETag": '"b"',
                "Last-Modified": "Wed, 09 Dec 2026 02:00:00 GMT",
            },
            "<rss><channel><item><title>Red Fire Danger Warning</title></item>"
            "</channel></rss>",
            "t2",
        )
        self.assertEqual(cache.titles, ["Red Fire Danger Warning"])
        self.assertEqual(cache.last_fetch_local, "t2")
        self.assertEqual(cache.etag, '"b"')
        self.assertEqual(
            cache.last_modified, "Wed, 09 Dec 2026 02:00:00 GMT"
        )

    def test_304_without_cache_raises(self):
        cache = const.ConditionalFeedCache()
        with self.assertRaises(ValueError):
            cache.handle_response(304, {}, None, "t1")


class TestCancelTransition(unittest.TestCase):
    MONSOON_XML = (
        "<rss><channel><pubDate>Mon, 21 Dec 2026 00:00:00 +0800</pubDate>"
        "<item><title>Strong Monsoon Signal issued "
        "(16:20 HKT 20/12/2026) </title></item>"
        "<item><title>Cold Weather Warning issued "
        "(11:45 HKT 19/12/2026) </title></item>"
        "</channel></rss>"
    )
    CANCEL_XML = (
        "<rss><channel><pubDate>Mon, 21 Dec 2026 07:05:00 +0800</pubDate>"
        "<item><title>Cold Weather Warning issued "
        "(11:45 HKT 19/12/2026) </title></item>"
        "</channel></rss>"
    )

    def _state(self, cache, key):
        return const.resolve_state(BY_KEY[key], cache.titles)

    def test_200_cancel_feed_clears_monsoon_state(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(
            200, {"ETag": '"a"', "Last-Modified": "Mon, 21 Dec 2026 00:00:00 GMT"},
            self.MONSOON_XML, "t1",
        )
        self.assertEqual(self._state(cache, "strong_monsoon"), "active")
        self.assertEqual(self._state(cache, "cold"), "active")

        cache.handle_response(
            200, {"ETag": '"b"', "Last-Modified": "Sun, 20 Dec 2026 23:05:00 GMT"},
            self.CANCEL_XML, "t2",
        )
        self.assertEqual(self._state(cache, "strong_monsoon"), "none")
        self.assertEqual(self._state(cache, "cold"), "active")

    def test_stale_304_cycle_forces_unconditional_refresh(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(
            200, {"ETag": '"a"', "Last-Modified": "Mon, 21 Dec 2026 00:00:00 GMT"},
            self.MONSOON_XML, "t1",
        )
        for _ in range(const.MAX_CONSECUTIVE_304):
            self.assertTrue(cache.request_headers())
            cache.handle_response(
                304, {"ETag": '"a"', "Last-Modified": "Mon, 21 Dec 2026 00:00:00 GMT"},
                None, "t2",
            )
        # Validators are stuck, so the next poll must ask for a full body.
        self.assertEqual(cache.request_headers(), {})
        cache.handle_response(
            200, {"ETag": '"b"', "Last-Modified": "Mon, 21 Dec 2026 07:05:00 GMT"},
            self.CANCEL_XML, "t3",
        )
        self.assertEqual(self._state(cache, "strong_monsoon"), "none")

    def test_200_resets_consecutive_304_counter(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(200, {"ETag": '"a"'}, self.MONSOON_XML, "t1")
        cache.handle_response(304, {"ETag": '"a"'}, None, "t2")
        cache.handle_response(200, {"ETag": '"a"'}, self.MONSOON_XML, "t3")
        self.assertEqual(cache.consecutive_304, 0)
        self.assertEqual(cache.request_headers(), {"If-None-Match": '"a"'})


class TestPublishedTimestamp(unittest.TestCase):
    PUBDATE_XML = (
        "<rss><channel><pubDate>Wed, 09 Dec 2026 08:00:38 +0800</pubDate>"
        "<item><title>Amber Rainstorm Warning</title></item></channel></rss>"
    )

    def test_pub_date_parses_aware_plus_0800(self):
        published, source = const.resolve_published_datetime(
            self.PUBDATE_XML, {}
        )
        self.assertEqual(source, "pubDate")
        self.assertIsNotNone(published)
        self.assertIsNotNone(published.tzinfo)
        self.assertEqual(
            published,
            datetime(
                2026, 12, 9, 8, 0, 38, tzinfo=timezone(timedelta(hours=8))
            ),
        )

    def test_fallback_to_last_modified(self):
        published, source = const.resolve_published_datetime(
            XML_SAMPLE,
            {"last-modified": "Wed, 09 Dec 2026 00:00:40 GMT"},
        )
        self.assertEqual(source, "last_modified")
        self.assertEqual(
            published, datetime(2026, 12, 9, 0, 0, 40, tzinfo=timezone.utc)
        )

    def test_invalid_pub_date_falls_back_to_last_modified(self):
        published, source = const.resolve_published_datetime(
            "<rss><channel><pubDate>not a date</pubDate></channel></rss>",
            {"Last-Modified": "Wed, 09 Dec 2026 00:00:40 GMT"},
        )
        self.assertEqual(source, "last_modified")
        self.assertEqual(
            published, datetime(2026, 12, 9, 0, 0, 40, tzinfo=timezone.utc)
        )

    def test_both_missing_returns_none_without_raising(self):
        self.assertEqual(const.resolve_published_datetime(XML_SAMPLE, {}), (None, None))
        self.assertEqual(
            const.resolve_published_datetime("<not-xml", {}), (None, None)
        )

    def test_both_invalid_returns_none_without_raising(self):
        self.assertEqual(
            const.resolve_published_datetime(
                "<rss><channel><pubDate>bogus</pubDate></channel></rss>",
                {"Last-Modified": "also bogus"},
            ),
            (None, None),
        )

    def test_cache_200_without_timestamps_still_populates_titles(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(200, {}, XML_SAMPLE, "2026-12-09T08:00:00+08:00")
        self.assertEqual(
            cache.titles, ["Amber Rainstorm Warning", "Tsunami Warning"]
        )
        self.assertEqual(cache.last_fetch_local, "2026-12-09T08:00:00+08:00")
        self.assertIsNone(cache.hko_published)
        self.assertIsNone(cache.published_source)

    def test_304_keeps_published_timestamp_and_fetch_time(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(
            200,
            {"ETag": '"abc"'},
            self.PUBDATE_XML,
            "2026-12-09T08:00:00+08:00",
        )
        before = (cache.hko_published, cache.published_source, cache.last_fetch_local)
        cache.handle_response(
            304,
            {"Last-Modified": "Wed, 09 Dec 2026 09:00:00 GMT"},
            "<rss><channel><pubDate>ignored</pubDate></channel></rss>",
            "2026-12-09T09:00:00+08:00",
        )
        self.assertEqual(
            (cache.hko_published, cache.published_source, cache.last_fetch_local),
            before,
        )
        self.assertEqual(cache.last_modified, "Wed, 09 Dec 2026 09:00:00 GMT")

    def test_subsequent_200_updates_published_timestamp(self):
        cache = const.ConditionalFeedCache()
        cache.handle_response(
            200, {}, self.PUBDATE_XML, "2026-12-09T08:00:00+08:00"
        )
        newer_xml = (
            "<rss><channel><pubDate>Wed, 09 Dec 2026 09:30:00 +0800</pubDate>"
            "</channel></rss>"
        )
        cache.handle_response(
            200, {}, newer_xml, "2026-12-09T09:31:00+08:00"
        )
        self.assertEqual(
            cache.hko_published,
            datetime(
                2026, 12, 9, 9, 30, 0, tzinfo=timezone(timedelta(hours=8))
            ),
        )
        self.assertEqual(cache.published_source, "pubDate")
        self.assertEqual(cache.last_fetch_local, "2026-12-09T09:31:00+08:00")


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
