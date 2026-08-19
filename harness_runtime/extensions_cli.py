from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .errors import HarnessError
from .literature import verify_evidence_file
from .models import apply_allowlisted_model
from .statistics import mann_whitney_two_sided


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harness-runtime-extensions")
    commands = parser.add_subparsers(dest="command", required=True)
    model = commands.add_parser("validate-model")
    model.add_argument("--model", type=Path, required=True)
    model.add_argument("--data", type=Path, required=True)
    statistics = commands.add_parser("mann-whitney")
    statistics.add_argument("--input", type=Path, required=True, help="JSON object with finite x and y arrays")
    literature = commands.add_parser("verify-literature")
    literature.add_argument("--input", type=Path, required=True)
    literature.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "validate-model":
            specification = json.loads(arguments.model.read_text(encoding="utf-8"))
            frame = pd.read_csv(arguments.data)
            score, prediction = apply_allowlisted_model(specification, frame)
            result = {"status": "valid", "model_type": specification["model_type"], "row_count": len(frame), "scores": score.tolist(), "predictions": prediction.tolist()}
        elif arguments.command == "mann-whitney":
            payload = json.loads(arguments.input.read_text(encoding="utf-8"))
            result = mann_whitney_two_sided(np.asarray(payload["x"], dtype=float), np.asarray(payload["y"], dtype=float))
            result["status"] = "valid"
        else:
            result = verify_evidence_file(arguments.input, arguments.output)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))
        return 0
    except (HarnessError, OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "rejected", "error_type": type(error).__name__, "message": str(error)}, ensure_ascii=False, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
