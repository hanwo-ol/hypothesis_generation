# Bootstrap and Run Lifecycle

## Entry mode

- 새 템플릿 복제본의 첫 진입은 프로젝트 루트에서 `agy --new-project`를 사용한다.
- 이후 각 하네스 대화 세션은 동일 디렉터리에서 `agy`로 새로 시작한다.
- 대화 session ID를 연구 상태나 `run_id`로 사용하지 않는다.
- 작업 디렉터리가 프로젝트 루트와 다르면 중단한다.

## Provisional run_id

Main Orchestrator는 새 연구 시작 요청을 받으면 하위 에이전트 호출 전에 provisional `run_id`를 생성한다. 기본 형식은 `run_YYYYMMDDThhmmssZ_aaaaaaaa`이다.

- prefix, UTC timestamp format, suffix 길이는 `harness_config.yaml`의 `orchestration` 값을 사용한다.
- suffix는 소문자 16진수로 생성한다.
- 기본 허용 정규식은 `^run_[0-9]{8}T[0-9]{6}Z_[a-f0-9]{8}$`이다.
- 입력 누락 시 provisional `run_id`를 `human_required` correlation ID로 반환하되 artifact를 만들지 않는다.
- 같은 bootstrap 요청에서 입력이 보완되면 provisional 값을 그대로 사용한다.
- 새 연구 요청은 대화가 같아도 새 `run_id`를 만든다.

## Existing run resume

새 Antigravity 세션에서 기존 연구를 재개할 때는 새 `run_id`를 생성하지 않는다. 사용자가 지정한 ID로 다음 명령을 실행한다.

```powershell
python -m harness_runtime resume --run-id <run_id>
```

성공한 `resume_context`의 `run_id`, current state와 retry counter를 이후 모든 handoff에 사용한다. 존재하지 않는 run, schema-invalid state 또는 완료 manifest 불일치는 재개 실패다.

## Required initiation input

- `raw_data_path`: 존재하고 읽을 수 있는 원천 데이터
- `metadata.target_column`
- `metadata.patient_id_column`
- `metadata.time_column`
- `metadata.sampling_rate_hz`: 0보다 큰 수
- `study.target_disease`: 빈 문자열이 아님

필수값이 없으면 artifact를 쓰거나 하위 에이전트를 호출하지 않고 `human_required(reason_code=missing_input)`를 반환한다.

CLI print-mode acceptance에서는 `--output-format json --json-schema .agents/schemas/human_required.schema.json`을 사용한다. 최상위 `structured_output`이 없으면 실패다.

## State persistence and valid transition

입력 검증을 통과하면 Main Orchestrator가 전이를 요청하고 `harness_runtime`만 다음 쓰기와 상태 변경을 수행한다.

1. `artifacts/{run_id}/state/run_state.json`을 `current_state=bootstrap`으로 생성한다.
2. provenance와 설정 snapshot을 기록한다.
3. `current_state=preprocessing`으로 전환한다.
4. `bootstrap_request`를 Preprocessing에 전달한다.

모든 forward/reverse handoff와 decision log에 동일한 `run_id`를 포함한다.

## Contracts

- 유효 입력: `handoff.schema.json`의 `bootstrap_request`
- 내부 누락 입력: `handoff.schema.json`의 `human_required`
- CLI 누락 입력 검증: `human_required.schema.json`
- 영속 상태: `run_state.schema.json`
- 세션 독립 복구: `resume_context.schema.json`
