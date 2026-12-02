"""Synthetic file-integrity fixtures; no market data or MQL execution."""

import csv
import json
from pathlib import Path
import tempfile
import unittest

from ict_statistical_edge.mtf_golden import CODE_FILES, CONTRACT, FIELDS, ROOT, verify_vectors
from ict_statistical_edge.data import sha256_file


class GoldenIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "vectors"
        self.directory.mkdir()
        vectors = self.directory / "vectors.csv"
        vectors.write_text("fixture only\n", encoding="ascii")
        self.expected = {
            "case_id": "fixture_M5", "valid": 1, "mask": 1, "bias": 1,
            "gaps": 0, "available_epoch": 1712707200,
        }
        self.report_path = self.directory / "expected.json"
        report = {
            "contract": CONTRACT,
            "vectors_sha256": sha256_file(vectors),
            "code_sha256": {name: sha256_file(ROOT / name) for name in CODE_FILES},
            "cases": [self.expected],
        }
        self.report_path.write_text(json.dumps(report), encoding="utf-8")
        self.actual = Path(self.temp.name) / "actual.csv"
        self.write_actual([self.expected])

    def write_actual(self, rows):
        with self.actual.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def test_matching_file_and_code_hashes_are_accepted(self):
        self.assertEqual(verify_vectors(self.directory, self.actual)["status"], "MATCH")

    def test_vector_tampering_is_rejected(self):
        with (self.directory / "vectors.csv").open("a", encoding="ascii") as handle:
            handle.write("tampered\n")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verify_vectors(self.directory, self.actual)

    def test_missing_duplicate_and_mismatched_actual_rows_are_rejected(self):
        for rows in ([], [self.expected, self.expected], [{**self.expected, "mask": 2}]):
            with self.subTest(rows=rows):
                self.write_actual(rows)
                with self.assertRaisesRegex(ValueError, "duplicate actual case|MQL comparison failed"):
                    verify_vectors(self.directory, self.actual)

    def test_actual_schema_and_code_hash_are_enforced(self):
        self.actual.write_text("wrong,header\na,b\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "schema mismatch"):
            verify_vectors(self.directory, self.actual)
        report = json.loads(self.report_path.read_text(encoding="utf-8"))
        report["code_sha256"][CODE_FILES[0]] = "0" * 64
        self.report_path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "code hash mismatch"):
            verify_vectors(self.directory, self.actual)


if __name__ == "__main__":
    unittest.main()
