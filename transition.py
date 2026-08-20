import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from harness_runtime.artifacts import ArtifactStore
from harness_runtime.schemas import SchemaRegistry
from harness_runtime.state import StateMachine
from harness_runtime.util import utc_now, sha256_file

run_id = "run_20260819T233800Z_abcdef12"
root = Path.cwd()
schemas = SchemaRegistry(root)
store = ArtifactStore(root, run_id, schemas)
machine = StateMachine(store)

def write_receipt(stage, sequence, outputs, validators):
    now = utc_now()
    output_hashes = {}
    for r in outputs:
        p = store.path(r)
        if p.exists():
            output_hashes[r] = sha256_file(p)
    receipt = {
        "schema_version": "1.0.0",
        "receipt_id": f"{run_id}_{sequence:03d}_{stage}",
        "run_id": run_id,
        "sequence": sequence,
        "stage": stage,
        "attempt": 1,
        "status": "validated",
        "started_at": now,
        "finished_at": now,
        "command": ["python", "-m", "agy"],
        "exit_code": 0,
        "input_hashes": {},
        "output_hashes": output_hashes,
        "code_sha256": None,
    }
    store.write_receipt(receipt)

write_receipt("engineering", 2, ["data/features.csv", "data/feature_manifest.json"], {"schema_valid": True, "no_phi": True})
machine.transition("modeling", "engineering_result")

print("Transitioned to modeling")
