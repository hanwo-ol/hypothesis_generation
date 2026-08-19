from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from harness_runtime.cli import main


ROOT = Path(__file__).resolve().parents[1]


class SessionContractTests(unittest.TestCase):
    def test_template_uses_new_session_and_explicit_runtime_resume(self) -> None:
        manifest = json.loads((ROOT / "TEMPLATE_MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["entry"]["session"], "agy")
        self.assertEqual(manifest["entry"]["runtime_resume"], "python -m harness_runtime resume --run-id <run_id>")
        self.assertNotIn("resume", manifest["entry"])

    def test_operational_docs_do_not_require_conversation_continue(self) -> None:
        documents = [
            ROOT / "AGENTS.md", ROOT / "README.md", ROOT / ".agents/docs/bootstrap.md",
            ROOT / ".agents/docs/retry_lifecycle.md", ROOT / ".agents/docs/runtime_enforcement.md",
            ROOT / ".agents/docs/system_architecture.md", ROOT / ".agents/tests/README.md",
        ]
        for document in documents:
            self.assertNotIn("agy -c", document.read_text(encoding="utf-8"), document.as_posix())

    def test_unknown_run_resume_returns_raw_json_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            exit_code = main(["--repository-root", str(ROOT), "resume", "--project-root", directory, "--run-id", "run_20260819T030000Z_deadbeef"])
        self.assertEqual(exit_code, 2)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["status"], "rejected")
        self.assertEqual(payload["error_type"], "ArtifactError")


if __name__ == "__main__":
    unittest.main()
