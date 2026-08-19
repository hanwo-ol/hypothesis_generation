# 수치/임계값 감사 보고서 (Threshold Audit)

## 조사 범위

전체 20개 문서를 스캔했습니다:

| 문서 유형 | 파일 수 |
|-----------|---------|
| [AGENTS.md](file:///c:/Users/11015/harness/AGENTS.md) | 1 |
| [system_architecture.md](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md) | 1 |
| SKILL.md × 10 | 10 |
| references/*.md × 10 | 10 |
| **합계** | **22** |

---

## 발견된 수치 전체 목록

### 🔴 사용자가 반드시 정해야 하는 수치 (연구 설계에 직접 영향)

| # | 수치 | 현재 값 | 정의 위치 | 상태 | 비고 |
|---|------|---------|-----------|------|------|
| 1 | **결측률 중단 임계치** | 50% | [system_architecture.md:L44](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L44), [preprocessing/SKILL.md:L20](file:///c:/Users/11015/harness/.agents/skills/preprocessing/SKILL.md#L20) | ⚠️ 2곳에 중복 하드코딩 | 질환·센서 유형에 따라 달라질 수 있음 |
| 2 | **모델 성능(AUC) 임계치** | 미정의 | [system_architecture.md:L46](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L46)에서 "설정 임계치"라고만 언급 | ❌ **값 없음** | `0.85`가 예시로 modeling/SKILL.md:L34에 등장하지만 임계치가 아닌 출력 예시 |
| 3 | **p-value 유의수준 (α)** | 0.05 | [critic/SKILL.md:L25](file:///c:/Users/11015/harness/.agents/skills/critic/SKILL.md#L25) | ⚠️ 하드코딩 | 보정 후 α를 사용자가 직접 설정해야 함 |
| 4 | **최대 재시도 횟수** (반려 루프) | 미정의 | [system_architecture.md:L54](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L54)에서 "최대 반복 횟수"라고만 언급 | ❌ **값 없음** | 코드 리뷰 반려, 타당성 기각, 성능 미달 각각에 필요 |
| 5 | **다중검정 보정 방법 분기점** (k) | 10 | [critic/SKILL.md:L23-24](file:///c:/Users/11015/harness/.agents/skills/critic/SKILL.md#L23), [correction_methods.md:L3-4](file:///c:/Users/11015/harness/.agents/skills/critic/references/correction_methods.md#L3) | ⚠️ 2곳에 중복 하드코딩 | Bonferroni ↔ FDR 전환 기준 |
| 6 | **문헌 교차 검증 최소 논문 수** | 2편 | [critic/SKILL.md:L31](file:///c:/Users/11015/harness/.agents/skills/critic/SKILL.md#L31), [pubmed_search.md:L3](file:///c:/Users/11015/harness/.agents/skills/critic/references/pubmed_search.md#L3) | ⚠️ 2곳에 중복 하드코딩 | 엄격도에 따라 조정 필요 |
| 7 | **타겟 질환군** | 미정의 | [system_architecture.md:L53](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L53)에서 "사용자가 정의"라고만 언급 | ❌ **값 없음** | 실행 시 사용자가 제공 |
| 8 | **난수 시드 (Random Seed)** | 미정의 | [system_architecture.md:L60](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L60), [artifact-logging/SKILL.md:L14](file:///c:/Users/11015/harness/.agents/skills/artifact-logging/SKILL.md#L14) | ❌ **값 없음** | 재현성 필수이나 초기값 미설정 |

---

### 🟡 에이전트 동작 파라미터 (기본값이 있으나 검토 필요)

| # | 수치 | 현재 값 | 정의 위치 | 상태 | 비고 |
|---|------|---------|-----------|------|------|
| 9 | **슬라이딩 윈도우 크기** | 5초 | [engineering/SKILL.md:L18](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md#L18) | ⚠️ "e.g."로 예시 취급 | 센서 종류·샘플링 레이트에 따라 달라짐 |
| 10 | **윈도우 오버랩** | 50% | [engineering/SKILL.md:L18](file:///c:/Users/11015/harness/.agents/skills/engineering/SKILL.md#L18) | ⚠️ "e.g."로 예시 취급 | 동일 |
| 11 | **교차 검증 방식** | 5-fold | [modeling/SKILL.md:L18](file:///c:/Users/11015/harness/.agents/skills/modeling/SKILL.md#L18) | ⚠️ "e.g."로 예시 취급 | cv_protocol.md에서는 Time-series Split 필수라 모순 |
| 12 | **컨텍스트 압축 트리거 토큰 수** | 100k | [system_architecture.md:L48](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L48), [memory/SKILL.md:L18](file:///c:/Users/11015/harness/.agents/skills/memory/SKILL.md#L18) | ⚠️ 2곳에 중복, "e.g."로 예시 취급 | LLM 모델에 따라 달라짐 |
| 13 | **벡터 DB 청크 크기** | 1024 토큰 | [compression_strategy.md:L3](file:///c:/Users/11015/harness/.agents/skills/memory/references/compression_strategy.md#L3) | ✅ 정의됨 | 적절한 위치 |
| 14 | **벡터 DB 오버랩** | 128 토큰 | [compression_strategy.md:L3](file:///c:/Users/11015/harness/.agents/skills/memory/references/compression_strategy.md#L3) | ✅ 정의됨 | 적절한 위치 |
| 15 | **이상치 제거 기준** | Z-score 또는 IQR | [preprocessing/SKILL.md:L24](file:///c:/Users/11015/harness/.agents/skills/preprocessing/SKILL.md#L24) | ⚠️ 방법만 언급, 임계값(예: Z>3) 미정의 | 어떤 기준으로 이상치 판정? |

---

## 문제 진단 요약

### 1. 중앙 관리 부재

> [!CAUTION]
> **수치들이 여러 문서에 분산·중복 정의되어 있어, 값을 바꾸려면 여러 파일을 동시에 수정해야 합니다.**

현재 중복 정의된 수치:

| 수치 | 중복 위치 |
|------|-----------|
| 결측률 50% | system_architecture.md + preprocessing/SKILL.md |
| 보정 분기점 k=10 | critic/SKILL.md + correction_methods.md |
| 문헌 최소 2편 | critic/SKILL.md + pubmed_search.md |
| 컨텍스트 100k | system_architecture.md + memory/SKILL.md |

### 2. "e.g." 문제

`(e.g., 5-fold)`, `(e.g., 5-second windows)` 등 **예시로만 제시된 수치가 5개**입니다. 에이전트가 이를 확정값으로 쓸지, 자체 판단할지 모호합니다.

### 3. 핵심 수치 미정의

**AUC 임계치**, **최대 재시도 횟수**, **난수 시드**, **타겟 질환군** — 이 4개는 시스템 실행의 전제 조건인데 **어디에도 값이 없습니다.**

---

## 제안: 중앙 설정 파일 도입

모든 수치를 **하나의 설정 파일**에서 관리하고, 각 SKILL.md와 아키텍처 문서에서는 이 설정을 **참조**하도록 구조를 바꿉니다.

### 예시: `.agents/config/harness_config.yaml`

```yaml
# ═══════════════════════════════════════════════
# 하네스 중앙 설정 파일
# 사용자가 연구 시작 전 반드시 검토·확정해야 하는 수치
# ═══════════════════════════════════════════════

# ── 연구 설계 (사용자 필수 입력) ──
study:
  target_disease: ""                  # 🔴 필수: 타겟 질환군 (예: "Parkinson's Disease")
  random_seed: 42                     # 🔴 필수: 재현성 보장용 난수 시드

# ── 파이프라인 제어 임계치 ──
thresholds:
  missing_rate_halt: 0.50             # 결측률 이 이상이면 파이프라인 중단
  min_auc: 0.80                       # 🔴 필수: 모델 성능 최소 요구 AUC
  significance_level: 0.05            # 보정 후 p-value 유의수준 (α)
  max_retry_code_review: 3            # 🔴 필수: 코드 리뷰 반려 최대 재시도
  max_retry_critic: 3                 # 🔴 필수: 타당성 기각 최대 재시도
  max_retry_performance: 2            # 🔴 필수: 성능 미달 회귀 최대 재시도

# ── 피처 엔지니어링 ──
feature_engineering:
  window_size_seconds: 5              # 슬라이딩 윈도우 크기 (초)
  window_overlap_pct: 0.50            # 윈도우 오버랩 비율

# ── 모델링 ──
modeling:
  cv_strategy: "time_series_split"    # 교차 검증 전략 (time_series_split | stratified_kfold)
  cv_folds: 5                         # CV fold 수

# ── 통계 검증 ──
critic:
  correction_switch_k: 10             # Bonferroni ↔ FDR 전환 기준 변수 수
  min_literature_papers: 2            # 문헌 교차 검증 최소 논문 수

# ── 이상치 제거 ──
preprocessing:
  outlier_method: "zscore"            # zscore | iqr
  outlier_zscore_threshold: 3.0       # Z-score 이상치 판정 기준
  outlier_iqr_multiplier: 1.5         # IQR 방식 사용 시 배수

# ── 메모리 관리 ──
memory:
  context_compression_trigger: 100000 # 토큰 수 이 이상이면 압축 트리거
  chunk_size_tokens: 1024             # 벡터 DB 청크 크기
  chunk_overlap_tokens: 128           # 벡터 DB 청크 오버랩
```

### 적용 방법

각 SKILL.md에서 하드코딩된 수치 대신 설정 파일을 참조하도록 변경합니다:

```diff
- If missing rate > 50%, halt and report error.
+ If missing rate exceeds the `thresholds.missing_rate_halt` value
+ defined in `.agents/config/harness_config.yaml`, halt and report error.
```

---

## 요약

| 구분 | 개수 |
|------|------|
| 🔴 사용자 필수 결정 (값 없음) | **4개** (AUC 임계치, 최대 재시도 횟수, 난수 시드, 타겟 질환) |
| 🔴 사용자 필수 확인 (하드코딩됨) | **4개** (결측률 50%, α=0.05, k=10, 최소 논문 2편) |
| 🟡 "e.g."로만 제시 — 확정 필요 | **5개** (윈도우 5초, 오버랩 50%, 5-fold, 100k 토큰, 이상치 기준) |
| ✅ 적절히 정의됨 | **2개** (벡터 DB 청크 1024, 오버랩 128) |
| 📍 중복 정의 (싱크 위험) | **4쌍** |
