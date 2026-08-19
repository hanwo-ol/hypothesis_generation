---
name: artifact-logging
description: >-
  run별 코드, 입력, 상태, 결정, 모델, 보고서와 SHA-256 manifest를 append-only 방식으로 보존한다. 모든 상태 전이와 artifact 생성 시 사용한다.
---

# Artifact Logging Procedure

## Paths

- state: `artifacts/{run_id}/state/run_state.json`
- decision log: `artifacts/{run_id}/decision_log.jsonl`
- data: `artifacts/{run_id}/data/`
- code: `artifacts/{run_id}/code/`
- model: `artifacts/{run_id}/models/`
- report: `artifacts/{run_id}/reports/`
- manifest: `artifacts/{run_id}/manifest.sha256`

## Procedure

1. 저장 전 PHI guard를 통과한다.
2. code, prompt, config snapshot, seed, schema version, state, output을 run 경로에 저장한다.
3. decision event를 `auxiliary.schema.json`으로 검증한 뒤 JSONL 한 줄로 append한다.
4. artifact별 SHA-256을 계산해 manifest에 기록한다.
5. 기존 content artifact는 덮어쓰지 않는다. 변경본은 새 이름 또는 content hash 경로로 저장한다.
6. run state 갱신은 임시 파일 검증 후 atomic replace하고 이전 state hash를 decision log에 연결한다.
