from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SourceRevisionTests(unittest.TestCase):
    def test_source_tree_matches_declared_revision(self) -> None:
        revision = json.loads((ROOT / "SOURCE_REVISION.json").read_text(encoding="utf-8"))
        excluded = tuple(revision["excluded_prefixes"])
        files = sorted(
            path for path in ROOT.rglob("*")
            if path.is_file()
            and path.suffix != ".pyc"
            and path.name != "SOURCE_REVISION.json"
            and not any(path.relative_to(ROOT).as_posix().startswith(prefix) for prefix in excluded)
        )
        records = "".join(
            hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.relative_to(ROOT).as_posix() + "\n"
            for path in files
        ).encode()
        self.assertEqual(len(files), revision["file_count"])
        self.assertEqual(hashlib.sha256(records).hexdigest(), revision["source_tree_sha256"])


if __name__ == "__main__":
    unittest.main()
