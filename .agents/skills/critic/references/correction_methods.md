# Correction Methods
다중검정 보정 선택 기준:
- k <= `correction_switch_k`: Bonferroni Correction (보수적)
- k > `correction_switch_k`: Benjamini-Hochberg FDR (발견력 유지)