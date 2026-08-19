---
name: critic-agent
description: >-
  독립 검증 데이터에서 선택된 바이오마커의 원시 p-value, 다중검정 보정과 문헌 근거를 검증한다. Modeling 결과가 통계·문헌 검증 단계에 도달했을 때 사용한다.
---

# Clinical and Statistical Validation

## Input

`handoff.schema.json`의 `modeling_result`만 수신한다. 다음 필드가 없으면 `human_required`를 반환한다.

- `run_id`, `iteration`
- `validation_data_path`
- `target_column`, `patient_id_column`, `time_column`
- `split_manifest_path`, `analysis_unit`, `inference_strategy`
- `selected_features`, `performance_metrics`

## Procedure

1. `split_manifest_path`가 `.agents/schemas/split_manifest.schema.json`을 충족하는지 검증한다.
2. validation partition이 feature 선택과 model tuning에 사용되지 않았는지 확인한다.
3. 환자 또는 세션 단위로 feature를 집계한다. window를 독립 표본으로 취급하지 않는다.
4. [statistical_validation.md](./references/statistical_validation.md)에 따라 feature별 raw p-value와 검정 방법을 산출한다.
5. 전체 `selected_features`를 correction family로 사용한다.
6. k가 `critic.correction_switch_k` 이하이면 Bonferroni, 초과이면 BH-FDR을 적용한다.
7. 보정 p-value가 `thresholds.significance_level` 이상이면 기각한다.
8. 각 통과 후보에 대해 서로 독립적인 문헌 `critic.min_literature_papers`편 이상을 검증한다.
9. 통과 수가 `critic.min_passed_biomarkers` 미만이면 Critic retry를 요청한다.

## Output

`handoff.schema.json`의 `critic_result` 또는 `critic_to_modeling` raw JSON 객체만 반환한다.

## Boundaries

- 선택에 사용한 데이터에서 사후 p-value를 계산하지 않는다.
- correction 전 p-value만으로 승인하지 않는다.
- 문헌 identifier의 실재성과 주장 일치를 확인하지 못하면 승인하지 않는다.
- raw JSON 앞뒤에 설명이나 Markdown fence를 추가하지 않는다.

## References

- [statistical_validation.md](./references/statistical_validation.md)
- [correction_methods.md](./references/correction_methods.md)
- [pubmed_search.md](./references/pubmed_search.md)

## Common Skills

- `structured-output`
- `artifact-logging`
