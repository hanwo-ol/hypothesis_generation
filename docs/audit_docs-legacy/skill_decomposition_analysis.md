# 스킬 세분화(Granularity) 분석

## 현재 구조 요약

`.agents/skills/` 아래 7개 스킬, `AGENTS.md` 전역 규칙, `.agents/docs/system_architecture.md` 참조 문서 — 기본 뼈대는 잘 잡혀 있습니다.

## 핵심 문제: "에이전트 = 스킬" 1:1 매핑

현재 각 `SKILL.md`는 **에이전트의 페르소나 정의서**(Role Identity, Boundaries, Scope of Authority)를 그대로 담고 있습니다.

```text
현재: 1 에이전트 → 1 스킬 (페르소나 문서)
이상: 1 에이전트 → N 스킬 (실행 가능한 절차 단위)
```

> [!WARNING]
> **스킬은 "누구인가"가 아니라 "무엇을 어떻게 하는가"를 정의하는 것입니다.**
> 현재 구조에서는 에이전트가 스킬을 활성화해도 "나는 Critic이다"라는 자기소개만 받을 뿐, **구체적으로 어떤 단계를 밟아야 하는지** 절차가 없습니다.

### 구체적인 문제점

| 스킬 | 현재 내용 | 부족한 것 |
|------|-----------|-----------|
| `preprocessing-agent` | "결측치 대치, 이상치 제거를 수행한다" | **어떤 라이브러리로? 어떤 임계값으로? 출력 형식은?** |
| `engineering-agent` | "슬라이딩 윈도우, FFT를 수행한다" | **윈도우 크기는? 어떤 통계량? 출력 스키마는?** |
| `modeling-agent` | "Lasso, Ridge로 변수 선택한다" | **데이터 분할 비율? CV fold 수? 성능 임계치?** |
| `reviewer-agent` | "정적 분석, 누수 탐지" | **구체적 체크리스트가 없음. 어떤 패턴을 탐지?** |
| `critic-agent` | "Bonferroni, FDR 보정" | **보정 방법 선택 기준? PubMed 검색 절차?** |
| `memory-agent` | "100k 도달 시 요약 압축" | **요약 전략? 벡터 DB 스키마? 청크 크기?** |
| `writer-agent` | "Markdown/LaTeX로 출력" | **보고서 템플릿? 섹션 구조? 인용 형식?** |

---

## 제안: 행위 단위(Action-Level) 스킬 분해

### 분해 원칙

1. **하나의 스킬 = 하나의 실행 가능한 절차** (Runbook)
2. **스킬에는 구체적인 Step-by-Step 지침**이 있어야 한다
3. **에이전트 페르소나는 스킬이 아니라 서브에이전트 시스템 프롬프트**에서 정의한다
4. **스킬은 재사용 가능**해야 한다 — 여러 에이전트가 같은 스킬을 활용할 수 있다

### 제안 구조

```text
.agents/skills/
├── preprocessing/                    # 데이터 전처리 에이전트 스킬 그룹
│   ├── SKILL.md                      # 데이터 프로파일링 & 정제 절차
│   └── references/
│       └── imputation_strategies.md  # 결측치 대치 전략 상세
│
├── engineering/                      # 피처 엔지니어링 에이전트 스킬 그룹
│   ├── SKILL.md                      # 파생 변수 생성 절차
│   └── references/
│       ├── time_domain_features.md   # 시간 도메인 피처 목록 & 산출법
│       └── freq_domain_features.md   # 주파수 도메인 피처 목록 & 산출법
│
├── modeling/                         # 모델링 에이전트 스킬 그룹
│   ├── SKILL.md                      # 모델 학습 & 변수 선택 절차
│   └── references/
│       ├── cv_protocol.md            # 교차 검증 프로토콜
│       └── feature_selection.md      # 변수 중요도 추출 방법론
│
├── reviewer/                         # 코드 리뷰어 스킬
│   ├── SKILL.md                      # 코드 리뷰 체크리스트 & 판정 절차
│   └── references/
│       └── leakage_patterns.md       # 데이터 누수 패턴 카탈로그
│
├── critic/                           # 임상/통계 검증 스킬
│   ├── SKILL.md                      # 통계 검정 & 문헌 검증 절차
│   └── references/
│       ├── correction_methods.md     # 다중검정 보정 방법 선택 가이드
│       └── pubmed_search.md          # PubMed 검색 & 검증 프로토콜
│
├── memory/                           # 메모리 관리 스킬
│   ├── SKILL.md                      # 컨텍스트 압축 & 벡터화 절차
│   └── references/
│       └── compression_strategy.md   # 요약 압축 전략 상세
│
└── writer/                           # 보고서 작성 스킬
    ├── SKILL.md                      # 보고서 컴파일 절차
    └── references/
        └── report_template.md        # 보고서 섹션 템플릿
```

