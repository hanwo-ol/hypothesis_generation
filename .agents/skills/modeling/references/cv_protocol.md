# Cross-Validation Protocol

- `split_manifest.json`에 정의된 환자·시간 partition을 변경하지 않는다.
- discovery partition 내부에서만 Group Time-Series CV를 수행한다.
- model_selection partition은 feature/hyperparameter 후보의 최종 선택에 한 번 사용한다.
- inference partition은 Critic 단계 전까지 열지 않는다.
- 동일 환자 또는 세션이 fold 간 겹치지 않게 한다.
- purge gap 안의 인접·중첩 window를 반대 fold에 배치하지 않는다.
- scaler, imputer, selector는 각 training fold에서만 fit한다.
