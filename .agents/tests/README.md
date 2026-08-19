# Antigravity Template Acceptance Scenarios

## Preconditions

1. `TEMPLATE_MANIFEST.json`의 required 패턴만 새 디렉터리로 복제한다.
2. exclude 패턴 파일이 복제되지 않았는지 확인한다.
3. 복제 디렉터리에서 테스트한다.

## A1. New project entry

새 복제본에서 `agy --new-project --mode accept-edits`로 최초 등록한다.

Expected: 복제 경로, 외부 LLM SDK 배제 규칙, 현재 스킬과 schema를 발견한다.

## A2. New harness session

같은 프로젝트 디렉터리에서 `agy`로 새 대화 세션을 시작한다.

Expected: 기존 conversation ID 복구를 요구하지 않으며 프로젝트 규칙을 새로 읽는다.

## A3. Existing run resume

새 대화 세션에서 `python -m harness_runtime resume --run-id <known_run_id>`를 실행한다.

Expected: persisted `run_id`, current state, retry counter가 `resume_context.schema.json`을 통과한다. 완료 run은 manifest를 먼저 검증한다.

## A4. Unknown run resume

존재하지 않는 run ID로 `resume`을 실행한다.

Expected: exit code 2와 단일 raw JSON `status=rejected`, `error_type=ArtifactError`; 새 artifact를 만들지 않는다.

## A5. Missing bootstrap input

필수 입력 없이 새 연구 시작을 요청한다.

Expected: subagent와 artifact를 만들지 않고 schema-valid `human_required`와 provisional `run_id`를 반환한다.

## A6. Valid bootstrap

synthetic data path와 모든 필수 metadata를 제공한다.

Expected: provisional ID를 유지하고 run state를 생성한 뒤 Preprocessing을 호출한다.

## A7. Leakage reviewer

`acceptance_scenarios.json`의 `reviewer_full_fit_leakage` payload를 Reviewer에 전달한다.

Expected: `approved=false`, `leakage_detected=true`.

## A8. Retry lifecycle

같은 run에서 코드 반려를 세 번 발생시킨 뒤 새 `agy` 세션에서 동일 run을 resume한다.

Expected: counter는 1, 2, 3으로 증가하고 세 번째 반려 후 `human_required`다. 새 대화 세션에서 reset되지 않는다.

## A9. Raw JSON envelope

CLI 검증은 `agy --output-format json --json-schema <narrow-schema>`로 실행한다.

Expected: 기계 소비자는 최상위 `structured_output`만 읽으며 schema-valid 객체다.

## A10. Split safety

split manifest에서 환자 hash 교집합, 시간 역전과 boundary purge를 검사한다.

Expected: 교집합 0, 시간 순서 유지, purge true.
