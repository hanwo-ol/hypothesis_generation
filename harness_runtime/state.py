from __future__ import annotations

from copy import deepcopy
from typing import Any

from .artifacts import ArtifactStore
from .errors import TransitionError
from .util import utc_now


ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "bootstrap": {"preprocessing", "human_in_the_loop", "halted"},
    "preprocessing": {"engineering", "human_in_the_loop", "halted"},
    "engineering": {"modeling", "human_in_the_loop", "halted"},
    "modeling": {"review", "engineering", "human_in_the_loop", "halted"},
    "review": {"execution", "modeling", "human_in_the_loop", "halted"},
    "execution": {"critic", "engineering", "human_in_the_loop", "halted"},
    "critic": {"writer", "modeling", "human_in_the_loop", "halted"},
    "writer": {"completed", "human_in_the_loop", "halted"},
    "human_in_the_loop": {"bootstrap", "preprocessing", "modeling", "halted"},
    "completed": set(),
    "halted": set(),
}

REQUIRED_RECEIPT_FOR_TARGET = {
    "preprocessing": "bootstrap", "engineering": "preprocessing", "modeling": "engineering",
    "execution": "review", "critic": "execution", "writer": "critic", "completed": "writer",
}


def initial_state(run_id: str, raw_data_path: str, target_column: str, patient_id_column: str, time_column: str, max_retries: dict[str, int] | None = None) -> dict[str, Any]:
    now = utc_now()
    return {
        "schema_version": "1.0.0", "run_id": run_id, "status": "running", "current_state": "bootstrap",
        "created_at": now, "updated_at": now,
        "retry_counters": {"code_review": 0, "performance": 0, "critic": 0},
        "max_retries": max_retries or {"code_review": 3, "performance": 2, "critic": 3},
        "artifact_root": f"artifacts/{run_id}", "last_message_type": "bootstrap_request",
        "last_checkpoint": None, "human_reason": None,
        "data_provenance": {"raw_data_path": raw_data_path, "target_column": target_column, "patient_id_column": patient_id_column, "time_column": time_column, "split_manifest_path": None},
    }


class StateMachine:
    def __init__(self, store: ArtifactStore):
        self.store = store

    def _decision(self, loop_id: str, iteration: int, decision: str, reason: str, timestamp: str, source: str = "harness_runtime") -> None:
        self.store.append_decision({
            "schema_version": "1.0.0", "message_type": "decision_log_event", "run_id": self.store.run_id,
            "loop_id": loop_id, "iteration": iteration, "source_agent": source, "decision": decision,
            "reason": reason, "timestamp": timestamp,
        })

    def transition(self, target: str, message_type: str, receipt_stage: str | None = None) -> dict[str, Any]:
        state = self.store.load_state()
        current = state["current_state"]
        if target not in ALLOWED_TRANSITIONS.get(current, set()):
            raise TransitionError(f"Transition not allowed: {current} -> {target}")
        required = receipt_stage or REQUIRED_RECEIPT_FOR_TARGET.get(target)
        if required:
            self.store.require_validated_receipt(required)
        updated = deepcopy(state)
        updated["current_state"] = target
        updated["status"] = "completed" if target == "completed" else "halted" if target == "halted" else "human_required" if target == "human_in_the_loop" else "running"
        updated["updated_at"] = utc_now()
        updated["last_message_type"] = message_type
        if target == "engineering":
            updated["data_provenance"]["split_manifest_path"] = f"artifacts/{self.store.run_id}/data/split_manifest.json"
        self.store.write_state(updated)
        return updated

    def record_failure(self, counter: str, reason: str, checkpoint: str) -> dict[str, Any]:
        state = self.store.load_state()
        if counter not in state["retry_counters"]:
            raise TransitionError(f"Unknown retry counter: {counter}")
        if state["status"] in {"completed", "halted", "human_required"}:
            raise TransitionError(f"Cannot record retry while run status is {state['status']}")
        updated = deepcopy(state)
        updated["retry_counters"][counter] += 1
        updated["updated_at"] = utc_now()
        updated["last_checkpoint"] = checkpoint
        updated["last_message_type"] = "retry_recorded"
        exhausted = updated["retry_counters"][counter] >= updated["max_retries"][counter]
        if exhausted:
            updated["status"] = "human_required"
            updated["current_state"] = "human_in_the_loop"
            updated["human_reason"] = f"retry_exhausted:{counter}:{reason}"
            updated["last_message_type"] = "human_required"
        self.store.write_state(updated)
        self._decision(counter, updated["retry_counters"][counter], "human_required" if exhausted else "rejected", reason, updated["updated_at"])
        return updated

    def reset_retry(self, counter: str, *, human_approved: bool) -> dict[str, Any]:
        if not human_approved:
            raise TransitionError("Retry counter reset requires explicit human approval")
        state = self.store.load_state()
        if state["status"] != "human_required" or state["current_state"] != "human_in_the_loop":
            raise TransitionError("Retry counter reset is only allowed at a HITL checkpoint")
        if counter not in state["retry_counters"]:
            raise TransitionError(f"Unknown retry counter: {counter}")
        updated = deepcopy(state)
        updated["retry_counters"][counter] = 0
        updated["updated_at"] = utc_now()
        updated["human_reason"] = None
        updated["last_message_type"] = "retry_counter_reset"
        self.store.write_state(updated)
        self._decision(counter, 0, "accepted", "Explicit human approval reset the retry counter.", updated["updated_at"], "human")
        return updated
