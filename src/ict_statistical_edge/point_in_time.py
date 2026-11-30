"""Research-only vintage selection and explicit ML/DL feature provenance.

Hashes establish identity, not authenticity. Callers must qualify source
vintages; the CFTC file importer deliberately uses current receipt time.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from math import isfinite
import re


def utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return value.astimezone(timezone.utc)


def digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("expected lowercase SHA-256")
    return value


def text_id(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("identity must be a nonempty trimmed string")
    return value


@dataclass(frozen=True, order=True)
class SeriesKey:
    source: str
    instrument: str
    family: str
    scope: str
    group: str

    def __post_init__(self):
        for value in (self.source, self.instrument, self.family, self.scope, self.group):
            text_id(value)


@dataclass(frozen=True)
class Observation:
    key: SeriesKey
    observation_date: date
    published_at: datetime | None
    available_at: datetime
    revision: str
    source_sha256: str
    values: tuple[tuple[str, float], ...]

    def __post_init__(self):
        if not isinstance(self.key, SeriesKey) or type(self.observation_date) is not date:
            raise ValueError("invalid series key or observation date")
        available = utc(self.available_at)
        object.__setattr__(self, "available_at", available)
        if self.observation_date > available.date():
            raise ValueError("observation is later than availability")
        if self.published_at is not None:
            publication = utc(self.published_at)
            if publication > available or publication.date() < self.observation_date:
                raise ValueError("invalid publication/availability order")
            object.__setattr__(self, "published_at", publication)
        digest(self.revision)
        digest(self.source_sha256)
        if not isinstance(self.values, tuple) or not self.values:
            raise ValueError("values must be a nonempty immutable tuple")
        names = []
        for pair in self.values:
            if not isinstance(pair, tuple) or len(pair) != 2:
                raise ValueError("invalid metric pair")
            name, value = pair
            names.append(text_id(name))
            if type(value) not in (float, int) or not isfinite(value):
                raise ValueError("metrics must be finite numbers, not bool")
        if len(set(names)) != len(names):
            raise ValueError("duplicate metric name")


def asof_history(records: list[Observation], key: SeriesKey, signal_time: datetime,
                 *, max_age: timedelta) -> tuple[Observation, ...]:
    """Latest available revision per date, sorted by observation date.

Old observations remain in lookbacks; max_age applies to the latest date.
Revision receipt order is authoritative, never lexical hash order. A revision
to an older date does not displace a newer observation. Equal-time collisions
are rejected instead of depending on input order.
"""
    signal_time = utc(signal_time)
    if not isinstance(key, SeriesKey) or not isinstance(max_age, timedelta) or max_age < timedelta(0):
        raise ValueError("invalid key or freshness budget")
    versions: dict[tuple[date, datetime], Observation] = {}
    selected: dict[date, Observation] = {}
    for row in records:
        if not isinstance(row, Observation):
            raise ValueError("invalid observation")
        if row.key != key or row.available_at > signal_time:
            continue
        version = row.observation_date, row.available_at
        if version in versions:
            raise ValueError("duplicate or ambiguous same-time revision")
        versions[version] = row
        previous = selected.get(row.observation_date)
        if previous is None or row.available_at > previous.available_at:
            selected[row.observation_date] = row
    ordered = tuple(selected[day] for day in sorted(selected))
    if ordered:
        # Date-only observation age is conservatively measured from UTC midnight.
        latest = datetime.combine(ordered[-1].observation_date, datetime.min.time(), timezone.utc)
        if signal_time - latest > max_age:
            return ()
    return ordered


@dataclass(frozen=True)
class Feature:
    name: str
    branch: str
    value: float
    available_at: datetime
    source_sha256: str

    def __post_init__(self):
        text_id(self.name)
        if self.branch not in {"macro", "htf", "intraday", "event", "execution"}:
            raise ValueError("unknown ML/DL branch")
        if type(self.value) not in (int, float) or not isfinite(self.value):
            raise ValueError("feature must be finite")
        object.__setattr__(self, "available_at", utc(self.available_at))
        digest(self.source_sha256)


def feature_vector(features: tuple[Feature, ...], schema: tuple[str, ...],
                   signal_time: datetime) -> tuple[float, ...]:
    """Strict, ordered input for either ML or neural branches; no imputation.

The source engine must enforce freshness. No preprocessing or fitted model is
created here; this contract does not certify source authenticity or model skill.
"""
    signal_time = utc(signal_time)
    if (not isinstance(schema, tuple) or not schema or
            any(not isinstance(name, str) or not name.strip() for name in schema) or
            len(set(schema)) != len(schema) or not isinstance(features, tuple)):
        raise ValueError("invalid feature schema")
    if any(not isinstance(value, Feature) for value in features):
        raise ValueError("invalid feature")
    by_name = {value.name: value for value in features}
    if len(by_name) != len(features) or set(by_name) != set(schema):
        raise ValueError("missing, extra or duplicate feature; no silent imputation")
    if any(value.available_at > signal_time for value in features):
        raise ValueError("feature available after decision")
    return tuple(float(by_name[name].value) for name in schema)
