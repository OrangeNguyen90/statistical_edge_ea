"""Command safety checks; temporary metadata fixtures are not broker evidence."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ict_statistical_edge.conditional_experiment import main, run


class ConditionalCommandTests(unittest.TestCase):
    def test_existing_output_refused_before_data_read(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "existing.json"
            output.write_text("preserve me", encoding="utf-8")
            with patch("ict_statistical_edge.conditional_experiment.run") as mocked:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                    main(["--data-dir", folder, "--output", str(output)])
            self.assertEqual(raised.exception.code, 2)
            mocked.assert_not_called()
            self.assertEqual(output.read_text(encoding="utf-8"), "preserve me")

    def test_changed_source_hash_rejected_before_loading_or_training(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            metadata = {"symbol": "EURUSD", "server": "Exness-MT5Trial6",
                "symbol_specification": {"point": 0.00001}, "timeframes": {"M5": {"sha256": "wrong"}}}
            (directory / "EURUSD_source.json").write_text(json.dumps(metadata), encoding="utf-8")
            (directory / "EURUSD_M5.csv").write_text("unit fixture, no price data", encoding="utf-8")
            with patch("ict_statistical_edge.conditional_experiment.load_csv") as mocked:
                with self.assertRaisesRegex(ValueError, "source hash"):
                    run(directory)
                mocked.assert_not_called()

    def test_wrong_broker_or_symbol_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            (directory / "EURUSD_source.json").write_text(json.dumps({"symbol": "XAUUSD", "server": "other"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "frozen EURUSD broker"):
                run(directory)


if __name__ == "__main__":
    unittest.main()
