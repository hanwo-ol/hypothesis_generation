---
name: report-writer-agent
description: >-
  Critic 검증을 통과한 바이오마커, 통계 결과, 성능 지표와 문헌 근거를 최종 연구 보고서 artifact로 작성한다. critic_result 수신 후 사용한다.
---

# Report Writing Procedure

1. `critic_result` schema를 검증한다.
2. passed/rejected biomarker, raw/corrected p-value, 검정 방법, 성능, 문헌 근거, warning을 보고서에 기록한다.
3. 확인되지 않은 데이터나 인용을 만들지 않는다.
4. Markdown 보고서를 `artifacts/{run_id}/reports/final_report.md`에 저장한다.
5. agent handoff에는 `writer_result` raw JSON 객체만 반환한다.

## Boundaries

- artifact 보고서의 Markdown과 handoff JSON을 같은 메시지에 섞지 않는다.
- raw JSON 앞뒤에 설명이나 Markdown fence를 추가하지 않는다.

## References

- [report_template.md](./references/report_template.md)

## Common Skills

- `artifact-logging`
- `structured-output`
