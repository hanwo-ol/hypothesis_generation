from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from .artifacts import ArtifactStore
from .errors import ContractError
from .transport import parse_raw_json
from .util import canonical_json_bytes, sha256_file, utc_now


_AUDIT_WRAPPER = r'''
import os, runpy, sys
allowed = [os.path.realpath(p) for p in sys.argv[2:]]
def inside(path):
    value = os.path.realpath(os.fspath(path))
    return any(value == root or value.startswith(root + os.sep) for root in allowed)
def audit(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in {"os.system", "os.posix_spawn", "ctypes.dlopen"}:
        raise PermissionError("sandbox denied event: " + event)
    if event == "open" and args:
        mode = args[1] if len(args) > 1 else "r"
        flags = args[2] if len(args) > 2 else 0
        writing = isinstance(mode, str) and any(ch in mode for ch in "wax+")
        writing = writing or isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        if writing and not inside(args[0]):
            raise PermissionError("sandbox write escaped allowed roots")
sys.addaudithook(audit)
runpy.run_path(sys.argv[1], run_name="__main__")
'''


def execute_reviewed_python(
    store: ArtifactStore,
    code_relative: str,
    *,
    python_executable: Path | None = None,
    timeout_seconds: int = 600,
    max_output_bytes: int = 1_000_000,
) -> dict[str, Any]:
    if timeout_seconds < 1 or timeout_seconds > 600:
        raise ContractError("Sandbox timeout must be between 1 and 600 seconds")
    if max_output_bytes < 1 or max_output_bytes > 10_000_000:
        raise ContractError("Sandbox output limit is outside the allowlist")
    code_path = store.path(code_relative)
    code_root = store.path("code")
    if not code_path.is_file() or code_root not in code_path.parents or code_path.suffix != ".py":
        raise ContractError("Sandbox code must be an existing .py artifact under the run code directory")
    review_path = store.require_validated_receipt("review")
    review = json.loads(review_path.read_text(encoding="utf-8"))
    code_hash = sha256_file(code_path)
    if review.get("code_sha256") != code_hash:
        raise ContractError("Reviewed code hash does not match sandbox input")
    executable = (python_executable or Path(sys.executable)).resolve()
    if not executable.is_file():
        raise ContractError(f"Python executable does not exist: {executable}")
    scratch = store.path(f"sandbox/{code_hash[:12]}")
    scratch.mkdir(parents=True, exist_ok=False)
    env = {
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TEMP": str(scratch),
        "TMP": str(scratch),
    }
    if os.name == "nt" and os.environ.get("SYSTEMROOT"):
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    command = [str(executable), "-I", "-B", "-c", _AUDIT_WRAPPER, str(code_path), str(store.run_root), str(scratch)]
    started_at = utc_now()
    try:
        completed = subprocess.run(
            command,
            cwd=scratch,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ContractError(f"Sandbox execution exceeded {timeout_seconds} seconds") from error
    if len(completed.stdout) > max_output_bytes or len(completed.stderr) > max_output_bytes:
        raise ContractError("Sandbox output exceeded the configured byte limit")
    if completed.returncode != 0:
        diagnostic = completed.stderr.decode("utf-8", errors="replace")[-2000:]
        raise ContractError(f"Sandbox execution failed with exit code {completed.returncode}: {diagnostic}")
    payload = parse_raw_json(completed.stdout)
    result = {
        "schema_version": "1.0.0",
        "status": "validated",
        "started_at": started_at,
        "finished_at": utc_now(),
        "code_sha256": code_hash,
        "python_executable": str(executable),
        "isolation": {
            "isolated_mode": True,
            "shell": False,
            "stdin_disabled": True,
            "network_audit_denied": True,
            "write_audit_restricted": True,
            "timeout_seconds": timeout_seconds,
            "max_output_bytes": max_output_bytes,
        },
        "structured_output": payload,
    }
    store.write_bytes_once(f"sandbox/{code_hash[:12]}_result.json", canonical_json_bytes(result))
    return result
