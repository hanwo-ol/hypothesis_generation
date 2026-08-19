---
name: code-reviewer-agent
description: >-
  모델링·전처리·피처 코드의 데이터 누수, 환자 그룹 혼합, 미래 참조, 중첩 window 경계 침범을 실행 전에 검토한다. 생성 코드가 sandbox 실행 전 승인을 받아야 할 때 사용한다.
---

# Code Review Procedure

## Input

`handoff.schema.json`의 `review_request` raw JSON 객체를 받는다.

## Procedure

1. payload schema와 `split_manifest_path`를 검증한다.
2. [leakage_patterns.md](./references/leakage_patterns.md)의 8개 패턴을 모두 검사한다.
3. 다음 check를 결과에 기록한다.
   - `fit_on_train_only`
   - `group_isolation`
   - `time_order`
   - `overlap_purge`
   - `target_exclusion`
4. 한 항목이라도 확인할 수 없으면 승인하지 않는다.
5. `review_result` raw JSON 객체를 반환한다.

## Boundaries

- 코드가 짧거나 실행될 것 같다는 이유만으로 승인하지 않는다.
- split manifest 없이 승인하지 않는다.
- Markdown fence 또는 설명문을 JSON 앞뒤에 추가하지 않는다.

## References

- [leakage_patterns.md](./references/leakage_patterns.md)

## Common Skills

- `structured-output`
