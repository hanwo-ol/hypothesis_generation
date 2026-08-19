# 파이프라인 시뮬레이션 & 미정의 사항 진단


## 질문 1: ML 모델링이 먼저인가, 통계적 유의성이 먼저인가?

**ML이 먼저입니다.** [system_architecture.md:L4](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L4)에서 명시적으로 "상향식(Bottom-up) 구조"를 채택한다고 선언하고 있으며, 파이프라인 순서가 이를 반영합니다:

```
Preprocessing → Engineering → Modeling(ML) → Critic(통계/문헌) → Writer
```

| 순서 | 에이전트 | 하는 일 |
|------|----------|---------|
| 1 | Engineering | 시계열 → 피처 행렬 생성 |
| 2 | Modeling | ML 모델 학습, feature importance로 변수 축소 |
| 3 | Critic | 축소된 변수에 대해 **사후** 다중검정 보정 + 문헌 교차 검증 |

즉, ML이 수백~수천 개의 피처에서 소수를 추려내고, 통계 검증은 그 소수에 대해서만 사후적으로 수행합니다.

---

## 질문 2: Feature Extraction은 어떤 규칙으로 하는가?

[engineering/SKILL.md](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md)에 정의된 절차:

**Step 2 — Time Domain:**
- `harness_config.yaml`의 `window_size_seconds: 5`초, `window_overlap_pct: 0.50` 적용
- 각 윈도우마다 통계량 산출

**Step 3 — Frequency Domain:**
- FFT 수행, spectral entropy 추출

참조 문서에 명시된 피처 목록:

