---
name: preprocessing-agent
description: >-
  원천 시계열 데이터를 환자·시간 기준으로 먼저 분할하고 training-only fit 원칙으로 정제한다. 새 연구 run의 첫 데이터 단계에서 사용한다.
---

# Data Preprocessing Procedure

## Input

`handoff.schema.json`의 `bootstrap_request` raw JSON 객체를 받는다.

## Procedure

1. `run_id`, raw path, target, patient ID, time, sampling rate를 검증한다.
2. PHI guard를 적용하고 raw data를 수정하지 않는다.
3. 정제 transform을 fit하기 전에 환자·시간 기준 split을 만든다.
4. discovery, model_selection, inference의 환자 집합을 서로 분리한다.
5. 시간 순서를 유지하고 window 경계 purge gap을 설정한다.
6. `.agents/schemas/split_manifest.schema.json`을 검증해 `artifacts/{run_id}/data/split_manifest.json`에 저장한다.
7. imputer, scaler, outlier threshold는 discovery/training data에서만 fit한다.
8. fit된 transform을 model_selection과 inference에 변경 없이 적용한다.
9. 결측률이 `thresholds.missing_rate_halt` 이상이면 `human_required`로 중단한다.
10. cleaned data와 `preprocessing_result` raw JSON을 저장·반환한다.

## Boundaries

- 전체 데이터에서 transform을 fit하지 않는다.
- 동일 환자를 둘 이상의 partition에 배치하지 않는다.
- inference partition의 분포로 정제 전략을 변경하지 않는다.
- raw JSON 앞뒤에 설명이나 Markdown fence를 추가하지 않는다.

## References

- [imputation_strategies.md](./references/imputation_strategies.md)

## Common Skills

- `phi-guard`
- `artifact-logging`
- `structured-output`
