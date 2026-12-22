"""Constants and pure helpers for HKO Weather Warning Summary.

Eleven merged sensors per PLAN.md v2.0.0, always exposed. This module has
no Home Assistant or aiohttp imports so it can be unit tested without a
running Home Assistant.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Mapping

_LOGGER = logging.getLogger(__name__)

DOMAIN = "hko_weather"
HKO_RSS_URL = "https://rss.weather.gov.hk/rss/WeatherWarningSummaryv2.xml"

# Fixed automatic polling: every 60 seconds with HTTP conditional GET.
POLL_INTERVAL = timedelta(seconds=60)

# Force an unconditional GET after this many consecutive 304 responses so a
# stale validator or caching proxy cannot pin cached warnings forever.
MAX_CONSECUTIVE_304 = 2

NONE = "none"
ACTIVE = "active"

# A title containing any of these is an invalidation notice, not an active
# warning (e.g. "Cold Weather Warning cancelled (09:45 HKT 22/12/2026)").
CANCEL_KEYWORDS: tuple[str, ...] = ("cancel", "no longer in force")


@dataclass(frozen=True)
class StateRule:
    """A rule that maps RSS titles to one state value."""

    state: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class SensorDefinition:
    """Definition of one merged warning sensor."""

    key: str
    name: str
    states: tuple[str, ...]
    priority: tuple[str, ...]
    rules: tuple[StateRule, ...]
    icon: str = "mdi:weather-alert"


WARNING_SENSORS: tuple[SensorDefinition, ...] = (
    SensorDefinition(
        key="typhoon_signal",
        name="Typhoon Signal",
        states=(
            NONE,
            "standby_1",
            "strong_wind_3",
            "no_8_ne",
            "no_8_nw",
            "no_8_se",
            "no_8_sw",
            "no_9",
            "no_10",
        ),
        priority=(
            "no_10",
            "no_9",
            "no_8_ne",
            "no_8_nw",
            "no_8_se",
            "no_8_sw",
            "strong_wind_3",
            "standby_1",
        ),
        rules=(
            StateRule("standby_1", ("standby",)),
            StateRule("strong_wind_3", ("strong wind",)),
            StateRule("no_8_ne", ("no. 8", "northeast")),
            StateRule("no_8_nw", ("no. 8", "northwest")),
            StateRule("no_8_se", ("no. 8", "southeast")),
            StateRule("no_8_sw", ("no. 8", "southwest")),
            StateRule("no_9", ("no. 9",)),
            StateRule("no_10", ("no. 10",)),
        ),
        icon="mdi:weather-hurricane",
    ),
    SensorDefinition(
        key="rainstorm",
        name="Rainstorm",
        states=(NONE, "amber", "red", "black"),
        priority=("black", "red", "amber"),
        rules=(
            StateRule("amber", ("amber", "rainstorm")),
            StateRule("red", ("red", "rainstorm")),
            StateRule("black", ("black", "rainstorm")),
        ),
        icon="mdi:weather-pouring",
    ),
    SensorDefinition(
        key="fire_danger",
        name="Fire Danger",
        states=(NONE, "yellow", "red"),
        priority=("red", "yellow"),
        rules=(
            StateRule("yellow", ("yellow", "fire")),
            StateRule("red", ("red", "fire")),
        ),
        icon="mdi:fire",
    ),
    SensorDefinition(
        key="flooding",
        name="Flooding in Northern New Territories",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("flooding", "northern new territories")),),
        icon="mdi:water",
    ),
    SensorDefinition(
        key="thunderstorm",
        name="Thunderstorm",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("thunderstorm",)),),
        icon="mdi:weather-lightning",
    ),
    SensorDefinition(
        key="landslip",
        name="Landslip",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("landslip",)),),
        icon="mdi:landslide",
    ),
    SensorDefinition(
        key="strong_monsoon",
        name="Strong Monsoon",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("monsoon",)),),
        icon="mdi:weather-windy",
    ),
    SensorDefinition(
        key="frost",
        name="Frost",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("frost",)),),
        icon="mdi:snowflake",
    ),
    SensorDefinition(
        key="cold",
        name="Cold",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("cold",)),),
        icon="mdi:thermometer-low",
    ),
    SensorDefinition(
        key="very_hot",
        name="Very Hot",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("very hot",)),),
        icon="mdi:thermometer-high",
    ),
    SensorDefinition(
        key="tsunami",
        name="Tsunami",
        states=(NONE, ACTIVE),
        priority=(ACTIVE,),
        rules=(StateRule(ACTIVE, ("tsunami",)),),
        icon="mdi:waves",
    ),
)

SENSOR_KEYS: tuple[str, ...] = tuple(d.key for d in WARNING_SENSORS)


def parse_titles(xml_data: str) -> list[str]:
    """Extract warning titles from the HKO RSS XML."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return []

    titles: list[str] = []
    for item in root.iter("item"):
        title = item.findtext("title")
        if title and title.strip():
            titles.append(title.strip())
    return titles


