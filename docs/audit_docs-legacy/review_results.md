# 문서 검토 결과

## 이전 지적 사항 반영 여부

| 지적 사항 | 반영 여부 | 근거 |
|-----------|-----------|------|
| 루프 제어 로직 (재시도 카운터, 회귀 트리거, 종료 조건) | 반영됨 | [modeling/SKILL.md:L27-43](file:///c:/Users/11015/harness/.agents/skills/modeling/SKILL.md#L27) — Step 3, Step 4에 `retry_count`, `max_retry` 비교, Human-in-the-Loop 전환 절차 추가. [critic/SKILL.md:L26-31](file:///c:/Users/11015/harness/.agents/skills/critic/SKILL.md#L26) — Step 4에 동일한 루프 제어 추가. |
| Decision Log 스키마 | 반영됨 | [io_schemas.md:L138-155](file:///c:/Users/11015/harness/.agents/docs/io_schemas.md#L138) — 섹션 7에 `loop_id`, `iteration`, `source_agent`, `decision`, `reason`, `timestamp` 필드 정의. |
| Decision Log 저장 절차 | 반영됨 | [artifact-logging/SKILL.md:L20-21](file:///c:/Users/11015/harness/.agents/skills/artifact-logging/SKILL.md#L20) — Step 4로 `decision_log.jsonl` append 절차 추가. |
| 상태 전이 다이어그램 | 반영됨 | [system_architecture.md:L61-81](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L61) — Mermaid stateDiagram-v2로 전체 루프 시각화. |
| config 참조 (하드코딩 제거) | 반영됨 | 각 SKILL.md에서 `harness_config.yaml`의 키 경로를 명시적으로 참조 (예: `thresholds.missing_rate_halt`, `modeling.cv_strategy`). |

전반적으로 이전에 지적한 핵심 누락 사항이 모두 반영되었습니다.

---

## 남은 개선점

### 1. `decision_log.jsonl`의 저장 경로 미정의

[artifact-logging/SKILL.md:L21](file:///c:/Users/11015/harness/.agents/skills/artifact-logging/SKILL.md#L21)에서 `decision_log.jsonl`에 기록한다고 명시했으나, **어느 디렉토리에 저장하는지** 경로가 없습니다. `system_architecture.md`에서 언급하는 `06_Artifacts_and_Logs` 디렉토리와의 관계도 불명확합니다.

제안: artifact-logging SKILL.md에 저장 경로 규칙을 추가합니다.
```
저장 경로: `artifacts/{run_id}/decision_log.jsonl`
```

---

### 2. `retry_count`의 초기화 시점 모호

[modeling/SKILL.md:L28](file:///c:/Users/11015/harness/.agents/skills/modeling/SKILL.md#L28)에서 `retry_count_review`를 "0으로 초기화한다"고 했으나, **성능 미달로 engineering에서 돌아온 2라운드에서도 0으로 리셋하는지** 명확하지 않습니다.

- 코드 리뷰 카운터는 **매 모델링 시도마다 리셋**하는 것이 합리적 (새 코드니까)
- 성능 미달 카운터는 **파이프라인 시작부터 누적**하는 것이 합리적

현재 문서에서는 이 구분이 없습니다.

---

### 3. Critic → Modeling 회귀 시 전달 페이로드 미정의

[critic/SKILL.md:L31](file:///c:/Users/11015/harness/.agents/skills/critic/SKILL.md#L31)에서 "modeling-agent로 회귀하여 새로운 변수 선택을 요구한다"고 했으나, **어떤 데이터를 보내는지** io_schemas.md에 해당 Handoff가 없습니다.

현재 io_schemas.md에 정의된 Handoff:
- Handoff 4: modeling → critic (정방향만 존재)
- Handoff 3b: reviewer → modeling (리뷰 결과만)

**기각 회귀 Handoff** 스키마가 필요합니다. 기각된 변수 목록과 페널티 정보를 전달해야 modeling 에이전트가 차순위 변수를 탐색할 수 있습니다.

---

### 4. Engineering ← Modeling 회귀 시 전달 페이로드도 미정의

[modeling/SKILL.md:L43](file:///c:/Users/11015/harness/.agents/skills/modeling/SKILL.md#L43)에서 "engineering-agent로 회귀하여 새로운 변수 생성을 요청한다"고 했으나, 역시 io_schemas.md에 **역방향 Handoff**가 없습니다.

현재 정의된 방향: `engineering → modeling` (정방향만)
필요한 추가: `modeling → engineering` (성능 미달 회귀 시)

---

### 5. Mermaid 다이어그램에 `max_retry` 초과 시 Human-in-the-Loop 분기 미표현

[system_architecture.md:L63-81](file:///c:/Users/11015/harness/.agents/docs/system_architecture.md#L63)의 상태 전이 다이어그램에는 3개의 루프가 표현되어 있으나, **재시도 초과 시 HALT/Human 전환 경로**가 빠져 있습니다. SKILL.md 본문에는 있으나 다이어그램과 불일치합니다.

---

## 요약

| 상태 | 개수 | 내용 |
|------|------|------|
| 반영 완료 | 5건 | 루프 제어, Decision Log 스키마/저장, 상태 다이어그램, config 참조 |
| 남은 개선점 | 5건 | 저장 경로, 카운터 리셋 규칙, 역방향 Handoff 2개, 다이어그램 HALT 분기 |

5건 모두 문서 수준의 보완이고, 구조적 재설계는 불필요합니다.
