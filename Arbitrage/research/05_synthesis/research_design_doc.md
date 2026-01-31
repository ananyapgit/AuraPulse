# Research Design Doc

## Context
Summarize hardened system guarantees, taxonomy, guardrails, launch validator status.
## Questions
Q1: Ambiguities in rejection semantics; Q2: Human vs system alignment; Q3: Guardrail impact.
## Hypotheses
H1: Diagnostic scoring reveals mis-calibration; H2: Alignment gaps concentrated in few reasons; H3: Some guardrails are redundant.
## Methodology
Datasets S1–S3; offline notebooks; shadow experiments; strict auditability.
## Risk & Constraints
No changes to monetization or thresholds; reversible, audit-first approach.
## TODO
Fill in detailed procedures and data sources.

## Shadow Output Validation
Define correctness for shadow outputs and determinism logs.

- shadow_reasons.json
  - Schema: deal_id (string), production_primary_reason (string), shadow_primary_reason (string), shadow_secondary_reasons (array), shadow_score (number), timestamp (ISO-8601 string), notes (string optional).
  - Determinism: Given frozen inputs and fixed code/version, reruns yield identical JSON content (byte-for-byte or normalized field-wise equality).
  - Traceability: Each entry must be traceable to S1/S2 deal_id with production_primary_reason matching input; optional inclusion of snapshot_id/version for audit.
  - Integrity checks: No missing fields, no null primary reasons, timestamp present and valid; one entry per input deal_id; no duplicates.
  - Cross-field checks: If shadow_primary_reason differs from production_primary_reason, shadow_secondary_reasons must include rationale tags or conditions.
  - Failure modes: Schema drift, missing entries, duplicate deal_ids, invalid timestamps, mismatch with production_primary_reason from inputs, empty arrays for required fields.

- determinism_log.csv
  - Columns: deal_id, run_index, primary_reason, secondary_reasons, timestamp, notes.
  - Determinism: For identical inputs, primary_reason must be identical across runs; run_index increments monotonically; timestamps valid ISO-8601; secondary_reasons stable when logic unchanged.
  - Traceability: deal_id must map to S1/S2; include optional snapshot_id/version in notes for audit linkage.
  - Failure modes: Inconsistent primary_reason across runs, missing rows for some deal_ids, non-monotonic run_index, malformed CSV, invalid timestamps.

## Semantic Audit Plan
Notebook-driven analyses with explicit metrics, outputs, and red flags.

- rejection_entropy_analysis.ipynb
  - Metrics: Per-reason count; entropy H over underlying_conditions_json per reason; top-k underlying conditions; ambiguous bucket ratio = entropy / log(N_conditions).
  - Outputs: CSV/JSON summary per reason (count, entropy, top conditions), ranked list of ambiguous reasons, plots if needed.
  - Red flags: High entropy (e.g., H > 2.0), reasons with >30% of all rejections but diffuse conditions, catch-all labels appearing in top ambiguous list.

- precedence_check.ipynb
  - Metrics: Precedence mismatch rate (% of deals where chosen production_primary_reason ≠ highest-priority applicable failure from underlying_conditions); multi-failure prevalence (|conditions| > 1); overshadowing frequency (lower-priority reasons selected when higher-priority exists).
  - Outputs: Table of mismatches with example deal_ids; distribution of |conditions|; summary of overshadowed vs. dominant reasons.
  - Red flags: Mismatch rate >5%; frequent overshadowing involving safety-critical reasons; large multi-failure clusters with inconsistent precedence resolution.

## Alignment & Guardrail Evaluation
Define quantitative alignment and guardrail impact rules.

- human_vs_system_analysis.ipynb
  - Metrics: Primary reason agreement (%), confusion matrix over taxonomy, Cohen’s kappa, per-reason precision/recall vs. human labels, top-k disagreement pairs.
  - Outputs: Agreement summary, confusion matrix visualization, per-reason P/R table, examples of disagreements with deal_ids.
  - Red flags: Kappa <0.6; specific reasons with precision or recall <0.7; systematic bias toward catch-all reasons.

- guardrail_impact_analysis.ipynb
  - Metrics: Firing frequency per guardrail; impact ratio (% cases where guardrail changed selected primary reason or avoided unsafe selection); theoretical acceptance delta (shadow-only); redundancy score (fires often but rarely changes anything).
  - Outputs: Guardrail classification (high-impact, soft-impact, redundant), ranked list with counts and impact ratios, candidate proposals.
  - Justification rule: Propose reordering or consolidation if impact ratio ≥10% in affected cohort or if redundancy score is high with measurable audit overhead; do not change monetization.
  - Red flags: High firing frequency with near-zero impact; contradictory guardrails triggering simultaneously.

## Determinism & Reproducibility Contract
Guarantees, expectations, logging requirements, and known breakers.

- Determinism guarantees
  - One frozen deal snapshot → one reproducible shadow output (reason + secondary reasons + score) across reruns with identical environment, code, and seeds.
  - determinism_log.csv entries remain identical for the same inputs and configuration aside from run_index/timestamp.
- Replay expectations
  - Replaying S1/S2 snapshots yields identical shadow_reasons.json and determinism_log.csv contents; differences must be attributable to deliberate version changes recorded in logs.
- Logging requirements
  - Include: deal_id, production_primary_reason, snapshot_id or dataset tag, code version/hash, environment info (Python version, lib versions), fixed random seed (if used).
  - Timestamps must be ISO-8601; any data transform documented; keep hashes of input rows for forensic trace.
- Breakers of reproducibility
  - Unpinned library versions; non-deterministic iteration order; time-dependent logic; missing or variable seeds; hidden external calls; schema drift in inputs.

## Execution Notes
- Offline/shadow only; no production thresholds or logic modified.
- All outputs stored alongside inputs and include deal_id for traceability.
