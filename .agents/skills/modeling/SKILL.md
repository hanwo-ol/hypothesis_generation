---
name: modeling-agent
description: >-
  고정된 환자·시간 split에서 누수 없는 교차검증, 코드 리뷰, 모델 선택과 Critic handoff를 수행한다. Engineering 결과를 모델링하거나 역방향 루프를 처리할 때 사용한다.
---

# Modeling and Selection Procedure

## Input

- 최초 모델링: `engineering_result`
- Critic 회귀: `critic_to_modeling`

## Procedure

1. run state, feature manifest, split manifest를 검증한다.
2. discovery partition에서 Group Time-Series CV를 수행한다.
3. 각 fold의 imputer, scaler, selector, model은 training fold에서만 fit한다.
4. 생성 코드를 `review_request`로 Reviewer에 제출한다.
5. 승인 전에는 코드를 실행하지 않는다.
6. 승인되면 discovery에서 학습하고 model_selection partition에서 AUC를 계산한다.
7. AUC가 임계치 미만이면 `modeling_to_engineering`을 반환한다.
8. 통과하면 inference partition을 수정 없이 Critic에 전달한다.
9. `modeling_result`에는 validation data, target, patient ID, time, split manifest, analysis unit, inference strategy를 포함한다.

## Boundaries

- inference partition으로 feature 또는 hyperparameter를 선택하지 않는다.
- 임의 row split을 사용하지 않는다.
- Reviewer 승인 전 실행하지 않는다.
- raw JSON 앞뒤에 설명이나 Markdown fence를 추가하지 않는다.

## References

- [cv_protocol.md](./references/cv_protocol.md)
- [feature_selection.md](./references/feature_selection.md)

## Common Skills

- `phi-guard`
- `artifact-logging`
- `structured-output`