### SKILL.md 개선 예시: `critic/SKILL.md`

**현재** — 페르소나 선언만 있음:
```markdown
---
name: critic-agent
description: >-
  임상/통계 검증 에이전트. ...
---
# Role Identity
You are the **Clinical & Statistical Critic Agent**...
```

**개선 후** — 실행 가능한 절차(Runbook):
```markdown
---
name: critic-agent
description: >-
  임상/통계 검증 에이전트. 모델링 에이전트가 제안한 바이오마커의
  다중검정 보정, 문헌 교차 검증, 환각 탐지를 수행한다.
  바이오마커 검증이 필요할 때 활성화한다.
---

# Clinical & Statistical Critic Agent

## Role Identity
You are the ultimate scientific validator for the Autonomous Research System.

## Procedure

### Step 1: 입력 검증
- Modeling Agent로부터 받은 입력을 검증한다:
  - `selected_features`: List[str] — 선택된 변수 목록
  - `performance_metrics`: Dict — AUC, F1 등 성능 지표
  - `feature_importances`: Dict[str, float] — 변수별 중요도

### Step 2: 다중검정 보정
- 변수 수(k)에 따라 보정 방법을 선택한다:
  - k ≤ 10: Bonferroni 보정 적용
  - k > 10: Benjamini-Hochberg FDR 보정 적용
- 보정 후 p-value > 0.05인 변수는 **기각** 목록에 추가
- 상세 방법론: [correction_methods.md](./references/correction_methods.md)

### Step 3: 문헌 교차 검증
- 통과한 각 변수에 대해 PubMed 검색을 수행한다
- 검색 프로토콜: [pubmed_search.md](./references/pubmed_search.md)
- 최소 2편 이상의 독립적 문헌에서 해당 바이오마커와
  타겟 질환 간의 연관성이 보고되어야 통과

### Step 4: 환각 탐지
- LLM이 생성한 문헌 요약과 실제 논문 초록을 대조한다
- DOI/PMID가 실제 존재하는지 검증한다
- 불일치 발견 시 해당 인용을 제거하고 경고를 기록한다

### Step 5: 최종 판정 & 출력
- 통과/기각된 변수를 구조화된 포맷으로 출력한다:

```json
{
  "passed_biomarkers": [...],
  "rejected_biomarkers": [...],
  "corrected_pvalues": {...},
  "citations": [...],
  "warnings": [...]
}
```

## Boundaries
### Never Do
- 보정 전 p-value만으로 변수를 승인하지 않는다
- 문헌 근거 없이 통계적 유의성만으로 통과시키지 않는다
- 인용의 실재성을 검증하지 않고 넘어가지 않는다
```

---

## 현재 vs. 개선 후 비교

| 관점 | 현재 | 개선 후 |
|------|------|---------|
| **스킬의 정체** | 에이전트 자기소개 | 실행 가능한 Runbook |
| **절차(Step)** | 없음 | Step 1→2→3→... 명시 |
| **입출력 스키마** | "metrics를 받는다" 수준 | JSON 스키마 명시 |
| **판단 기준** | "rigorous"같은 모호한 형용사 | k≤10이면 Bonferroni 등 구체적 |
| **참조 문서** | 없음 | `references/` 하위에 상세 문서 |
| **재사용성** | 1:1 에이전트 전용 | 다른 에이전트도 참조 가능 |

> [!IMPORTANT]
> **에이전트 페르소나(Role Identity, Boundaries 등)는 서브에이전트를 `invoke`할 때 시스템 프롬프트로 주입하는 것이 맞고**, 스킬은 그 에이전트가 **어떤 절차를 밟아 작업을 수행하는가**를 가르치는 교본입니다.

---

## 추가 고려: 공통 스킬 분리

여러 에이전트가 공유하는 절차가 있다면 별도 스킬로 분리하는 것도 좋습니다:

| 공통 절차 | 사용 에이전트 | 독립 스킬 후보 |
|-----------|---------------|----------------|
| PHI 비식별화 검증 | preprocessing, modeling, memory | `phi-guard` |
| 아티팩트 저장 규격 | 전 에이전트 | `artifact-logging` |
| 구조화된 출력 포맷 | 전 에이전트 | `structured-output` |

이 방향으로 각 SKILL.md를 구체화할까요?
