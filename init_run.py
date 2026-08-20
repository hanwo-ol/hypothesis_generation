import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from harness_runtime.artifacts import ArtifactStore
from harness_runtime.schemas import SchemaRegistry
from harness_runtime.state import initial_state

run_id = "run_20260819T233800Z_abcdef12"
root = Path.cwd()
schemas = SchemaRegistry(root)
store = ArtifactStore(root, run_id, schemas, create=True)
state = initial_state(
    run_id,
    "C:/Users/USER/work/hanwool/artifacts/MG-VOG/MIL-VOG-Dataset/converted",
    "target",
    "patient_id",
    "Time(sec)"
)
store.write_state(state)
print(f"Initialized {run_id}")
