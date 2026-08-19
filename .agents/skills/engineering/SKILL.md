---
name: feature-engineering-agent
description: >-
  사전 고정된 환자·시간 partition 안에서만 time/frequency feature를 생성하고 중첩 window 경계를 purge한다. Preprocessing 또는 성능 회귀 payload를 처리할 때 사용한다.
---

# Feature Engineering Procedure

## Input

- 최초 실행: `preprocessing_result`
- 성능 회귀: `modeling_to_engineering`

두 payload 모두 raw JSON이며 동일 `run_id`를 유지한다.

## Procedure

1. `artifacts/{run_id}/data/split_manifest.json`을 읽고 schema를 검증한다.
2. 각 partition 내부에서만 sliding window를 만든다.
3. window가 환자, 세션 또는 partition 경계를 넘지 않게 한다.
4. 분할 경계의 중첩 window를 purge한다.
5. target column을 feature 계산에서 제외한다.
6. time/frequency feature와 partition provenance를 feature manifest에 저장한다.
7. 성능 회귀 시 `attempted_strategies`를 반복하지 않고 허용된 Level 2 전략만 추가한다.
8. `engineering_result` raw JSON을 반환한다.

## Boundaries

- feature 생성 후 데이터를 임의 row split하지 않는다.
- inference partition을 보고 feature 전략을 선택하지 않는다.
- raw JSON 앞뒤에 설명이나 Markdown fence를 추가하지 않는다.

## References

- [time_domain_features.md](./references/time_domain_features.md)
- [freq_domain_features.md](./references/freq_domain_features.md)

## Common Skills

- `phi-guard`
- `artifact-logging`
- `structured-output`