| Domain | 피처 | 출처 |
|--------|------|------|
| Time | Mean, Std, Skewness, Kurtosis, Zero-crossing rate, RMS | [time_domain_features.md](file:///c:/Users/11015/harness/.agents/skills/engineering/references/time_domain_features.md) |
| Frequency | Spectral Entropy, Dominant Frequency, Energy in bands | [freq_domain_features.md](file:///c:/Users/11015/harness/.agents/skills/engineering/references/freq_domain_features.md) |

---

## 질문 3: 의사결정 기록은 어떤 형태로 남는가?

현재 설계에서 기록되는 것:

| 기록 유형 | 저장 위치 | 스키마 | 정의 문서 |
|-----------|-----------|--------|-----------|
| Decision Log (반려/기각/채택) | `artifacts/{run_id}/decision_log.jsonl` | `{loop_id, iteration, source_agent, decision, reason, timestamp}` | [io_schemas.md:L138-154](file:///c:/Users/11015/harness/.agents/docs/io_schemas.md#L138) |
| 코드 원본 | 지정 디렉토리 | 직렬화 | [artifact-logging/SKILL.md:L16](file:///c:/Users/11015/harness/.agents/skills/artifact-logging/SKILL.md#L16) |
| 모델 가중치 | 지정 디렉토리 | 직렬화 | [artifact-logging/SKILL.md:L16](file:///c:/Users/11015/harness/.agents/skills/artifact-logging/SKILL.md#L16) |
| 무결성 해시 | 인덱스 파일 | SHA | [artifact-logging/SKILL.md:L18](file:///c:/Users/11015/harness/.agents/skills/artifact-logging/SKILL.md#L18) |

---

## 질문 4: 미정의 사항 및 문제점

### 문제 1: 원시 p-value를 누가 계산하는가?

Critic 에이전트는 p-value에 **보정을 적용**하지만, 그 **원시 p-value 자체를 누가 어떻게 산출하는지** 정의가 없습니다.

- Modeling 에이전트 출력: `feature_importances` (모델 기반 가중치)
- Critic 에이전트 입력: `selected_features` + `feature_importances`
- Critic 절차 Step 2: "보정 후 p-value > 0.05인 변수는 기각"

**feature importance ≠ p-value.** importance는 ML 모델이 산출하는 상대적 기여도이고, p-value는 통계 검정(t-test, Mann-Whitney 등)의 결과입니다. Critic이 어떤 통계 검정을 돌려서 p-value를 얻는지, 아니면 Modeling이 p-value도 함께 넘겨야 하는지 미정의입니다.

---

### 문제 2: Engineering 에이전트에 역방향 피드백 수신 절차 없음

io_schemas.md에 Reverse Handoff 9 (Modeling → Engineering)을 정의했지만, [engineering/SKILL.md](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md)의 Step 1은 **preprocessing 에이전트의 출력만** 파싱합니다.

```
Step 1: Receive and parse the JSON payload from the Preprocessing Agent
```

Modeling에서 `{"current_auc": 0.75, "feedback": "Generate non-linear interactions"}`를 보내도, Engineering 에이전트는 이 페이로드를 받아서 처리하는 절차가 없습니다. 두 번째 라운드에서 어떤 입력을 기대하고, 어떻게 기존 전략을 수정하는지의 절차가 필요합니다.

---

### 문제 3: `run_id` 생성 주체 및 형식 미정의

`artifacts/{run_id}/decision_log.jsonl` 경로에서 사용하는 `run_id`를 **누가, 언제, 어떤 형식으로** 생성하는지 정의가 없습니다. 파이프라인 시작 시 메인 오케스트레이터가 UUID를 발급하는지, 타임스탬프 기반인지, 사용자가 입력하는지 불명확합니다.

---

### 문제 4: 초기 입력(User → Preprocessing) Handoff 스키마 없음

io_schemas.md는 Handoff 1(preprocessing → engineering)부터 시작합니다. **사용자가 파이프라인에 처음 데이터를 제공하는 시점**의 입력 스키마(raw data path, metadata 구조, 타겟 레이블 위치 등)가 io_schemas.md에 없습니다.

preprocessing/SKILL.md:L16에 `{"raw_data_path": "str", "metadata": "dict"}`가 있으나, `metadata`의 내부 구조가 `dict`로만 되어 있어 어떤 키를 기대하는지 모호합니다.

---

### 문제 5: 피처 생성 전략의 적응성 부재

현재 [time_domain_features.md](file:///c:/Users/11015/harness/.agents/skills/engineering/references/time_domain_features.md)와 [freq_domain_features.md](file:///c:/Users/11015/harness/.agents/skills/engineering/references/freq_domain_features.md)는 **고정된 피처 목록**(6개 + 3개)만 나열합니다.

성능 미달로 회귀할 때 "새로운 변수를 생성하라"고 하지만, Engineering 에이전트가 **어떤 추가 전략**(비선형 교호작용, 웨이블릿 변환, 자기상관 등)을 시도할 수 있는지 정의가 없습니다. 고정 목록만 있으면 2라운드에서도 같은 피처를 생성할 가능성이 있습니다.

---

### 문제 6: Sandbox 실행 환경 미정의

상태 전이 다이어그램에 `Execution` 노드가 있고, Modeling 에이전트가 "코드를 실행해 모델을 학습한다"고 기술하지만:
- 실행 환경(Python 버전, 라이브러리 제한, GPU 사용 여부)
- 리소스 제한(메모리, 실행 시간 타임아웃)
- 실행 실패 시 처리(OOM, 타임아웃)

이 사항들이 어떤 문서에도 정의되어 있지 않습니다.

---

### 문제 7: Memory Agent 트리거 주체 미정의

[memory/SKILL.md](file:///c:/Users/11015/harness/.agents/skills/memory/SKILL.md)는 `current_token_count`를 입력으로 받지만, **누가 토큰 수를 모니터링하고 Memory 에이전트에 전송하는지** 정의가 없습니다. 7개 에이전트 중 어느 것도 "현재 토큰 수를 체크하고 임계치 초과 시 Memory Agent를 호출한다"는 절차를 갖고 있지 않습니다.

---

### 문제 8: 중간 데이터 산출물의 저장 경로 규칙 미정의

artifact-logging에서 코드, 가중치, Decision Log의 저장은 정의했지만, 파이프라인에서 생성되는 **중간 데이터 파일**들의 저장 경로 규칙이 없습니다:

| 데이터 | 생성 에이전트 | 현재 경로 정의 |
|--------|-------------|---------------|
| 정제된 데이터 | preprocessing | `"path/to/cleaned_data.csv"` (예시뿐) |
| 피처 행렬 | engineering | `"path/to/features.csv"` (예시뿐) |
| 학습된 모델 | modeling | `"path/to/model.pkl"` (예시뿐) |
| 최종 보고서 | writer | `"path/to/final_report.md"` (예시뿐) |

`artifacts/{run_id}/` 하위에 체계적인 디렉토리 구조가 필요합니다.

---

## 요약

| 구분 | 내용 |
|------|------|
| 파이프라인 순서 | 정의됨: ML(Modeling) → 통계(Critic) 상향식 |
| 피처 추출 규칙 | 윈도우/오버랩은 config 참조, 피처 목록은 references에 고정 나열 |
| 의사결정 기록 | Decision Log JSONL로 append, 코드/가중치 직렬화 |
| 미정의 사항 | 8건 (p-value 산출 주체, 역방향 수신 절차, run_id, 초기 입력 스키마, 피처 적응성, sandbox 환경, memory 트리거, 중간 데이터 경로) |
