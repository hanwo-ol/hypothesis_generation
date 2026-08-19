from __future__ import annotations

import importlib.metadata
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_runtime_lock_matches_validated_environment(self) -> None:
        for line in (ROOT / "requirements-runtime.lock").read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            name, expected = line.split("==", 1)
            self.assertEqual(importlib.metadata.version(name), expected)

    def test_template_manifest_covers_runtime_controls(self) -> None:
        manifest = json.loads((ROOT / "TEMPLATE_MANIFEST.json").read_text(encoding="utf-8"))
        required = set(manifest["required"])
        self.assertIn(".python-version", required)
        self.assertIn("requirements-runtime.lock", required)
        self.assertIn("requirements-analysis.lock", required)
        self.assertIn("harness_runtime/**", required)
        self.assertIn("tests/**", required)


if __name__ == "__main__":
    unittest.main()
