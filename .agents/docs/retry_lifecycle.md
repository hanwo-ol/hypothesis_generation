# Retry Counter Lifecycle

## Ownership

Main Orchestrator는 counter 변경을 요청하고 하위 에이전트는 성공, 반려 또는 회귀 결과만 반환한다. 실제 retry counter 변경과 atomic state 기록은 `harness_runtime`만 수행한다.

## Counters

- `retry_counters.code_review`
- `retry_counters.performance`
- `retry_counters.critic`

세 값은 `run_state.schema.json`에 저장한다.

## Initialization

- 새 `run_id`의 run state를 만들 때 세 counter를 0으로 한 번만 초기화한다.
- 코드 수정, 새 feature 생성, reverse handoff 또는 새 Antigravity 대화 세션 시작 시 초기화하지 않는다.

## Increment and limit semantics

`max_retry_*`는 초기 시도를 포함한 최대 실패·반려 횟수다.

1. 실패 또는 반려 결과를 받는다.
2. 해당 counter를 1 증가시킨다.
3. decision log와 run state를 같은 iteration으로 기록한다.
4. `counter >= max_retry`이면 `human_required(reason_code=retry_exhausted)`로 전환한다.
5. 한도 미만일 때만 reverse handoff를 전송한다.

예: `max_retry_code_review: 3`이면 세 번째 반려 직후 Human-in-the-Loop로 전환한다.

## Reset

- 새 `run_id`를 만들 때만 자동 reset한다.
- 사용자가 HITL에서 명시적으로 `reset_retry_counter`를 승인한 경우 해당 counter만 0으로 변경할 수 있다.
- 설정 한도 변경은 기존 counter를 변경하지 않는다.

## Resume

새 `agy` 세션에서 `python -m harness_runtime resume --run-id <run_id>`를 실행해 persisted counter와 current state를 복원한다. 대화 내용이나 conversation ID로 counter를 재구성하지 않는다.

## Atomicity

counter 증가, state 전이, decision log 기록 중 하나라도 실패하면 다음 agent를 호출하지 않고 `error_result`를 반환한다.
