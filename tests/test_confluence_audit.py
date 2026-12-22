"""Artificial golden records test comparison safety, not actual MQL execution."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ict_statistical_edge.confluence_audit import FIELDS, build, compare_records, read_records, row


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


class AuditTests(unittest.TestCase):
    def test_existing_output_is_refused_before_reading_sources(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "exists"):
                build(Path("missing"), Path(directory))

    def test_numeric_rounding_and_order_are_tolerated(self):
        with TemporaryDirectory() as directory:
            a, b = Path(directory)/"a.csv", Path(directory)/"b.csv"
            records = [row("a", "ZONE", "z", lower=1.2, upper=1.3, depth=.1), row("b", "FRAME", "M5", state="BLOCKED")]
            write(a, records)
            write(b, [records[1], dict(records[0], lower="1.2000000000000000")])
            self.assertEqual(compare_records(a, b), 2)
            with self.assertRaisesRegex(ValueError, "aliases"):
                compare_records(a, a)

    def test_missing_extra_duplicate_and_nonfinite_rejected(self):
        with TemporaryDirectory() as directory:
            a, b = Path(directory)/"a.csv", Path(directory)/"b.csv"
            one, two = row("a", "ZONE", "z", lower=1.2), row("b", "FRAME", "M5", state="BLOCKED")
            write(a, [one, two])
            for rows in ([one], [one, two, row("c", "FRAME", "H1")], [one, one], [dict(one, lower="nan"), two]):
                write(b, rows)
                with self.assertRaises(ValueError):
                    compare_records(a, b)

    def test_lifecycle_or_signal_change_fails_comparison(self):
        with TemporaryDirectory() as directory:
            a, b = Path(directory)/"a.csv", Path(directory)/"b.csv"
            original = row("a", "ZONE", "z", lower=1.2, state="TOUCHED", touches=1)
            write(a, [original])
            for change in ({"state": "INVALIDATED"}, {"touches": 2}, {"lower": 1.2001}):
                write(b, [dict(original, **change)])
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    compare_records(a, b)

    def test_empty_and_malformed_records_fail(self):
        with TemporaryDirectory() as directory:
            a = Path(directory)/"a.csv"
            write(a, [])
            with self.assertRaisesRegex(ValueError, "empty"):
                read_records(a)
            a.write_text("case_id,record\na,ZONE\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "schema"):
                read_records(a)


if __name__ == "__main__":
    unittest.main()