def is_cancellation_title(title: str) -> bool:
    """Return True when a title is an invalidation notice."""
    lowered = title.lower()
    return any(keyword in lowered for keyword in CANCEL_KEYWORDS)


def is_warning_active(keywords: tuple[str, ...], titles: list[str]) -> bool:
    """Return True when any non-cancellation title contains all keywords."""
    return any(
        all(keyword in title.lower() for keyword in keywords)
        for title in titles
        if not is_cancellation_title(title)
    )


def resolve_state(definition: SensorDefinition, titles: list[str]) -> str:
    """Return the highest-priority state that matches the given titles."""
    rules = {rule.state: rule for rule in definition.rules}
    for state in definition.priority:
        rule = rules.get(state)
        if rule is not None and is_warning_active(rule.keywords, titles):
            return state
    return NONE


def _header(headers: Mapping[str, str], name: str) -> str | None:
    """Return a header value using a case-insensitive lookup."""
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return None


def _ensure_aware(value: datetime) -> datetime:
    """Return a timezone-aware datetime, assuming UTC when naive."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _parse_http_date(raw: str) -> datetime | None:
    """Parse an HTTP/RFC 822 date string, returning None on failure."""
    try:
        return _ensure_aware(parsedate_to_datetime(raw.strip()))
    except (TypeError, ValueError) as err:
        _LOGGER.warning("Could not parse timestamp %r: %s", raw, err)
        return None


def parse_pub_date(xml_data: str) -> datetime | None:
    """Return the timezone-aware <channel><pubDate> from the RSS XML."""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as err:
        _LOGGER.warning("Could not parse HKO RSS XML for pubDate: %s", err)
        return None

    raw = root.findtext("./channel/pubDate")
    if raw is None:
        raw = root.findtext(".//pubDate")
    if not raw or not raw.strip():
        return None

    try:
        return _ensure_aware(parsedate_to_datetime(raw.strip()))
    except (TypeError, ValueError) as err:
        _LOGGER.warning("Could not parse HKO pubDate %r: %s", raw, err)
        return None


def parse_http_datetime(raw: str | None) -> datetime | None:
    """Parse an HTTP Last-Modified style timestamp."""
    if not raw or not raw.strip():
        return None
    return _parse_http_date(raw)


def resolve_published_datetime(
    xml_data: str, headers: Mapping[str, str]
) -> tuple[datetime | None, str | None]:
    """Resolve the HKO publish time from pubDate, then Last-Modified.

    Returns (datetime, source) where source is "pubDate",
    "last_modified", or None. Never fabricates the current time.
    """
    published = parse_pub_date(xml_data)
    if published is not None:
        return published, "pubDate"

    published = parse_http_datetime(_header(headers, "Last-Modified"))
    if published is not None:
        return published, "last_modified"

    return None, None


@dataclass
class ConditionalFeedCache:
    """Cache backing HTTP conditional GET for the HKO RSS feed.

    Tracks the validators plus the last parsed payload so a 304 Not Modified
    response can reuse data without re-parsing XML or touching the HKO
    publish time / local fetch time.
    """

    etag: str | None = None
    last_modified: str | None = None
    titles: list[str] = field(default_factory=list)
    hko_published: datetime | None = None
    published_source: str | None = None
    last_fetch_local: str | None = None
    has_data: bool = False
    consecutive_304: int = 0

    def request_headers(self) -> dict[str, str]:
        """Build conditional request headers from the cached validators."""
        if self.consecutive_304 >= MAX_CONSECUTIVE_304:
            return {}
        headers: dict[str, str] = {}
        if self.etag:
            headers["If-None-Match"] = self.etag
        if self.last_modified:
            headers["If-Modified-Since"] = self.last_modified
        return headers

    def handle_response(
        self,
        status: int,
        headers: Mapping[str, str],
        body: str | None,
        now_iso: str,
    ) -> "ConditionalFeedCache":
        """Apply an HTTP response to the cache and return it."""
        if status == 304:
            if not self.has_data:
                raise ValueError(
                    "Received 304 Not Modified without cached feed data"
                )
            # Reuse titles, hko_published, published_source and
            # last_fetch_local unchanged; only refresh validators.
            etag = _header(headers, "ETag")
            last_modified = _header(headers, "Last-Modified")
            if etag:
                self.etag = etag
            if last_modified:
                self.last_modified = last_modified
            self.consecutive_304 += 1
            return self

        if status == 200:
            self.titles = parse_titles(body or "")
            self.hko_published, self.published_source = (
                resolve_published_datetime(body or "", headers)
            )
            self.etag = _header(headers, "ETag")
            self.last_modified = _header(headers, "Last-Modified")
            self.last_fetch_local = now_iso
            self.has_data = True
            self.consecutive_304 = 0
            return self

        raise ValueError(f"Unexpected HTTP status {status} from HKO RSS feed")
