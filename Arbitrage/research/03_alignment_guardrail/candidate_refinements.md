# Candidate Refinements (Proposal Only)

## Purpose
List potential improvements to reason semantics and guardrail ordering without changing monetization or thresholds.

## Template
- Problem Statement
- Evidence (metrics, examples)
- Proposed refinement (taxonomy/guardrail/log schema)
- Expected impact (semantics, audit clarity)
- Rollout (shadow → controlled → hardening cycle)

## TODO
- Add entries validated by experiments in 04_shadow_experiments.

## Proposed Entries

### 1) Refine "RISK_SCORE_LOW" into partner vs. global thresholds
- Problem Statement
  - "RISK_SCORE_LOW" acts as a catch-all across differing partner/global policies, creating ambiguity.
- Evidence (metrics, examples)
  - High entropy in rejection_entropy_analysis; disagreements in human_vs_system_analysis for borderline cases.
- Proposed refinement
  - Split into "RISK_SCORE_BELOW_PARTNER_THRESHOLD" and "RISK_SCORE_BELOW_GLOBAL_THRESHOLD"; add policy_source field in logs.
- Expected impact
  - Clearer semantics; improved human alignment; reduced ambiguity.
- Rollout
  - Shadow mapping in Reason v2 → controlled validation → hardening.

### 2) Differentiate "DEVICE_UNVERIFIED" vs. "DEVICE_UNKNOWN"
- Problem Statement
  - Single reason conflates lack of verification with lack of identification.
- Evidence
  - Guardrail_impact_analysis shows frequent triggers with low impact clarity; human disagreement on device semantics.
- Proposed refinement
  - New reason "DEVICE_UNKNOWN" when identification fails; keep "DEVICE_UNVERIFIED" for unverified but known devices.
- Expected impact
  - Better audit clarity; improved alignment on device-related rejections.
- Rollout
  - Shadow tagging → controlled checks → hardening spec.

### 3) Guardrail reordering: value limit checks before soft device checks
- Problem Statement
  - Overshadowing seen where device checks precede high-value guardrails.
- Evidence
  - Precedence_check mismatch >5% in high-value cohort; guardrail impact ratio shows value limit is more decisive.
- Proposed refinement
  - Reorder evaluation: apply value limit guardrail earlier; keep outcomes identical (no threshold changes).
- Expected impact
  - Deterministic precedence; more explainable primary reasons.
- Rollout
  - Shadow precedence simulation → controlled rollout → hardening.

### 4) Logging schema addition: snapshot_id, policy_source, seed
- Problem Statement
  - Missing provenance fields hamper reproducibility and audits.
- Evidence
  - Logging_replay experiment shows slower time-to-explanation; determinism harness needs explicit seed/version.
- Proposed refinement
  - Add snapshot_id, policy_source, code_version, env_versions, random_seed to shadow outputs.
- Expected impact
  - Faster audits; robust reproducibility.
- Rollout
  - Shadow-only logging change → controlled → hardening.
