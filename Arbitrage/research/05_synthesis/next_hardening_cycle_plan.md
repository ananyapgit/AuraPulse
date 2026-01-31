# Next Hardening Cycle Plan

## Summary
Outline proposed semantic refinements validated by research.
## Changes (Proposal Only)
- Taxonomy: <entries to refine>
- Guardrails: <ordering/efficiency proposals>
- Logging: <fields to add/remove for clarity>
## Impact
Audit clarity, determinism enforcement, human alignment—no monetization changes.
## Rollout
Shadow → controlled → merge into hardening cycle, with full audit trail.
## TODO
Attach experiment references and success criteria.

## Prioritized Proposals
1) Split risk score semantics: partner vs. global thresholds.
2) Differentiate device reasons: unverified vs. unknown.
3) Guardrail reordering: prioritize value limit before soft device checks.
4) Extend logging schema: snapshot_id, policy_source, code/env versions, random_seed.

## Entry Criteria
- Shadow experiments show:
  - Reduced ambiguity (entropy ↓ ≥20% for targeted reasons).
  - Alignment improvement (kappa ≥0.7; per-reason P/R ≥0.75).
  - Guardrail impact ratio ≥10% in affected cohorts or redundancy identified.
  - Determinism maintained (0% violation on frozen snapshots).

## Exit Criteria
- Controlled run confirms:
  - No changes to monetization outcomes or thresholds.
  - Primary reason distribution shifts align with proposals (explainability ↑).
  - Audit replay accuracy ≥95%; time-to-explanation ↓ 25%.

## Risks
- Semantic drift: users interpret refined reasons as behavior change.
- Over-segmentation: taxonomy growth increases maintenance cost.
- Logging volume: added fields increase storage; mitigated by compression/rotation.

## Rollback Plan
- Feature flags for refined taxonomy and guardrail ordering.
- Versioned logging schema; ability to emit legacy format in parallel.
- Immediate revert to prior reason mapping if alignment metrics degrade or audit clarity falls.

## References
- Link to semantic audit outputs (entropy/mismatch tables).
- Link to alignment confusion matrix and P/R tables.
- Link to guardrail impact classification.
- Link to determinism harness results and environment manifests.
