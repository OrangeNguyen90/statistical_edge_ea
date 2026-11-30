"""Fail-closed command checks; no broker/market fixtures or fitting."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ict_statistical_edge.source_qualification import main


class SourceQualificationTests(unittest.TestCase):
    def test_output_collision_prevents_any_source_read(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "existing.json"
            output.write_text("preserve this result")
            with patch("ict_statistical_edge.source_qualification.qualify") as qualify:
                with self.assertRaises(SystemExit):
                    main(["--snapshot", root, "--broker-dir", root, "--output", str(output)])
                qualify.assert_not_called()
            self.assertEqual(output.read_text(), "preserve this result")


if __name__ == "__main__":
    unittest.main()
