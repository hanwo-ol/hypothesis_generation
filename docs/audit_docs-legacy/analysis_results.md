# Harness 프로젝트 구조 분석 및 재구성 제안

## 현재 구조 진단

```text
harness/
├── docs/                          ❌ CLI 에이전트가 인식하지 못하는 위치
│   ├── rules.md                   ❌ rules/ 폴더 안의 .md가 아님
│   ├── system_architecture.md     ❌ 에이전트 시스템에 자동 로딩되지 않음
│   └── agents/                    ❌ skills/ 구조를 따르지 않음
│       ├── critic/Agent.md
│       ├── engineering/Agent.md
│       ├── memory/Agent.md
│       ├── modeling/Agent.md
│       ├── preprocessing/Agent.md
│       ├── reviewer/Agent.md
│       └── writer/Agent.md
├── requirements.txt
└── venv/
```

### 핵심 문제점

| # | 문제 | 이유 |
|---|------|------|
| 1 | **`docs/`가 최상위에 위치** | Antigravity CLI는 `.agents/` (또는 `.agent/`, `_agents/`, `_agent/`) 폴더만 자동으로 탐색합니다. `docs/`는 **아예 인식되지 않습니다.** |
| 2 | **`GEMINI.md` / `AGENTS.md` 부재** | 프로젝트 전역 규칙을 정의하는 루트 레벨 규칙 파일이 없습니다. `rules.md`라는 이름은 자동 로딩 대상이 아닙니다. |
| 3 | **`Agent.md` 파일이 스킬 포맷이 아님** | 에이전트 정의 파일들이 `SKILL.md` 포맷(YAML frontmatter 포함)을 따르지 않아 스킬로 발견/활성화되지 않습니다. |
| 4 | **`system_architecture.md`가 떠 있음** | 시스템 아키텍처 문서가 어떤 커스터마이제이션 메커니즘에도 연결되어 있지 않아 에이전트가 자동으로 참조할 수 없습니다. |

---

## Antigravity CLI 커스터마이제이션이 요구하는 구조

CLI 에이전트가 자동으로 탐색하는 경로와 포맷:

| 유형 | 경로 | 설명 |
|------|------|------|
| **전역 규칙** | `GEMINI.md` 또는 `AGENTS.md` (프로젝트 루트) | 항상 활성화되는 프로젝트 전역 지침 |
| **규칙 폴더** | `.agents/rules/*.md` | 추가 규칙 파일들 |
| **스킬** | `.agents/skills/<name>/SKILL.md` | YAML frontmatter 필수 |
| **플러그인** | `.agents/plugins/<name>/plugin.json` | 스킬+규칙 번들 |
| **MCP** | `.agents/mcp_config.json` | 외부 도구 연동 |
| **후크** | `.agents/hooks.json` | 라이프사이클 이벤트 |

---

## 제안하는 재구성 구조

```text
harness/
├── AGENTS.md                              ✅ 전역 규칙 (현재 rules.md + 핵심 원칙)
├── .agents/
│   ├── rules/
│   │   └── research_protocol.md           ✅ 연구 프로토콜 세부 규칙
│   ├── skills/
│   │   ├── preprocessing/
│   │   │   ├── SKILL.md                   ✅ YAML frontmatter 포함
│   │   │   └── references/
│   │   │       └── data_profiling.md      (선택: 상세 참조 문서)
│   │   ├── engineering/
│   │   │   └── SKILL.md
│   │   ├── modeling/
│   │   │   └── SKILL.md
│   │   ├── reviewer/
│   │   │   └── SKILL.md
│   │   ├── critic/
│   │   │   └── SKILL.md
│   │   ├── memory/
│   │   │   └── SKILL.md
│   │   └── writer/
│   │       └── SKILL.md
│   └── docs/                              ✅ 참조 문서 (에이전트 시스템 아키텍처)
│       └── system_architecture.md
├── requirements.txt
└── venv/
```

### 핵심 변경 사항

#### 1. `AGENTS.md` (프로젝트 루트) — 전역 규칙

현재 [rules.md](file:///c:/Users/11015/harness/docs/rules.md)의 내용을 `AGENTS.md`로 이동합니다. 이 파일은 **항상 자동 로딩**됩니다.

```markdown
# Autonomous Research System - Global Rules

## Rule 1: Native Subagent First
* 외부 LLM API나 프레임워크를 사용하지 않는다.
* 모든 오케스트레이션은 Antigravity CLI 내장 도구로만 수행한다.

## Rule 2: Strict Role Separation
* 각 에이전트는 부여된 역할에 철저히 몰입한다.
...

## System Architecture Reference
시스템 아키텍처 상세 정보는 [system_architecture.md](.agents/docs/system_architecture.md)를 참조하라.
```

#### 2. 각 `Agent.md` → `SKILL.md` 변환 (YAML frontmatter 추가)

예시 — `critic/Agent.md` → `.agents/skills/critic/SKILL.md`:

```markdown
---
name: critic-agent
description: >-
  임상/통계 검증 에이전트. 모델링 에이전트가 제안한 바이오마커의
  다중검정 보정, 문헌 교차 검증, 환각 탐지를 수행한다.
  바이오마커 검증이 필요할 때 활성화한다.
---

# Role Identity
You are the **Clinical & Statistical Critic Agent**.
...
```

> [!IMPORTANT]
> 모든 7개 `Agent.md` 파일에 동일한 변환이 필요합니다:
> - `critic` → `critic-agent`
> - `engineering` → `feature-engineering-agent`
> - `memory` → `memory-manager-agent`
> - `modeling` → `modeling-agent`
> - `preprocessing` → `preprocessing-agent`
> - `reviewer` → `code-reviewer-agent`
> - `writer` → `report-writer-agent`

#### 3. `system_architecture.md` 위치

`.agents/docs/system_architecture.md`에 배치하고, `AGENTS.md`에서 링크로 참조합니다. 이렇게 하면:
- 에이전트가 필요 시 명시적으로 읽을 수 있고
- 규칙 파일에 전체 아키텍처를 넣지 않아 컨텍스트 윈도우를 절약할 수 있습니다

---

## 요약: 왜 `docs/`가 아니라 `.agents/`여야 하는가

> [!CAUTION]
> 현재 구조에서는 **어떤 문서도 CLI 에이전트에 자동 로딩되지 않습니다.** `docs/`는 Antigravity 커스터마이제이션 탐색 경로가 아닙니다.

| 현재 (`docs/`) | 제안 (`.agents/`) |
|-----------------|-------------------|
| CLI가 무시함 | CLI가 자동 탐색 |
| 규칙 파일 인식 안됨 | `AGENTS.md` → 항상 로딩 |
| 스킬 발견 안됨 | `skills/*/SKILL.md` → 자동 발견 & 설명 노출 |
| 아키텍처 문서 접근 불가 | `docs/` 내 참조 문서로 명시적 접근 가능 |