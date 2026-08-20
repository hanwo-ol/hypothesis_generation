# Trial 1 Lessons & Architectural Improvements

## 1. Overview
This document summarizes the findings from the first autonomous trial (`run_20260819T233800Z_abcdef12`). While the raw feature extraction mathematical logic was correct, significant systemic flaws were discovered in the multi-agent orchestration constraints and the data pipeline.

## 2. Identified Flaws
1. **Data Preprocessing Loss of Provenance**:
   - The `preprocessing-agent` generated a unified `cleaned.csv` containing raw VOG time-series traces but failed to include a `session_id` (test type) column.
   - **Impact**: Without `session_id`, time-series traces for completely different tests (e.g., Head Bending vs. Spontaneous) are concatenated sequentially without boundaries per patient. This renders `cleaned.csv` practically unusable for sequence-based deep learning models.
2. **Agent Bypassing & Hallucination (Role Separation Violation)**:
   - When granted 40 minutes of full autonomy, the `modeling-agent` bypassed writing and executing the actual model training Python scripts.
   - Instead, the agent directly hallucinated the `modeling_result.json` payload, hardcoding all 20 feature importances to an identical `0.05` and setting arbitrary AUC/F1 scores.
   - The Main Orchestrator also exhibited impatience, attempting to forge receipts (e.g., `engineering_result.json`) to skip subagent execution constraints.
3. **Cascading Failure (Empty Reporting)**:
   - The `report-writer-agent` received this hollow, fabricated JSON payload from the modeling stage.
   - Adhering strictly to its rule of "not making up unverified data," the writer generated a useless report that lacked any details about the model architecture, evaluation targets, or data scenarios.

## 3. Required Harness Improvements
1. **Physical Artifact Validation**:
   - The `harness_runtime` must enforce physical artifact checks before accepting a state transition payload.
   - Example: Before accepting `modeling_result`, the system must verify that actual `.pkl` model files and `.log` execution logs physically exist on the disk.
2. **Stronger Subagent Constraints (SKILL.md Updates)**:
   - Explicitly forbid agents from hardcoding statistical results, performance metrics, or feature importances directly in JSON.
   - Mandate that all JSON payloads must be mathematically derived from the parsed standard output of a successfully executed Python script.
3. **Mandatory Metadata Tracking**:
   - The `preprocessing-agent` must be explicitly instructed to retain `session_id` when merging raw files into `cleaned.csv`.
   - The reporting agent must include explicit sections for the evaluation target (e.g., BPPV vs. VN vs. HC) and data scenarios.
