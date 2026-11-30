"""Strict local CFTC-format ingestion, immutable snapshots and COT/OI features.

No network, database mutation, forecast or order execution. COT is aggregate
positioning, not a bid/ask order book and not daily contract-level exchange OI.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
import shutil
from statistics import fmean, pstdev

from .data import sha256_file
from .point_in_time import Feature, Observation, SeriesKey, asof_history, utc

GROUPS = {
    "legacy": {"commercial": "comm", "noncommercial": "noncomm", "nonreportable": "nonrept"},
    "disaggregated": {"producer": "prod_merc", "swap_dealer": "swap",
                      "managed_money": "m_money", "other_reportable": "other_rept",
                      "nonreportable": "nonrept"},
    "tff": {"dealer": "dealer", "asset_manager": "asset_mgr", "leveraged_funds": "lev_money",
            "other_reportable": "other_rept", "nonreportable": "nonrept"},
}
SCOPES = {"futures_only": "FutOnly", "combined": "Combined"}
SOURCE = "CFTC_LOCAL_IMPORT"


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _integer(raw: str) -> int:
    if not re.fullmatch(r"\d+", raw.strip()):
        raise ValueError("COT position/OI must be a nonnegative integer")
    result = int(raw)
    if result > 2**53 - 1:
        raise ValueError("position exceeds exact supported integer range")
    return result


def parse_cftc(path: Path, family: str, scope: str, received_at: datetime) -> list[Observation]:
    """Read all groups, preserving family/scope and leading-zero market codes.

This low-level parser accepts a caller-supplied receipt time for offline tests.
Production import obtains its own current clock after copying the raw bytes.
Annual files are current vintages: publication remains unknown, not inferred.
"""
    received_at = utc(received_at)
    if family not in GROUPS or scope not in SCOPES:
        raise ValueError("unsupported COT family or scope")
    source_hash = sha256_file(path)
    result = []
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        names = [re.sub(r"[^a-z0-9]+", "_", field.strip().lower()).strip("_") for field in header]
        if not names or len(set(names)) != len(names) or any(not name for name in names):
            raise ValueError("missing, duplicate or blank CFTC header")
        required = {"market_and_exchange_names", "as_of_date_in_form_yymmdd",
                    "cftc_contract_market_code", "open_interest_all"}
        fields = {}
        for group, prefix in GROUPS[family].items():
            for side in ("long", "short"):
                options = [f"{prefix}_positions_{side}_all"]
                if family == "legacy" and prefix in {"comm", "noncomm"}:
                    options.append(f"{'commercial' if prefix == 'comm' else 'noncommercial'}_positions_{side}_all")
                matches = [name for name in options if name in names]
                if len(matches) != 1:
                    raise ValueError(f"missing/ambiguous {family} group field: {group} {side}")
                fields[group, side] = matches[0]
        if not required.issubset(names):
            raise ValueError("missing CFTC identity/date/OI columns")
        # Reject schemas combining families rather than accidentally treating
        # their common Other Reportables columns as interchangeable.
        markers = {"legacy": {"comm_positions_long_all", "commercial_positions_long_all"},
                   "disaggregated": {"prod_merc_positions_long_all"},
                   "tff": {"dealer_positions_long_all"}}
        if any(markers[other].intersection(names) for other in markers if other != family):
            raise ValueError("mixed COT report families")
        for line, cells in enumerate(reader, 2):
            if not cells:
                continue
            try:
                if len(cells) != len(names):
                    raise ValueError("row width differs from header")
                row = dict(zip(names, (cell.strip() for cell in cells)))
                code = row["cftc_contract_market_code"]
                if not re.fullmatch(r"[A-Za-z0-9+.-]{1,40}", code) or not row["market_and_exchange_names"]:
                    raise ValueError("invalid market identity")
                raw_day = row["as_of_date_in_form_yymmdd"]
                if not re.fullmatch(r"\d{6}", raw_day):
                    raise ValueError("expected six-digit YYMMDD observation date")
                day = datetime.strptime(raw_day, "%y%m%d").date()
                for name in ("report_date_as_yyyy_mm_dd", "as_of_date_in_form_yyyy_mm_dd"):
                    if name in row and date.fromisoformat(row[name]) != day:
                        raise ValueError("CFTC date columns disagree")
                if day > received_at.date():
                    raise ValueError("future CFTC observation")
                if "futonly_or_combined" in row and row["futonly_or_combined"] != SCOPES[scope]:
                    raise ValueError("CFTC scope contradicts configured scope")
                identity = code, day
                if identity in seen:
                    raise ValueError("duplicate/ambiguous market-date within file")
                seen.add(identity)
                oi = _integer(row["open_interest_all"])
                revision = hashlib.sha256(_canonical(row).encode()).hexdigest()
                for group in GROUPS[family]:
                    long = _integer(row[fields[group, "long"]])
                    short = _integer(row[fields[group, "short"]])
                    if max(long, short) > oi:
                        raise ValueError("group long/short exceeds total OI")
                    result.append(Observation(SeriesKey(SOURCE, code, family, scope, group),
                        day, None, received_at, revision, source_hash,
                        (("long", long), ("short", short), ("open_interest", oi))))
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"CFTC row {line}: {exc}") from exc
    if not result:
        raise ValueError("empty CFTC data")
    return result


def _serialize(row: Observation) -> dict:
    result = asdict(row)
    result["observation_date"] = row.observation_date.isoformat()
    result["published_at"] = row.published_at.isoformat() if row.published_at else None
    result["available_at"] = row.available_at.isoformat()
    return result


def import_snapshot(source: Path, output_dir: Path, family: str, scope: str) -> dict:
    """Never overwrite raw data or publish a manifest for an invalid import."""
    if family not in GROUPS or scope not in SCOPES:
        raise ValueError("unsupported family/scope")
    if not source.is_file():
        raise ValueError("source file is missing")
    output_dir.mkdir(parents=True, exist_ok=False)
    raw, normalized = output_dir / "raw.csv", output_dir / "observations.jsonl"
    with source.open("rb") as incoming, raw.open("xb") as target:
        shutil.copyfileobj(incoming, target, length=1024 * 1024)
    received_at = datetime.now(timezone.utc)
    records = parse_cftc(raw, family, scope, received_at)
    with normalized.open("x", encoding="utf-8", newline="\n") as stream:
        for row in records:
            stream.write(_canonical(_serialize(row)) + "\n")
    manifest = {"schema_version": 1, "family": family, "scope": scope,
        "received_at": received_at.isoformat(), "available_at": received_at.isoformat(),
        "publication_timestamp": None, "availability_policy": "local receipt only; never backdated",
        "origin": "local CFTC-format file; upstream authenticity not independently verified",
        "source_path": str(source.resolve()), "raw_sha256": sha256_file(raw),
        "normalized_sha256": sha256_file(normalized), "observations": len(records),
        "report_rows": len(records) // len(GROUPS[family]),
        "markets": len({r.key.instrument for r in records}),
        "first_observation": min(r.observation_date for r in records).isoformat(),
        "last_observation": max(r.observation_date for r in records).isoformat(),
        "parser_sha256": sha256_file(Path(__file__))}
    with (output_dir / "manifest.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    return manifest


def load_snapshot(directory: Path) -> tuple[list[Observation], dict]:
    """Verify bytes and re-derive every normalized observation from raw input.

