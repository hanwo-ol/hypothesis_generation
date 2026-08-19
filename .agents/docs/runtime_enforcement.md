# Runtime Enforcement Contract

## Authority boundary

- Antigravity Main과 subagent는 proposal만 생성한다.
- `harness_runtime`만 run state, retry counter, canonical artifact, receipt, decision log와 manifest를 변경한다.
- proposal은 `ingest-proposal` 검증 전에는 다음 단계의 근거가 아니다.

## Raw JSON proposal boundary

Antigravity print mode는 `--output-format json --json-schema <schema>`를 사용한다. runtime은 최상위 `structured_output`이 있는 단일 JSON 객체만 수락한다. Markdown fence, BOM, trailing text, NaN과 Infinity를 거부한다. payload는 `handoff.schema.json` 검증과 active `run_id` 일치 검사를 통과해야 한다.

```powershell
python -m harness_runtime ingest-proposal --run-id <run_id> --input <agy-output.json> --expected-message-type <type>
```

## Transition and retry gate

고정된 인접 상태만 전이한다. 목표 상태의 직전 validated receipt가 없거나 output hash가 다르면 거부한다. `record-failure`만 retry counter를 증가시키며 `counter >= max_retries`가 되는 시도에서 즉시 `human_in_the_loop`로 전환한다. reset은 HITL 상태와 `--human-approved`가 모두 필요하다.

```powershell
python -m harness_runtime record-failure --run-id <run_id> --counter code_review --reason rejected --checkpoint review-3
python -m harness_runtime reset-retry --run-id <run_id> --counter code_review --human-approved
```

## Configuration gate

CLI 연구 실행은 `.agents/config/harness_config.yaml`을 먼저 검사한다. `study.target_disease`가 비어 있으면 `--target-disease` 없이는 artifact를 만들지 않고 종료한다. retry limit은 정수 1 이상이어야 한다.

## Session-independent resume contract

Antigravity conversation과 harness run은 독립적이다. 새 복제본은 `agy --new-project`로 최초 등록하고 이후 각 대화 세션은 `agy`로 시작한다. 기존 연구를 이어갈 때 conversation history를 복원하지 않고 persisted `run_id`를 명시한다.

```powershell
agy
python -m harness_runtime resume --run-id <run_id>
```

완료 run은 manifest 검증 후에만 `resume_context`를 반환한다. active run은 persisted state와 retry counter를 반환한다. 존재하지 않는 ID, schema-invalid state, manifest 불일치는 raw JSON rejection이다.

## Reviewed sandbox

`execute-reviewed`는 run의 `code/*.py`만 실행한다. validated Reviewer receipt의 `code_sha256`이 실제 코드와 같아야 한다. shell과 stdin을 사용하지 않고 Python isolated mode, timeout, 출력 제한, socket/subprocess audit denial, run 밖 write denial을 적용한다. 이는 프로세스 내부 Python audit 경계이며 별도 OS 계정·VM 경계와 동일하지 않다.

```powershell
python -m harness_runtime execute-reviewed --run-id <run_id> --code code/stage.py
```

## Semantic gates

- preprocessing: 환자 집합 교집합, 시간 순서, row count, discovery-only imputation
- engineering: 환자 단위 유일성, label/partition 일치, target/provenance 제외, finite value
- review: 5개 필수 leakage check, split hash, reviewed/executed code hash 일치
- execution: allowlisted model 재로딩과 예측·AUC·F1 재계산
- critic: inference-only 환자 단위 검정, correction 재계산, 독립 문헌 최소 수
- writer: 필수 절, committed metric/citation, placeholder 검사

확장 CLI는 `linear_logistic_v1`, 22개 초과 표본의 tie-corrected asymptotic Mann-Whitney와 live PMID/DOI registry verification을 제공한다.

```powershell
python -m harness_runtime.extensions_cli validate-model --model <json> --data <csv>
python -m harness_runtime.extensions_cli mann-whitney --input <json>
python -m harness_runtime.extensions_cli verify-literature --input <json> --output <verified.json>
```

PubMed existence 검증은 NCBI ESummary, DOI 검증은 Crossref REST API v1을 사용하고 응답 SHA-256과 검증 시각을 기록한다. 논문 전문과 biomarker claim의 의미 일치는 Critic/HITL 검토 대상이다.

## Artifact commit

content artifact는 덮어쓰지 않는다. current state만 schema 검증 후 atomic replace하며 모든 state version은 `state/history/`에 보존한다. 완료 전 decision log와 immutable file을 `manifest.sha256`에 고정한다.
