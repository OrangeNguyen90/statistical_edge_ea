"""Temporary artificial CSVs test audit mechanics, never market evidence."""
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from ict_statistical_edge.data import sha256_file
from ict_statistical_edge.entry_audit import audit
from test_entry import fixture

spec = importlib.util.spec_from_file_location("verify_entry_audit", Path(__file__).resolve().parents[1]/"scripts/verify_entry_audit.py")
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class EntryAuditTests(unittest.TestCase):
    def sources(self, folder):
        metadata={"symbol":"EURUSD","server":"Exness-MT5Trial6","timeframes":{}}
        for tf,bars in fixture()[0].items():
            path=folder/f"EURUSD_{tf}.csv"
            with path.open("w",newline="",encoding="utf-8") as stream:
                writer=csv.writer(stream)
                writer.writerow(("timestamp","open","high","low","close","tick_volume","spread_points"))
                for b in bars:
                    writer.writerow((b.time.isoformat(),b.open,b.high,b.low,b.close,b.tick_volume,b.spread_points))
            metadata["timeframes"][tf]={"sha256":sha256_file(path)}
        (folder/"EURUSD_source.json").write_text(json.dumps(metadata),encoding="utf-8")

    def test_audit_partitions_all_sampled_decisions_without_quotes_or_predictions(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            self.sources(folder)
            output=folder/"report.json"
            summary=audit(folder,output)
            report=json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(summary["observations"],21)
            self.assertEqual(sum(summary["reasons"].values()),21)
            self.assertEqual(len(report["cases"]),21)
            self.assertEqual(len(report["sources"]),5)
            self.assertTrue(report["protocol_sha256"])
            self.assertTrue(all(row["candidate"] is None and not row["execution_allowed"] for row in report["cases"]))
            self.assertEqual(report["market_training"],"NOT RUN")
            self.assertEqual(report["quotes"],"UNAVAILABLE")

    def test_existing_output_not_touched_even_when_input_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/"report.json"
            output.write_bytes(b"preserved")
            with self.assertRaisesRegex(ValueError,"output exists"):
                audit(Path(directory)/"missing",output)
            self.assertEqual(output.read_bytes(),b"preserved")

    def test_tampered_source_and_wrong_broker_fail_before_output(self):
        for mode in ("source","broker"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as directory:
                folder=Path(directory)
                self.sources(folder)
                output=folder/"report.json"
                if mode=="source":
                    with (folder/"EURUSD_M5.csv").open("a") as stream:
                        stream.write("tampered\n")
                else:
                    path=folder/"EURUSD_source.json"
                    meta=json.loads(path.read_text())
                    meta["server"]="other"
                    path.write_text(json.dumps(meta))
                with self.assertRaisesRegex(ValueError,"source"):
                    audit(folder,output)
                self.assertFalse(output.exists())

    def test_saved_audit_replay_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            self.sources(folder)
            output=folder/"report.json"
            audit(folder,output)
            self.assertEqual(verifier.verify(output,folder)["status"],"MATCH")
            original=json.loads(output.read_text(encoding="utf-8"))
            for mode in ("count","hash","case","execution"):
                report=json.loads(json.dumps(original))
                if mode=="count":
                    report["observations"]+=1
                elif mode=="hash":
                    report["code_sha256"]["entry.py"]="a"*64
                elif mode=="case":
                    report["cases"][0]["signal_time"]="2024-01-01T00:00:00+00:00"
                else:
                    report["cases"][0]["execution_allowed"]=True
                output.write_text(json.dumps(report),encoding="utf-8")
                with self.subTest(mode=mode),self.assertRaises(ValueError):
                    verifier.verify(output,folder)


if __name__ == "__main__":
    unittest.main()
