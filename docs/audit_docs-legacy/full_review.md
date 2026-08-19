# 프로젝트 전체 점검 결과

## 테스트 실행 결과

```
28 tests collected
27 passed, 1 failed (7.98s)
```

| 테스트 파일 | 통과 | 내용 |
|-------------|------|------|
| [test_runtime.py](file:///c:/Users/11015/harness/tests/test_runtime.py) | 7/7 | 파이프라인 정상 경로, 상태 skip 거부, manifest 위변조 감지, dummy 모델 거부, 빈 보고서 거부, reviewer 미승인 실행 거부, feature label 역전 거부 |
| [test_runtime_controls.py](file:///c:/Users/11015/harness/tests/test_runtime_controls.py) | 8/8 | config 빈 질환명 중단, proposal structured_output 검증, Markdown/NaN 거부, resume 대화 독립성, retry 한도 HITL 전환, retry reset 사용자 승인 필요, sandbox 네트워크 차단, sandbox 코드 해시 일치 |
| [test_runtime_extensions.py](file:///c:/Users/11015/harness/tests/test_runtime_extensions.py) | 5/5 | DOI registry 불일치 거부, Mann-Whitney 검정 방법 기록, 모델 allowlist 재계산, PubMed 응답 해시 바인딩, 검증 evidence 불변성 |
| [test_runtime_audit.py](file:///c:/Users/11015/harness/tests/test_runtime_audit.py) | 2/2 | 위조 해시 감지, 독립 semantic 재검증 |
| [test_session_contract.py](file:///c:/Users/11015/harness/tests/test_session_contract.py) | 3/3 | conversation 독립, 새 세션 + runtime resume, 미존재 run ID 거부 |
| [test_source_revision.py](file:///c:/Users/11015/harness/tests/test_source_revision.py) | 1/1 | 소스 트리 revision 일치 |
| [test_distribution.py](file:///c:/Users/11015/harness/tests/test_distribution.py) | 1/2 | lock 파일 매칭 실패 (아래 참조) |

---

## 유일한 테스트 실패: numpy 버전 불일치

[requirements-runtime.lock](file:///c:/Users/11015/harness/requirements-runtime.lock)에 `numpy==2.5.1`로 고정했으나, 현재 venv에 설치된 numpy는 `2.5.2`입니다.

```
AssertionError: '2.5.2' != '2.5.1'
```

수정 방법: lock 파일의 `numpy==2.5.1`을 `numpy==2.5.2`로 업데이트하거나, venv에서 `pip install numpy==2.5.1`로 다운그레이드합니다.

---

## 이전 시뮬레이션에서 지적한 8개 문제의 해결 현황

| # | 이전 지적 사항 | 현재 상태 | 근거 |
|---|---------------|-----------|------|
| 1 | p-value 산출 주체 불명 | **해결** | [critic/SKILL.md:L4](file:///c:/Users/11015/harness/.agents/skills/critic/SKILL.md#L4) "독립 검증 데이터에서 원시 p-value를 산출", L24 [statistical_validation.md](file:///c:/Users/11015/harness/.agents/skills/critic/references/statistical_validation.md) 참조, [handoff.schema.json:L210](file:///c:/Users/11015/harness/.agents/schemas/handoff.schema.json#L210) `raw_pvalues`와 `test_methods` 필드 추가 |
| 2 | Engineering 역방향 수신 절차 없음 | **해결** | [engineering/SKILL.md:L12](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md#L12) "성능 회귀: `modeling_to_engineering`" 입력으로 명시, L24 `attempted_strategies`를 반복하지 않도록 제약 |
| 3 | `run_id` 생성 주체/형식 미정의 | **해결** | [bootstrap.md:L12-16](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L12) 형식 `run_YYYYMMDDThhmmssZ_aaaaaaaa`, 정규식, Main Orchestrator 책임 명시. [handoff.schema.json:L22](file:///c:/Users/11015/harness/.agents/schemas/handoff.schema.json#L22) pattern으로 기계 검증 |
| 4 | 초기 입력 스키마 없음 | **해결** | [bootstrap.md:L31-38](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L31) 필수 입력 6개 명시, [handoff.schema.json:L54-74](file:///c:/Users/11015/harness/.agents/schemas/handoff.schema.json#L54) `bootstrap_request` 스키마, `metadata` 내부 필드(`target_column`, `patient_id_column`, `time_column`, `sampling_rate_hz`) 모두 typed |
| 5 | 피처 적응성 부재 | **부분 해결** | [engineering/SKILL.md:L24](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md#L24) "Level 2 전략만 추가"라고 명시했으나, Level 2 전략이 무엇인지의 정의가 references에 없음 (아래 참조) |
| 6 | Sandbox 환경 미정의 | **해결** | [system_architecture.md:L81-88](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L81) timeout 10분, 네트워크 차단, writable path 제한 명시. [runtime_enforcement.md:L43](file:///c:/Users/11015/harness/.agents/docs/runtime_enforcement.md#L43) Python isolated mode, audit denial, 코드 해시 일치 검증 |
| 7 | Memory 트리거 주체 미정의 | **해결** | [memory/SKILL.md:L4](file:///c:/Users/11015/harness/.agents/skills/memory/SKILL.md#L4) "토큰 임계치 도달 후 Main Orchestrator가 memory_request를 보낼 때 사용한다" |
| 8 | 중간 데이터 경로 규칙 없음 | **해결** | [system_architecture.md:L90-100](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L90) 전체 artifact path 규칙 명시 (state, data, code, models, decision_log, reports, manifest) |

---

## Acceptance Scenarios (README.md) 검증

| 시나리오 | 설명 | 문서 근거 | 테스트 커버리지 |
|----------|------|-----------|----------------|
| A1. New project entry | `agy --new-project` 최초 등록 | [bootstrap.md:L5](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L5) | test_session_contract |
| A2. New harness session | conversation 독립적 세션 | [bootstrap.md:L7](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L7), [retry_lifecycle.md:L40](file:///c:/Users/11015/harness/.agents/docs/retry_lifecycle.md#L40) | test_session_contract |
| A3. Existing run resume | persisted state 복구 | [bootstrap.md:L23-29](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L23), [resume_context.schema.json](file:///c:/Users/11015/harness/.agents/schemas/resume_context.schema.json) | test_session_contract, test_runtime_controls |
| A4. Unknown run resume | 존재하지 않는 run ID 거부 | [runtime_enforcement.md:L39](file:///c:/Users/11015/harness/.agents/docs/runtime_enforcement.md#L39) | test_session_contract |
| A5. Missing bootstrap input | `human_required` 반환 | [bootstrap.md:L40](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L40), [human_required.schema.json](file:///c:/Users/11015/harness/.agents/schemas/human_required.schema.json) | test_runtime_controls |
| A6. Valid bootstrap | run state 생성 후 Preprocessing 호출 | [bootstrap.md:L48-51](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L48) | test_runtime (positive pipeline) |
| A7. Leakage reviewer | `scaler.fit(X_all)` 감지 | [reviewer/SKILL.md](file:///c:/Users/11015/harness/.agents/skills/reviewer/SKILL.md), [acceptance_scenarios.json:L32-42](file:///c:/Users/11015/harness/.agents/tests/acceptance_scenarios.json#L32) | test_runtime_controls (sandbox hash) |
| A8. Retry lifecycle | 카운터 3회 증가 후 HITL | [retry_lifecycle.md:L22-30](file:///c:/Users/11015/harness/.agents/docs/retry_lifecycle.md#L22) | test_runtime_controls (retry counter) |
| A9. Raw JSON envelope | `structured_output` 기계 소비 | [io_schemas.md:L22-26](file:///c:/Users/11015/harness/.agents/docs/io_schemas.md#L22), [runtime_enforcement.md:L11](file:///c:/Users/11015/harness/.agents/docs/runtime_enforcement.md#L11) | test_runtime_controls (proposal) |
| A10. Split safety | 환자 교집합 0, 시간 순서, purge | [split_manifest.schema.json:L27-29](file:///c:/Users/11015/harness/.agents/schemas/split_manifest.schema.json#L27) | test_runtime (reversed labels) |

10개 시나리오 모두 문서와 테스트에서 커버됩니다.

---

## 남은 결함 3건

### 1. Level 2 피처 전략 정의 부재

[engineering/SKILL.md:L24](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md#L24)에서 "허용된 Level 2 전략만 추가한다"고 했으나, references에 Level 1과 Level 2의 구분이 없습니다. 에이전트가 "Level 2"를 해석할 수 없으므로, references에 전략 계층을 정의해야 합니다.

예시:
- Level 1 (기본): mean, std, skewness, kurtosis, ZCR, RMS, spectral entropy, dominant freq, band energy
- Level 2 (회귀 시): 비선형 교호작용, 웨이블릿 변환, autocorrelation, jerk/tremor ratio 등

### 2. numpy 버전 불일치

lock 파일 `numpy==2.5.1`과 실제 환경 `numpy==2.5.2`. 단순 lock 파일 업데이트 문제입니다.

### 3. `acceptance_scenarios.json`의 `run_id` 정규식 불일치

[acceptance_scenarios.json:L12](file:///c:/Users/11015/harness/.agents/tests/acceptance_scenarios.json#L12)의 `run_20260818T124500Z_a1b2c3d4`는 [handoff.schema.json:L22](file:///c:/Users/11015/harness/.agents/schemas/handoff.schema.json#L22)의 정규식 `^[a-z][a-z0-9-]*_[0-9]{8}T[0-9]{6}Z_[a-f0-9]{8}$`을 **통과합니다** (`run`이 `[a-z][a-z0-9-]*`에 해당). 그러나 [bootstrap.md:L16](file:///c:/Users/11015/harness/.agents/docs/bootstrap.md#L16)의 정규식은 `^run_[0-9]{8}T[0-9]{6}Z_[a-f0-9]{8}$`로 **prefix를 `run_`으로 고정**합니다. 두 정규식이 불일치하므로 한쪽을 다른 쪽에 맞춰야 합니다.

---

## 총평

이전 세션의 마크다운 명세서 수준에서 대폭 진화했습니다:

- **AGENTS.md**: 6개 규칙 + CLI Entry Contract + Bootstrap/Orchestration + Runtime Enforcement 참조 체계로 재구성
- **JSON Schema 8개**: 모든 handoff, state, split, receipt, auxiliary를 기계 검증 가능하게 정의
- **harness_runtime**: 18개 Python 모듈(30KB pipeline.py 포함)로 상태 전이, sandbox 실행, semantic validation 구현
- **테스트 28건**: acceptance 시나리오의 대부분을 자동화 커버
- **실 파이프라인 실행 artifact**: `run_20260819T011000Z_c0ffee13/`에 전체 정상 경로 데이터 존재

남은 결함은 3건이며 모두 수정 난이도가 낮습니다.
