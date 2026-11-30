"""Small artificial CSV fixtures test parsing/memory contracts, not markets."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ict_statistical_edge.data import iter_csv, load_csv, scan_csv, sha256_file

HEADER = "timestamp,open,high,low,close,tick_volume,spread_points,symbol,timeframe\n"
ROW = "2025-01-01T00:00:00Z,100,102,99,101,1,2,EURUSD,M5\n"


class StreamingDataTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "artificial.csv"

    def write(self, text):
        self.path.write_text(text, encoding="utf-8")

    def test_iterator_loader_and_scanner_agree_without_filling_gap(self):
        self.write(HEADER + ROW + ROW.replace("00:00:00Z", "00:10:00Z").replace(",1,2,", ",0,,"))
        bars, quality = load_csv(self.path, "M5", expected_symbol="EURUSD")
        self.assertEqual(list(iter_csv(self.path, "M5", expected_symbol="EURUSD")), bars)
        self.assertEqual(scan_csv(self.path, "M5", expected_symbol="EURUSD"), quality)
        self.assertEqual((quality.rows, quality.gaps, quality.zero_volume, quality.missing_spread), (2, 1, 1, 1))
        self.assertEqual(sha256_file(self.path), hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_iteration_is_lazy_but_exhaustion_rejects_invalid_suffix(self):
        self.write(HEADER + ROW + ROW.replace("00:00:00Z", "00:05:00Z").replace(",102,", ",nan,"))
        iterator = iter_csv(self.path, "M5")
        self.assertEqual(next(iterator).open, 100)
        with self.assertRaisesRegex(ValueError, "invalid OHLC"):
            next(iterator)
        with self.assertRaises(ValueError):
            scan_csv(self.path, "M5")

    def test_fail_closed_on_schema_time_identity_and_nonfinite_errors(self):
        invalid = ["", HEADER, HEADER + ROW + ROW,
                   HEADER.replace("open,high", "open,open") + ROW,
                   HEADER + ROW.rstrip() + ",EXTRA\n",
                   HEADER + ROW.rsplit(",", 1)[0] + "\n",
                   HEADER + ROW.replace("T00:00:00Z", "T00:00:00"),
                   HEADER + ROW.replace("EURUSD", "GBPUSD"),
                   HEADER + ROW.replace("M5", "M15"),
                   HEADER + ROW.replace(",1,2,", ",1,inf,")]
        for text in invalid:
            with self.subTest(text=text):
                self.write(text)
                with self.assertRaises(ValueError):
                    scan_csv(self.path, "M5", expected_symbol="EURUSD")
        self.write(HEADER + ROW)
        with self.assertRaises(ValueError):
            scan_csv(self.path, "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
