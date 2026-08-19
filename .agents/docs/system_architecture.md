# Antigravity Native Research Harness Architecture

## Runtime model

Antigravity CLI가 역할 오케스트레이터다. 저장소 규칙·스킬·스키마가 실행 명세를 제공하고 `harness_runtime`이 상태 전이, 실행, semantic validation과 artifact commit을 집행한다. 외부 Python 에이전트 프레임워크는 사용하지 않는다.

## Entry and identity

- 새 복제본 최초 등록: `agy --new-project`
- 각 하네스 대화 세션: `agy`
- 새 연구: bootstrap에서 새 `run_id`
- 기존 연구: `python -m harness_runtime resume --run-id <run_id>`

Antigravity conversation ID와 harness `run_id`는 독립적이다. conversation history는 상태 원본이 아니다.

## Roles

1. Preprocessing
2. Feature Engineering
3. Modeling and Selection
4. Code Reviewer
5. Clinical and Statistical Critic
6. Memory Manager
7. Report Writer

공통 스킬은 PHI guard, artifact logging, structured output이다.

## State flow

```mermaid
stateDiagram-v2
    [*] --> Bootstrap
    Bootstrap --> Human_In_The_Loop : Missing/invalid input
    Bootstrap --> Preprocessing : Valid input + run state
    Preprocessing --> Human_In_The_Loop : Missing rate / PHI / schema failure
    Preprocessing --> Engineering : Cleaned partitions
    Engineering --> Modeling : Features + provenance
    Modeling --> Reviewer : Review request
    Reviewer --> Modeling : Reject below retry limit
    Reviewer --> Human_In_The_Loop : Retry exhausted
    Reviewer --> Execution : Approve
    Execution --> Engineering : AUC below threshold
    Execution --> Human_In_The_Loop : Retry exhausted / execution failure
    Execution --> Critic : AUC threshold passed
    Critic --> Modeling : Rejected biomarkers below retry limit
    Critic --> Human_In_The_Loop : Retry exhausted
    Critic --> Writer : Valid biomarkers
    Writer --> Completed
    Human_In_The_Loop --> Bootstrap : Provide missing input
    Human_In_The_Loop --> Preprocessing : Resume checkpoint
    Human_In_The_Loop --> Modeling : Resume checkpoint
    Human_In_The_Loop --> [*] : Abort
    Completed --> [*]
```

## Global state

`artifacts/{run_id}/state/run_state.json`이 상태의 단일 원본이다. 대화 기억만으로 상태나 retry counter를 복원하지 않는다.

Main Orchestrator는 전이를 요청하며 `harness_runtime`만 다음 값을 변경한다.

- current state and status
- code review, performance, critic counters
- checkpoint and human-required reason
- artifact root and provenance

## Data split and inference

Preprocessing은 transform fit 전에 환자·시간 기준 split을 고정한다.

- discovery: feature와 model 학습
- model_selection: 후보 선택과 성능 gate
- inference: Critic의 독립 통계 검정

환자 집합은 겹치지 않고 시간 순서를 유지하며 중첩 window는 split 경계에서 purge한다.

## Retry lifecycle

세 counter는 새 run에서 한 번만 0으로 초기화한다. 실패 후 증가시키고 `counter >= max_retry`이면 Human-in-the-Loop로 전환한다. 코드 수정, reverse handoff 또는 새 대화 세션 시작으로 reset하지 않는다.

## Execution sandbox

승인된 분석 코드만 격리된 Python subprocess에서 실행한다.

- timeout: 10분
- 외부 네트워크: 기본 차단
- writable path: 현재 `artifacts/{run_id}`
- stdout, stderr, exit code와 environment snapshot 기록

## Artifact paths

- state: `artifacts/{run_id}/state/run_state.json`
- split: `artifacts/{run_id}/data/split_manifest.json`
- cleaned data: `artifacts/{run_id}/data/cleaned.csv`
- features: `artifacts/{run_id}/data/features.csv`
- code: `artifacts/{run_id}/code/`
- model: `artifacts/{run_id}/models/`
- decision log: `artifacts/{run_id}/decision_log.jsonl`
- report: `artifacts/{run_id}/reports/final_report.md`
- hashes: `artifacts/{run_id}/manifest.sha256`

## Machine-readable contracts

- primary handoff: `../schemas/handoff.schema.json`
- run state: `../schemas/run_state.schema.json`
- split manifest: `../schemas/split_manifest.schema.json`
- auxiliary events: `../schemas/auxiliary.schema.json`
- stage receipt: `../schemas/stage_receipt.schema.json`
- session-independent resume: `../schemas/resume_context.schema.json`

Schema validation 실패 시 다음 상태로 전이하지 않는다.
