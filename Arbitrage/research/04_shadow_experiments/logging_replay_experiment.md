# Experiment: Logging Replay Audit
## Goal
Assess whether current logs enable external reviewers to reconstruct decisions offline.
## Inputs
rejection_audit.log, failure_test_execution_log.csv, launch_validation_report.json
## Procedure
Shadow/offline only. Provide logs and taxonomy docs to reviewers; collect reconstructions.
## Metrics
log_replay_accuracy, time_to_explanation, qualitative feedback.
## Expected Outcome
High replay accuracy (≥95%); clear gaps identified for next hardening cycle.
## Notes / Risks
No production changes. Focus on audit clarity.

