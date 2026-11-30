"""All CFTC-shaped rows in this file are artificial test fixtures."""
import csv
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from ict_statistical_edge.cot_data import GROUPS, SCOPES, import_snapshot, load_snapshot, parse_cftc, positioning_features, positioning_feature_packet
from ict_statistical_edge.data import sha256_file
from ict_statistical_edge.point_in_time import Observation, SeriesKey

STAMP = datetime(2026, 6, 30, tzinfo=timezone.utc)
HASH = "a" * 64


def fixture(path, family="tff", scope="futures_only", change=None):
    row = {"Market_and_Exchange_Names": "ARTIFICIAL FIXTURE - NOT MARKET DATA",
           "As_of_Date_In_Form_YYMMDD": "260623", "Report_Date_as_YYYY-MM-DD": "2026-06-23",
           "CFTC_Contract_Market_Code": "000001", "Open_Interest_All": "1000",
           "FutOnly_or_Combined": SCOPES[scope]}
    for prefix in GROUPS[family].values():
        row[prefix + "_positions_long_all"] = "120"
        row[prefix + "_positions_short_all"] = "100"
    if change:
        row.update(change)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)


class COTTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "fixture.csv"
        fixture(self.source)

    def test_all_families_scopes_and_leading_zero_codes(self):
        for family in GROUPS:
            for scope in SCOPES:
                fixture(self.source, family, scope)
                rows = parse_cftc(self.source, family, scope, STAMP)
                self.assertEqual(len(rows), len(GROUPS[family]))
                self.assertEqual(rows[0].key.instrument, "000001")
                self.assertEqual(rows[0].key.family, family)
                self.assertEqual(rows[0].key.scope, scope)
                self.assertIsNone(rows[0].published_at)
                self.assertEqual(rows[0].available_at, STAMP)

    def test_wrong_family_scope_dates_and_positions_reject(self):
        with self.assertRaises(ValueError):
            parse_cftc(self.source, "legacy", "futures_only", STAMP)
        with self.assertRaises(ValueError):
            parse_cftc(self.source, "tff", "combined", STAMP)
        for change in ({"Report_Date_as_YYYY-MM-DD": "2026-06-22"},
                       {"Open_Interest_All": "nan"}, {"dealer_positions_long_all": "1001"},
                       {"dealer_positions_long_all": "-1"}, {"dealer_positions_long_all": "."},
                       {"CFTC_Contract_Market_Code": ""}, {"comm_positions_long_all": "1"}):
            fixture(self.source, change=change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                parse_cftc(self.source, "tff", "futures_only", STAMP)

    def test_duplicate_row_header_and_width_are_rejected(self):
        lines = self.source.read_text().splitlines()
        for content in ("\n".join(lines + [lines[1]]), lines[0] + ",Open_Interest_All\n" + lines[1] + ",1000",
                        "\n".join([lines[0], lines[1] + ",extra"])):
            self.source.write_text(content)
            with self.assertRaises(ValueError):
                parse_cftc(self.source, "tff", "futures_only", STAMP)

    def test_snapshot_reconciles_raw_normalized_and_coverage(self):
        output = self.root / "snapshot"
        original = sha256_file(self.source)
        manifest = import_snapshot(self.source, output, "tff", "futures_only")
        rows, loaded = load_snapshot(output)
        self.assertEqual(manifest, loaded)
        self.assertEqual(len(rows), 5)
        self.assertEqual(manifest["raw_sha256"], original)
        self.assertEqual(sha256_file(self.source), original)
        self.assertGreaterEqual(datetime.fromisoformat(manifest["available_at"]), STAMP)
        with self.assertRaises(FileExistsError):
            import_snapshot(self.source, output, "tff", "futures_only")

    def test_normalized_tampering_even_with_new_hash_is_rejected(self):
        output = self.root / "snapshot"
        manifest = import_snapshot(self.source, output, "tff", "futures_only")
        normalized = output / "observations.jsonl"
        normalized.write_text(normalized.read_text().replace('"long",120', '"long",121'))
        manifest["normalized_sha256"] = sha256_file(normalized)
        (output / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "raw-derived"):
            load_snapshot(output)

    def test_missing_snapshot_raw_hash_and_manifest_coverage_fail_closed(self):
        with self.assertRaises(FileNotFoundError):
            load_snapshot(self.root / "missing")
        output = self.root / "snapshot"
        manifest = import_snapshot(self.source, output, "tff", "futures_only")
        manifest["markets"] = 999
        (output / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "coverage"):
            load_snapshot(output)
        (output / "raw.csv").write_text("tampered")
        with self.assertRaisesRegex(ValueError, "hash"):
            load_snapshot(output)

    def test_bad_import_preserves_raw_and_does_not_publish_manifest(self):
        self.source.write_text("invalid")
        output = self.root / "snapshot"
        with self.assertRaises(ValueError):
            import_snapshot(self.source, output, "tff", "futures_only")
        self.assertTrue((output / "raw.csv").exists())
        self.assertFalse((output / "manifest.json").exists())

    def series(self):
        key = SeriesKey("fixture", "000001", "tff", "futures_only", "dealer")
        return [Observation(key, date(2026, 6, 9) + timedelta(days=7*i), None,
            datetime(2026, 6, 12, tzinfo=timezone.utc) + timedelta(days=7*i), str(i)*64, HASH,
            (("long", 100 + 10*i), ("short", 100), ("open_interest", 1000 + 100*i))) for i in range(3)]

    def test_positioning_arithmetic_and_zero_variance(self):
        rows = self.series()
        report = positioning_features(rows, rows[0].key, STAMP, window=3)
        values = report["features"]
        self.assertEqual(values["net_position"], 20)
        self.assertEqual(values["net_change"], 10)
        self.assertEqual(values["cot_index"], 100)
        self.assertAlmostEqual(values["net_over_oi"], 20 / 1200)
        self.assertAlmostEqual(values["oi_ratio"], 1200 / 1100)
        self.assertAlmostEqual(values["net_midrank_percentile"], 2.5 / 3)
        self.assertEqual(report["nonweekly_intervals"], 0)
        flat = [replace(row, values=rows[0].values) for row in rows]
        report = positioning_features(flat, rows[0].key, STAMP, window=3)
        self.assertEqual(report["status"], "PARTIAL")
        self.assertIsNone(report["features"]["cot_index"])
        self.assertIsNone(report["features"]["oi_zscore"])

    def test_insufficient_stale_future_and_wrong_group_fail_closed(self):
        rows = self.series()
        for stamp, window in ((STAMP, 13), (STAMP + timedelta(days=30), 3), (STAMP - timedelta(days=30), 3)):
            report = positioning_features(rows, rows[0].key, stamp, window=window)
            self.assertEqual(report["status"], "UNAVAILABLE")
            self.assertIsNone(report["features"])
        self.assertEqual(positioning_features(rows, rows[0].key, STAMP, window=13)["reason"], "insufficient_history")
        self.assertEqual(positioning_features(rows, rows[0].key, STAMP + timedelta(days=30), window=3)["reason"], "stale_observation")
        future = replace(rows[-1], available_at=STAMP + timedelta(days=1), revision="f"*64,
                         values=(("long", 300), ("short", 0), ("open_interest", 1200)))
        self.assertEqual(positioning_features(rows, rows[0].key, STAMP, window=3),
                         positioning_features(rows + [future], rows[0].key, STAMP, window=3))
        with self.assertRaises(ValueError):
            positioning_features(rows, replace(rows[0].key, group="managed_money"), STAMP)

    def test_macro_feature_packet_is_explicit_and_rejects_partial_values(self):
        rows = self.series()
        packet = positioning_feature_packet(rows, rows[0].key, STAMP, window=3)
        self.assertEqual(len(packet), 9)
        self.assertTrue(all(value.branch == "macro" and value.available_at <= STAMP for value in packet))
        flat = [replace(row, values=rows[0].values) for row in rows]
        with self.assertRaises(ValueError):
            positioning_feature_packet(flat, rows[0].key, STAMP, window=3)


if __name__ == "__main__":
    unittest.main()
