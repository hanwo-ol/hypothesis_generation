# I/O Schemas and Communication Protocol

에이전트 간 데이터 계약의 단일 기계 가독형 원본은 다음 파일이다.

- `.agents/schemas/handoff.schema.json`
- `.agents/schemas/run_state.schema.json`
- `.agents/schemas/split_manifest.schema.json`
- `.agents/schemas/auxiliary.schema.json`
- `.agents/schemas/human_required.schema.json` (누락 입력 CLI acceptance 전용)

이 문서는 계약의 운용 규칙을 설명한다. 필드 정의가 충돌하면 versioned JSON Schema가 우선한다.

## Raw JSON transport

- agent-to-agent payload는 raw JSON 객체 하나만 전달한다.
- Markdown code fence, 주석, 머리말, 꼬리말을 포함하지 않는다.
- `schema_version`, `message_type`, `run_id`, `iteration`은 모든 handoff의 공통 envelope다.
- schema validation 실패 시 다음 단계로 진행하지 않고 `human_required` 또는 `error_result`를 반환한다.

## Antigravity CLI transport envelope

- print mode에서는 `--output-format json --json-schema <narrow-schema-path>`를 사용한다. 누락 입력 bootstrap에는 `human_required.schema.json`을 사용한다.
- Antigravity가 출력하는 바깥 JSON은 CLI transport envelope다.
- 기계 소비자는 바깥 JSON의 `structured_output` 필드만 handoff payload로 사용한다.
- `response`는 사람이 볼 수 있는 진단 문자열이므로 파싱하거나 후속 agent에 전달하지 않는다.
- `structured_output` 누락은 계약 실패다.

## Forward flow

1. `bootstrap_request`: Main Orchestrator → Preprocessing
2. `preprocessing_result`: Preprocessing → Engineering
3. `engineering_result`: Engineering → Modeling
4. `review_request`: Modeling → Reviewer
5. `review_result`: Reviewer → Modeling
6. `modeling_result`: Modeling → Critic
7. `critic_result`: Critic → Writer
8. `writer_result`: Writer → Main Orchestrator

## Reverse flow

- `modeling_to_engineering`: 성능 미달 시 Modeling → Engineering
- `critic_to_modeling`: 통계·문헌 검증 실패 시 Critic → Modeling

Reverse payload는 동일 `run_id`를 유지하며 이전 iteration, 데이터 경로, 이미 시도한 전략 또는 feature를 포함한다.

## Critic input requirements

`modeling_result`에는 다음 검증 입력이 필수다.

- 독립 `validation_data_path`
- `target_column`, `patient_id_column`, `time_column`
- `split_manifest_path`
- `analysis_unit`: `patient` 또는 `session`
- `inference_strategy`: `held_out_validation` 또는 `nested_sample_splitting`

## Result and error flow

- 필수 사용자 입력이 필요하면 `human_required`
- 복구 불가능한 실행 오류이면 `error_result`
- `human_required.allowed_actions`에 허용된 작업만 수행한다.

## Decision log

Decision log의 각 줄은 독립 raw JSON 객체인 JSONL이다. 각 줄은 최소한 `run_id`, `loop_id`, `iteration`, `source_agent`, `decision`, `reason`, `timestamp`를 포함한다.
