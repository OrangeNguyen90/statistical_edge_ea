"""Immutable ECB reference snapshots with conservative retrieval-time availability.

Daily reference rates are information-only observations, never broker prices,
fills or historical release vintages. No third-party or broker API is called.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
from math import isfinite
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from .data import sha256_file

ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml"
FX_NS = "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"
ENVELOPE = "{http://www.gesmes.org/xml/2002-08-01}Envelope"
MAX_BYTES = 32 * 1024 * 1024
FIELDS = ("observed_date", "usd_per_eur", "available_at_utc")


def _utc(value: str | datetime) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if not isinstance(result, datetime) or result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("availability/query timestamps must be timezone-aware")
    return result.astimezone(timezone.utc)


def _ecb_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname == "www.ecb.europa.eu" and parsed.port in (None, 443)


@dataclass(frozen=True)
class ReferenceObservation:
    observed_date: date
    usd_per_eur: float
    available_at_utc: datetime


def iter_ecb_usd(path: Path, retrieved_at: datetime):
    """Parse descending daily observations while clearing processed XML nodes."""
    retrieved_at = _utc(retrieved_at)
    stack = []
    current_day = previous_day = None
    day_usd = 0
    days = rows = 0
    try:
        for event, element in ET.iterparse(path, events=("start", "end")):
            if event == "start":
                if not stack and element.tag != ENVELOPE:
                    raise ValueError("unexpected ECB XML root")
                stack.append(element)
                if "time" in element.attrib:
                    if element.tag != f"{{{FX_NS}}}Cube" or current_day is not None:
                        raise ValueError("invalid/nested daily ECB observation")
                    current_day = date.fromisoformat(element.attrib["time"])
                    if (current_day > retrieved_at.date() or
                            (previous_day is not None and current_day >= previous_day)):
                        raise ValueError("future, duplicate or unordered ECB dates")
                    day_usd = 0
                    days += 1
                continue
            if element.tag == f"{{{FX_NS}}}Cube" and element.get("currency") == "USD":
                if current_day is None or day_usd:
                    raise ValueError("missing day or duplicate USD rate")
                value = float(element.attrib["rate"])
                if not isfinite(value) or value <= 0:
                    raise ValueError("invalid ECB USD reference rate")
                day_usd += 1
                rows += 1
                yield ReferenceObservation(current_day, value, retrieved_at)
            if "time" in element.attrib:
                if day_usd != 1:
                    raise ValueError("daily ECB observation lacks exactly one USD rate")
                previous_day, current_day = current_day, None
            stack.pop()
            if stack:
                stack[-1].remove(element)
            element.clear()
    except (ET.ParseError, KeyError, TypeError) as exc:
        raise ValueError(f"invalid ECB XML: {exc}") from exc
    if not days or rows != days:
        raise ValueError("empty/incomplete ECB USD snapshot")


def normalize_ecb_snapshot(raw: Path, normalized: Path, retrieved_at: datetime) -> dict:
    """Write a new normalized CSV; arbitrary historical release times are forbidden."""
    retrieved_at = _utc(retrieved_at)
    count = 0
    first = last = None
    with normalized.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for observation in iter_ecb_usd(raw, retrieved_at):
            writer.writerow((observation.observed_date.isoformat(), observation.usd_per_eur,
                             observation.available_at_utc.isoformat()))
            first = observation.observed_date if first is None else first
            last = observation.observed_date
            count += 1
    return {"rows": count, "first_observed_date": last.isoformat(),
            "last_observed_date": first.isoformat(),
            "available_at_utc": retrieved_at.isoformat(), "availability_policy": "completed retrieval time only"}


def acquire_ecb_snapshot(output_dir: Path, *, raw_file: Path | None = None) -> dict:
    """Download one fixed official HTTPS resource; preserve old/partial attempts."""
    output_dir.mkdir(parents=True, exist_ok=False)
    raw = output_dir / "ecb-eurofxref-hist.xml"
    normalized = output_dir / "ecb-usd.csv"
    size = 0
    resolved_url = None
    headers = {}
    acquisition = "local import; claimed ECB origin is not independently authenticated"
    if raw_file is not None:
        with raw_file.open("rb") as source, raw.open("xb") as target:
            while chunk := source.read(64 * 1024):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("ECB snapshot exceeds 32 MiB limit")
                target.write(chunk)
    else:
        request = Request(ECB_URL, headers={"User-Agent": "ICT-Edge-Research/0.1 (reference data audit)"})
        with urlopen(request, timeout=60) as response:
            resolved_url = response.geturl()
            if response.status != 200 or not _ecb_url(resolved_url):
                raise ValueError("unexpected ECB response status or destination")
            with raw.open("xb") as stream:
                while chunk := response.read(64 * 1024):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError("ECB snapshot exceeds 32 MiB limit")
                    stream.write(chunk)
            headers = {name: response.headers.get(name) for name in ("Content-Type", "Last-Modified", "ETag")}
        acquisition = "HTTPS download with default certificate verification"
    # Local imports become available now, even if their observation dates or
    # file modification times are old. Never accept a caller-supplied vintage.
    retrieved = datetime.now(timezone.utc)
    summary = normalize_ecb_snapshot(raw, normalized, retrieved)
    manifest = {"schema_version": 1, "provider": "ECB", "series": "USD_PER_EUR_REFERENCE",
                "requested_url": ECB_URL, "resolved_url": resolved_url,
                "acquisition": acquisition,
                "retrieved_at_utc": retrieved.isoformat(), "response_headers": headers,
                "raw_bytes": size, "raw_sha256": sha256_file(raw),
                "normalized_sha256": sha256_file(normalized), **summary,
                "usage": "information-only reference; no broker execution or historical vintage claim"}
    with (output_dir / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return manifest


def asof_reference(snapshot_dir: Path, signal_time: datetime, *,
                    max_age_days: int = 7) -> ReferenceObservation | None:
    """Return latest known reference only after verified snapshot availability.

    Missing/corrupt snapshots raise; an unavailable or stale reference returns
    None. Historical dates in a current snapshot never imply vintage knowledge.
    """
    signal_time = _utc(signal_time)
    if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 0:
        raise ValueError("max_age_days must be a nonnegative integer")
    raw, normalized = snapshot_dir / "ecb-eurofxref-hist.xml", snapshot_dir / "ecb-usd.csv"
    manifest = json.loads((snapshot_dir / "manifest.json").read_text(encoding="utf-8"))
    if (manifest.get("schema_version") != 1 or manifest.get("provider") != "ECB" or
            manifest.get("series") != "USD_PER_EUR_REFERENCE" or manifest.get("requested_url") != ECB_URL or
            (manifest.get("resolved_url") is not None and not _ecb_url(manifest["resolved_url"])) or
            manifest.get("raw_sha256") != sha256_file(raw) or
            manifest.get("normalized_sha256") != sha256_file(normalized) or
            manifest.get("raw_bytes") != raw.stat().st_size):
        raise ValueError("invalid or hash-mismatched ECB snapshot manifest")
    available = _utc(manifest["retrieved_at_utc"])
    if manifest.get("available_at_utc") != available.isoformat():
        raise ValueError("reference availability differs from completed retrieval")
    result = None
    count = 0
    previous = latest = None
    with normalized.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("invalid normalized reference schema")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("invalid normalized reference row width")
            stamp, value = date.fromisoformat(row["observed_date"]), float(row["usd_per_eur"])
            if (stamp > available.date() or (previous is not None and stamp >= previous) or
                    not isfinite(value) or value <= 0 or _utc(row["available_at_utc"]) != available):
                raise ValueError("invalid normalized reference observation/availability")
            latest = stamp if latest is None else latest
            previous = stamp
            count += 1
            if available <= signal_time and 0 <= (signal_time.date() - stamp).days <= max_age_days:
                if result is None:
                    result = ReferenceObservation(stamp, value, available)
    if (not count or count != manifest.get("rows") or
            previous.isoformat() != manifest.get("first_observed_date") or
            latest.isoformat() != manifest.get("last_observed_date")):
        raise ValueError("normalized reference coverage differs from manifest")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="new local snapshot directory")
    parser.add_argument("--raw-file", type=Path, help="optional existing XML; availability starts at import time")
    args = parser.parse_args(argv)
    try:
        result = acquire_ecb_snapshot(args.output_dir, raw_file=args.raw_file)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Snapshot failed closed; partial files preserved: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
