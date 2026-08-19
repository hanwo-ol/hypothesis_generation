# Autonomous Research System - Global Rules

이 저장소는 Antigravity CLI가 실행하는 네이티브 연구 하네스 템플릿이다.

## Rule 1: 외부 API 및 프레임워크 배제 (Native Subagent First)

- 외부 LLM API SDK나 LangChain, AutoGen 같은 Python 에이전트 프레임워크를 사용하지 않는다.
- 에이전트 생성과 오케스트레이션은 Antigravity CLI의 네이티브 하위 에이전트 기능만 사용한다.

## CLI Entry Contract

- 새 복제본의 최초 진입은 프로젝트 루트에서 `agy --new-project`를 사용한다.
- 이후 각 하네스 대화 세션은 같은 프로젝트 루트에서 `agy`로 새로 시작한다.
- Antigravity conversation은 harness run state가 아니다. 대화 연속성 옵션을 run 복구 수단으로 사용하지 않는다.
- 기존 연구는 새 세션에서 `python -m harness_runtime resume --run-id <run_id>`로 명시적으로 복구한다.
- 작업 디렉터리가 프로젝트 루트와 다르면 중단한다.
- 자세한 사용법은 [README.md](README.md)를 따른다.

## Rule 2: Strict Role Separation

- 하위 에이전트는 지정된 역할만 수행한다.
- Reviewer는 논리적 비약, 실행 불가능성, 데이터 누수, 환자·시간 경계 위반을 독립적으로 지적한다.
- Main Orchestrator는 전이를 요청할 수만 있다. `harness_runtime`만 run state와 retry counter를 변경한다.

## Rule 3: Structured Communication

- 주 파이프라인 payload는 `.agents/schemas/handoff.schema.json`을 충족한다.
- run state는 `.agents/schemas/run_state.schema.json`을 충족한다.
- split manifest는 `.agents/schemas/split_manifest.schema.json`을 충족한다.
- stage receipt는 `.agents/schemas/stage_receipt.schema.json`을 충족한다.
- memory와 decision log는 `.agents/schemas/auxiliary.schema.json`을 충족한다.
- 내부 agent handoff는 Markdown 없는 raw JSON 객체 하나만 전달한다.
- CLI print mode에서는 `--json-schema` 결과의 `structured_output` 필드를 기계 payload로 사용하고 `response` 문자열은 파싱하지 않는다.
- 누락 입력 bootstrap의 CLI 검증에는 `.agents/schemas/human_required.schema.json`을 사용한다.

## Rule 4: Human-in-the-Loop

- 필수 입력 누락, schema 오류, PHI 검증 실패, retry 한도 도달, 실행 실패 시 `human_required`로 전환한다.
- 사용자가 승인한 action만 수행하고 영속 run이면 state에 기록한다.
- 최종 결과를 보고한 뒤 사용자의 피드백을 요청한다.

## Rule 5: Efficiency

- 1회의 생성-비판-개선 사이클을 기본으로 한다.
- 설정된 retry 한도 또는 사용자의 명시적 요청 범위에서만 추가 루프를 수행한다.

## Rule 6: Grounded and Dry Output

- 데이터, 통계 결과, 검증된 문헌 근거가 없는 주장을 하지 않는다.
- 근거가 없으면 `근거 부족으로 판단 보류`, 불확실하면 `확인 필요` 또는 `데이터 부족`으로 표시한다.
- 과장, 장식, 이모지를 사용하지 않는다.

## Bootstrap and Orchestration

1. 새 연구 요청을 받으면 [.agents/docs/bootstrap.md](.agents/docs/bootstrap.md)를 수행한다.
2. Main Orchestrator가 provisional `run_id`를 생성한다.
3. 필수 입력 누락 시 artifact나 subagent 호출 없이 `human_required`를 반환한다.
4. 유효 입력이면 runtime에 bootstrap 전이를 요청하고 Preprocessing부터 호출한다.
5. 모든 handoff를 schema로 검증한다.
6. [.agents/docs/retry_lifecycle.md](.agents/docs/retry_lifecycle.md)에 따라 counter를 누적한다.
7. schema, PHI, split safety, retry 검증을 통과하지 못하면 다음 단계로 진행하지 않는다.
8. 완료 시 report, decision log, state, SHA-256 manifest를 저장한다.

## Runtime Enforcement

- 에이전트는 canonical artifact나 `run_state.json`을 직접 생성·수정하지 않는다.
- 상태 전이와 단계 실행은 `python -m harness_runtime`의 좁은 명령만 사용한다.
- 각 전이는 schema-valid stage receipt, output hash와 semantic validator 통과를 요구한다.
- Reviewer 승인 code hash와 실제 실행 code hash가 다르면 실행을 거부한다.
- `completed`는 Writer receipt와 최종 SHA-256 manifest 검증 후에만 유효하다.
- 상세 규약은 [.agents/docs/runtime_enforcement.md](.agents/docs/runtime_enforcement.md)를 따른다.

## References

- [System architecture](.agents/docs/system_architecture.md)
- [I/O schemas](.agents/docs/io_schemas.md)
- [Bootstrap](.agents/docs/bootstrap.md)
- [Retry lifecycle](.agents/docs/retry_lifecycle.md)
- [Runtime enforcement](.agents/docs/runtime_enforcement.md)