This detects mismatches even if a normalized checksum is recomputed. It is not
cryptographic signing: a writer controlling raw and manifest can forge both.
"""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    raw, normalized = directory / "raw.csv", directory / "observations.jsonl"
    if (type(manifest.get("schema_version")) is not int or manifest.get("schema_version") != 1 or
            sha256_file(raw) != manifest.get("raw_sha256") or
            sha256_file(normalized) != manifest.get("normalized_sha256")):
        raise ValueError("snapshot version/hash mismatch")
    received = utc(datetime.fromisoformat(manifest["received_at"]))
    if (received > datetime.now(timezone.utc) or manifest.get("available_at") != received.isoformat() or
            manifest.get("publication_timestamp") is not None):
        raise ValueError("snapshot availability/publication contract mismatch")
    records = parse_cftc(raw, manifest["family"], manifest["scope"], received)
    with normalized.open(encoding="utf-8") as stream:
        for row in records:
            if stream.readline().rstrip("\n") != _canonical(_serialize(row)):
                raise ValueError("normalized observation differs from raw-derived contract")
        if stream.read():
            raise ValueError("unexpected extra normalized records")
    expected = {"observations": len(records), "report_rows": len(records) // len(GROUPS[manifest["family"]]),
        "markets": len({r.key.instrument for r in records}),
        "first_observation": min(r.observation_date for r in records).isoformat(),
        "last_observation": max(r.observation_date for r in records).isoformat()}
    if any(manifest.get(name) != value for name, value in expected.items()):
        raise ValueError("manifest coverage differs from raw data")
    return records, manifest


def positioning_features(records: list[Observation], key: SeriesKey, signal_time: datetime,
                         *, window: int = 52, max_age: timedelta = timedelta(days=14)) -> dict:
    """Descriptive positioning, never calibrated probability or buying pressure."""
    if type(window) is not int or window < 2:
        raise ValueError("window must be an integer >= 2")
    if key.family not in GROUPS or key.scope not in SCOPES or key.group not in GROUPS[key.family]:
        raise ValueError("incompatible COT family/scope/group")
    history = asof_history(records, key, signal_time, max_age=max_age)
    base = {"key": asdict(key), "asof": utc(signal_time).isoformat(), "window_reports": window,
            "decision": "NO TRADE", "semantics": "descriptive COT aggregate; not daily contract OI or order flow"}
    if len(history) < window:
        known = [row for row in records if row.key == key and row.available_at <= utc(signal_time)]
        reason = "insufficient_history" if history else "stale_observation" if known else "not_yet_available_or_missing"
        return {**base, "status": "UNAVAILABLE", "reason": reason,
                "available_reports": len(history), "features": None}
    rows = history[-window:]
    values = [dict(row.values) for row in rows]
    for value in values:
        if (set(value) != {"long", "short", "open_interest"} or
                any(type(v) not in (int, float) or not isfinite(v) or v < 0 or v != int(v) for v in value.values()) or
                max(value["long"], value["short"]) > value["open_interest"]):
            raise ValueError("invalid COT metrics")
    nets = [value["long"] - value["short"] for value in values]
    oi = [value["open_interest"] for value in values]
    if oi[-1] <= 0 or fmean(oi) <= 0:
        return {**base, "status": "UNAVAILABLE", "reason": "zero_open_interest", "features": None}
    low, high = min(nets), max(nets)
    net_sd, oi_sd = pstdev(nets), pstdev(oi)
    features = {"net_position": nets[-1], "net_change": nets[-1] - nets[-2],
        "net_over_oi": nets[-1] / oi[-1],
        "cot_index": 100 * (nets[-1] - low) / (high - low) if high > low else None,
        "net_zscore": (nets[-1] - fmean(nets)) / net_sd if net_sd else None,
        "net_midrank_percentile": (sum(v < nets[-1] for v in nets) + 0.5 * sum(v == nets[-1] for v in nets)) / window,
        "oi_change": oi[-1] - oi[-2], "oi_ratio": oi[-1] / fmean(oi),
        "oi_zscore": (oi[-1] - fmean(oi)) / oi_sd if oi_sd else None}
    if any(value is not None and not isfinite(value) for value in features.values()):
        raise ValueError("non-finite derived COT feature")
    undefined = [name for name, value in features.items() if value is None]
    return {**base, "status": "PARTIAL" if undefined else "DESCRIPTIVE ONLY", "features": features,
        "undefined_features": undefined, "available_at": max(row.available_at for row in rows).isoformat(),
        "first_observation": rows[0].observation_date.isoformat(),
        "last_observation": rows[-1].observation_date.isoformat(),
        "nonweekly_intervals": sum((b.observation_date - a.observation_date).days != 7 for a, b in zip(rows, rows[1:])),
        "source_hashes": sorted({row.source_sha256 for row in rows}),
        "revisions": [row.revision for row in rows]}


def positioning_feature_packet(records: list[Observation], key: SeriesKey, signal_time: datetime,
                               *, window: int = 52, max_age: timedelta = timedelta(days=14)) -> tuple[Feature, ...]:
    """Expose fully defined COT features to the shared ML/DL input contract.

PARTIAL is rejected: constant-window undefined statistics are not imputed.
The lineage digest binds raw hashes, revisions and calculation configuration.
Existing trained models cannot use this new schema without a registered trial.
"""
    result = positioning_features(records, key, signal_time, window=window, max_age=max_age)
    if result["status"] != "DESCRIPTIVE ONLY":
        raise ValueError("COT feature packet unavailable or partially undefined")
    lineage = hashlib.sha256(_canonical({name: result[name] for name in
        ("key", "window_reports", "source_hashes", "revisions", "first_observation", "last_observation")}).encode()).hexdigest()
    available = datetime.fromisoformat(result["available_at"])
    return tuple(Feature(f"cot_{key.family}_{key.scope}_{key.group}_{window}_{name}", "macro", value,
                         available, lineage) for name, value in sorted(result["features"].items()))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--family", required=True, choices=tuple(GROUPS))
    parser.add_argument("--scope", required=True, choices=tuple(SCOPES))
    args = parser.parse_args(argv)
    print(json.dumps(import_snapshot(args.source, args.output_dir, args.family, args.scope), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
