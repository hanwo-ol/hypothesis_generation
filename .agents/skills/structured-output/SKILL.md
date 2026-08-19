---
name: structured-output
description: >-
  에이전트 간 payload를 versioned JSON Schema로 검증하고 Markdown 없이 raw JSON 객체로 전달한다. 모든 forward, reverse, memory, error, HITL handoff에서 사용한다.
---

# Structured Output Procedure

## Procedure

1. 메시지 목적에 맞는 schema를 선택한다.
   - 주 파이프라인: `.agents/schemas/handoff.schema.json`
   - run state: `.agents/schemas/run_state.schema.json`
   - split manifest: `.agents/schemas/split_manifest.schema.json`
   - stage receipt: `.agents/schemas/stage_receipt.schema.json`
   - memory/decision log: `.agents/schemas/auxiliary.schema.json`
   - missing-input CLI result: `.agents/schemas/human_required.schema.json`
2. required field, type, enum, range, `additionalProperties`를 검증한다.
3. JSON 표준이 허용하지 않는 NaN, Infinity, comment는 validation error로 처리한다.
4. 내부 handoff는 raw JSON 객체 하나만 반환한다.
5. schema validation 실패 시 다음 agent를 호출하지 않고 `human_required(reason_code=schema_invalid)`를 반환한다.

## Transport rules

- 내부 handoff에 Markdown code fence, 설명, 머리말, 꼬리말을 추가하지 않는다.
- 사람이 읽는 Markdown 보고서는 별도 artifact로 저장한다.
- Antigravity print mode에서는 `--output-format json --json-schema <narrow-schema-path>`를 사용한다. 누락 입력 bootstrap에는 `human_required.schema.json`을 사용한다.
- print mode의 기계 payload는 최상위 `structured_output` 필드다. `response` 문자열은 진단·표시용이며 기계 파서가 소비하지 않는다.
- `structured_output`이 없거나 schema validation에 실패하면 성공 handoff로 간주하지 않는다.


