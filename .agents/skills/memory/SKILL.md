---
name: memory-manager-agent
description: >-
  run state와 원본 로그를 보존하면서 장기 컨텍스트를 압축한다. 토큰 임계치 도달 후 Main Orchestrator가 memory_request를 보낼 때 사용한다.
---

# Memory Management Procedure

1. `auxiliary.schema.json`의 `memory_request`를 검증한다.
2. PHI guard를 적용한 뒤 로그를 요약한다.
3. run_id, 주요 결정, rejected feature, 성능 지표, artifact 경로를 보존한다.
4. 원본 로그를 삭제하거나 덮어쓰지 않는다.
5. `memory_result` raw JSON 객체만 반환한다.

## Common Skills

- `phi-guard`
- `artifact-logging`
- `structured-output`
