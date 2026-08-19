# Statistical Validation Protocol

## Independence

- Modeling의 feature 선택에 사용하지 않은 validation partition만 사용한다.
- `split_manifest_path`에서 partition 목적이 `inference`인지 확인한다.
- 환자 또는 세션을 분석 단위로 사용하고 window를 독립 표본으로 간주하지 않는다.

## Test plan

- 검정 방법은 데이터 확인 전에 feature type과 target type으로 결정한다.
- 이진 target과 연속 feature의 기본 검정은 Mann-Whitney U이다.
- 사전 정의된 가정을 충족한 경우에만 Welch t-test를 사용할 수 있다.
- 검정 방법을 결과에 따라 바꾸지 않는다.
- p-value와 함께 검정 방법 및 그룹별 표본 수를 기록한다.

## Multiple testing family

- correction family는 Modeling이 해당 iteration에서 전달한 전체 `selected_features`이다.
- 유의하지 않은 feature를 제거한 뒤 correction을 다시 계산하지 않는다.
- k가 `critic.correction_switch_k` 이하이면 Bonferroni, 초과이면 Benjamini-Hochberg FDR을 적용한다.

## Halt conditions

- validation data, target, patient ID, time, split manifest 중 하나라도 없으면 중단한다.
- discovery와 inference partition이 겹치면 중단한다.
- 동일 환자가 두 partition에 있거나 purge 규칙이 위반되면 중단한다.
