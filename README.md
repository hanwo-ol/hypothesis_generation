# Antigravity Native Research Harness Template

이 저장소는 Antigravity CLI의 native subagent와 결정론적 Python runtime을 결합한 연구 하네스 템플릿이다. 외부 LLM SDK는 사용하지 않는다.

## Antigravity session과 harness run

새 복제본에서는 프로젝트 루트에서 최초 한 번 `agy --new-project`를 사용한다. 이후 각 하네스 대화 세션은 같은 루트에서 `agy`로 새로 시작한다.

Antigravity conversation과 연구 `run_id`는 별개다. 새 연구는 bootstrap에서 새 `run_id`를 만들고, 기존 연구는 새 `agy` 세션에서 다음 명령으로 명시적으로 복구한다.

```powershell
agy
python -m harness_runtime resume --run-id <run_id>
```

대화 기록은 상태 원본이 아니다. `resume`은 persisted state와 retry counter를 읽고, 완료 run이면 manifest를 먼저 검증한다.

## Python 환경

지원 interpreter는 `.python-version`의 Python 3.14.6이다. 저장된 `venv/`를 재사용하지 않는다.

```powershell
py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-runtime.lock
```

분석 확장이 필요하면 `requirements-analysis.lock`을 추가 설치한다. lock 파일은 버전을 고정하며 외부 LLM SDK를 포함하지 않는다.

## 연구 실행

설정의 `study.target_disease`가 비어 있으면 명령행에서 반드시 제공한다.

```powershell
python -m harness_runtime validate-config --target-disease <disease>
python -m harness_runtime synthetic-e2e --raw-data <csv> --literature <verified.json> --target-disease <disease>
python -m harness_runtime validate-run --run-id <run_id>
```

## Antigravity proposal

print mode 출력은 `--output-format json --json-schema <schema>`로 제한한다. runtime은 최상위 `structured_output`을 schema 및 run ID와 대조한다.

```powershell
python -m harness_runtime ingest-proposal --run-id <run_id> --input <agy-output.json> --expected-message-type <type>
```

## 상태·재시도·실행

```powershell
python -m harness_runtime show-state --run-id <run_id>
python -m harness_runtime record-failure --run-id <run_id> --counter critic --reason rejected --checkpoint critic-3
python -m harness_runtime execute-reviewed --run-id <run_id> --code code/stage.py
```

retry reset에는 HITL 상태와 명시적 `--human-approved`가 필요하다. 실행기는 Reviewer receipt의 코드 SHA-256이 실제 코드와 같은 경우에만 Python isolated mode로 실행한다.

## 모델·통계·문헌 확장

```powershell
python -m harness_runtime.extensions_cli validate-model --model <model.json> --data <features.csv>
python -m harness_runtime.extensions_cli mann-whitney --input <groups.json>
python -m harness_runtime.extensions_cli verify-literature --input <evidence.json> --output <verified.json>
```

모델 allowlist는 `single_feature_threshold_v1`과 `linear_logistic_v1`이다. Mann-Whitney는 소표본 exact permutation과 대규모 tie-corrected asymptotic 방법을 구분해 provenance를 반환한다. 문헌 registry 응답은 SHA-256과 검증 시각을 기록한다.

## Acceptance

```powershell
python -m unittest discover -s tests -v
```

상세 계약은 [.agents/docs/runtime_enforcement.md](.agents/docs/runtime_enforcement.md)를 따른다. run artifact와 `venv/`는 템플릿 배포 범위에서 제외한다.
