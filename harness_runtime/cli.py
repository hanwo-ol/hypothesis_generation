from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .artifacts import ArtifactStore
from .audit import validate_completed_run
from .config import validate_harness_config
from .errors import HarnessError
from .pipeline import PipelineRequest, SyntheticPipeline
from .sandbox import execute_reviewed_python
from .schemas import SchemaRegistry
from .state import StateMachine
from .transport import ingest_antigravity_output, resume_snapshot


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="harness-runtime")
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("synthetic-e2e")
    run.add_argument("--project-root", type=Path, default=Path.cwd())
    run.add_argument("--config", type=Path)
    run.add_argument("--raw-data", type=Path, required=True)
    run.add_argument("--literature", type=Path, required=True)
    run.add_argument("--target-column", default="condition")
    run.add_argument("--patient-column", default="subject_key")
    run.add_argument("--time-column", default="timestamp")
    run.add_argument("--partition-column", default="synthetic_partition")
    run.add_argument("--sampling-rate", type=float, default=20.0)
    run.add_argument("--target-disease")
    run.add_argument("--run-id")
    run.add_argument("--seed", type=int, default=42)

    config = subparsers.add_parser("validate-config")
    config.add_argument("--config", type=Path)
    config.add_argument("--target-disease")

    for name in ("validate-run", "show-state", "resume"):
        command = subparsers.add_parser(name)
        command.add_argument("--project-root", type=Path, default=Path.cwd())
        command.add_argument("--run-id", required=True)

    ingest = subparsers.add_parser("ingest-proposal")
    ingest.add_argument("--project-root", type=Path, default=Path.cwd())
    ingest.add_argument("--run-id", required=True)
    ingest.add_argument("--input", type=Path, required=True)
    ingest.add_argument("--expected-message-type")

    failure = subparsers.add_parser("record-failure")
    failure.add_argument("--project-root", type=Path, default=Path.cwd())
    failure.add_argument("--run-id", required=True)
    failure.add_argument("--counter", choices=("code_review", "performance", "critic"), required=True)
    failure.add_argument("--reason", required=True)
    failure.add_argument("--checkpoint", required=True)

    reset = subparsers.add_parser("reset-retry")
    reset.add_argument("--project-root", type=Path, default=Path.cwd())
    reset.add_argument("--run-id", required=True)
    reset.add_argument("--counter", choices=("code_review", "performance", "critic"), required=True)
    reset.add_argument("--human-approved", action="store_true")

    execute = subparsers.add_parser("execute-reviewed")
    execute.add_argument("--project-root", type=Path, default=Path.cwd())
    execute.add_argument("--run-id", required=True)
    execute.add_argument("--code", required=True)
    execute.add_argument("--python-executable", type=Path)
    execute.add_argument("--timeout", type=int, default=600)
    return parser


def _print(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False))


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    repository_root = arguments.repository_root.resolve()
    try:
        if arguments.command == "validate-config":
            config_path = (arguments.config or repository_root / ".agents" / "config" / "harness_config.yaml").resolve()
            config = validate_harness_config(config_path, arguments.target_disease)
            _print({"status": "valid", "target_disease": config["study"]["target_disease"], "schema_version": config["orchestration"]["schema_version"]})
            return 0
        if arguments.command == "synthetic-e2e":
            config_path = (arguments.config or repository_root / ".agents" / "config" / "harness_config.yaml").resolve()
            config = validate_harness_config(config_path, arguments.target_disease)
            request = PipelineRequest(
                raw_data_path=arguments.raw_data,
                literature_path=arguments.literature,
                target_column=arguments.target_column,
                patient_id_column=arguments.patient_column,
                time_column=arguments.time_column,
                partition_column=arguments.partition_column,
                sampling_rate_hz=arguments.sampling_rate,
                target_disease=config["study"]["target_disease"],
                run_id=arguments.run_id,
                random_seed=arguments.seed,
            )
            _print(SyntheticPipeline(repository_root, arguments.project_root, request).run())
            return 0
        schemas = SchemaRegistry(repository_root)
        store = ArtifactStore(arguments.project_root, arguments.run_id, schemas)
        if arguments.command == "validate-run":
            _print(validate_completed_run(repository_root, arguments.project_root, arguments.run_id))
        elif arguments.command == "show-state":
            _print(store.load_state())
        elif arguments.command == "resume":
            snapshot = resume_snapshot(store)
            schemas.validate("resume_context.schema.json", snapshot)
            _print(snapshot)
        elif arguments.command == "ingest-proposal":
            path = ingest_antigravity_output(store, schemas, arguments.input.read_bytes(), arguments.expected_message_type)
            _print({"status": "accepted", "proposal_path": path.relative_to(store.run_root).as_posix()})
        elif arguments.command == "record-failure":
            _print(StateMachine(store).record_failure(arguments.counter, arguments.reason, arguments.checkpoint))
        elif arguments.command == "reset-retry":
            _print(StateMachine(store).reset_retry(arguments.counter, human_approved=arguments.human_approved))
        elif arguments.command == "execute-reviewed":
            _print(execute_reviewed_python(store, arguments.code, python_executable=arguments.python_executable, timeout_seconds=arguments.timeout))
        else:
            return 2
        return 0
    except (HarnessError, OSError, ValueError) as error:
        _print({"status": "rejected", "error_type": type(error).__name__, "message": str(error)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
