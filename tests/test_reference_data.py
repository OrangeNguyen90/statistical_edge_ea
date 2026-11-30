"""Tiny artificial ECB-format XML fixtures verify software only."""

from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ict_statistical_edge.data import sha256_file
from ict_statistical_edge.reference_data import (
    ECB_URL, acquire_ecb_snapshot, asof_reference, iter_ecb_usd,
)

XML = b'''<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01"
 xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube>
 <Cube time="2025-01-03"><Cube currency="USD" rate="1.03"/><Cube currency="JPY" rate="160"/></Cube>
 <Cube time="2025-01-02"><Cube currency="USD" rate="1.02"/></Cube>
</Cube></gesmes:Envelope>'''
NOW = datetime(2025, 1, 4, 12, tzinfo=timezone.utc)


class Response(io.BytesIO):
    status = 200
    headers = {"Content-Type": "text/xml"}
    def geturl(self):
        return ECB_URL


class ReferenceDataTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.raw = self.root / "artificial.xml"
        self.raw.write_bytes(XML)
        self.snapshot = self.root / "snapshot"

    def acquire(self, *, local=False):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2025, 1, 4, 12, tzinfo=timezone.utc)
        with patch("ict_statistical_edge.reference_data.datetime", Clock):
            if local:
                return acquire_ecb_snapshot(self.snapshot, raw_file=self.raw)
            with patch("ict_statistical_edge.reference_data.urlopen", return_value=Response(XML)) as request:
                manifest = acquire_ecb_snapshot(self.snapshot)
                self.assertEqual(request.call_args.args[0].full_url, ECB_URL)
                return manifest

    def test_real_asof_boundary_uses_retrieval_not_observation_date(self):
        manifest = self.acquire()
        self.assertEqual(manifest["rows"], 2)
        self.assertIsNone(asof_reference(self.snapshot, NOW - timedelta(microseconds=1)))
        observation = asof_reference(self.snapshot, NOW)
        self.assertEqual(observation.usd_per_eur, 1.03)
        self.assertEqual(observation.available_at_utc, NOW)
        self.assertIsNone(asof_reference(self.snapshot, NOW + timedelta(days=8)))
        with self.assertRaises(ValueError):
            asof_reference(self.snapshot, NOW.replace(tzinfo=None))

    def test_local_import_cannot_backdate_feature_availability(self):
        manifest = self.acquire(local=True)
        self.assertIsNone(manifest["resolved_url"])
        self.assertEqual(manifest["available_at_utc"], NOW.isoformat())
        self.assertIsNone(asof_reference(self.snapshot, NOW - timedelta(days=1)))

    def test_hash_tampering_and_forged_row_availability_are_rejected(self):
        self.acquire()
        normalized = self.snapshot / "ecb-usd.csv"
        normalized.write_text(normalized.read_text().replace("12:00:00", "11:00:00"))
        with self.assertRaisesRegex(ValueError, "hash-mismatched"):
            asof_reference(self.snapshot, NOW)
        path = self.snapshot / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["normalized_sha256"] = sha256_file(normalized)
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "availability"):
            asof_reference(self.snapshot, NOW)

    def test_missing_snapshot_invalid_xml_and_incomplete_or_unordered_days(self):
        with self.assertRaises(FileNotFoundError):
            asof_reference(self.snapshot, NOW)
        invalid = [b"<wrong/>", b"not xml", XML.replace(b'1.03', b'NaN'),
                   XML.replace(b'2025-01-02', b'2025-01-03'),
                   XML.replace(b'2025-01-03', b'2026-01-03'),
                   XML.replace(b'currency="USD" rate="1.03"', b'currency="CAD" rate="1.03"'),
                   XML.replace(b'currency="JPY" rate="160"', b'currency="USD" rate="1.04"')]
        for value in invalid:
            with self.subTest(value=value):
                self.raw.write_bytes(value)
                with self.assertRaises(ValueError):
                    list(iter_ecb_usd(self.raw, NOW))

    def test_no_overwrite_and_network_failure_never_publishes_manifest(self):
        self.acquire()
        with self.assertRaises(FileExistsError):
            acquire_ecb_snapshot(self.snapshot)
        failed = self.root / "failed"
        with patch("ict_statistical_edge.reference_data.urlopen", side_effect=OSError("offline")):
            with self.assertRaises(OSError):
                acquire_ecb_snapshot(failed)
        self.assertFalse((failed / "manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
