# Leakage Patterns Catalog

반드시 반려할 패턴:

1. 전체 데이터로 scaler, imputer, outlier threshold 또는 feature selector를 fit한다.
2. inference partition을 model/feature/hyperparameter 선택에 사용한다.
3. 동일 환자 또는 세션이 둘 이상의 partition에 포함된다.
4. 미래 시점이 과거 예측의 feature 또는 fit 통계에 포함된다.
5. 서로 겹치는 window가 partition 경계를 넘어간다.
6. split 경계의 purge gap보다 가까운 window를 유지한다.
7. target 또는 target으로부터 직접 파생된 값을 feature에 사용한다.
8. feature engineering 후 임의 row split을 수행한다.

필수 승인 근거:

- `split_manifest_path`가 존재하고 schema를 통과한다.
- `patient_sets_disjoint`, `time_order_preserved`, `boundary_windows_purged`가 모두 true다.
- preprocessing transform은 discovery/training partition에서만 fit한다.
- inference partition은 Critic 통계 검정 전까지 봉인한다.
