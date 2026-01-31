# Reproducibility Notes

- How to rerun:
  - Install dependencies: pip install -r requirements.txt
  - Run: python app/main.py
  - Wait 20 seconds for the measurement window and definitive BPM lock
  - Logs and artifacts are written under logs/ and docs/
- Determinism:
  - Ground truth markers and session_id timestamps identify runs
  - Session metadata records OS, Python version, camera FPS, resolution, ROI, algorithm, bandpass, window length, stabilization
- Expected variability:
  - Moderate across sessions due to motion, lighting, and camera auto-settings
  - Confidence and SQI should track quality; forced_output increases when signal is poor
- Compare runs:
  - Use logs/metrics_summary.csv and per-window research CSV
  - Generate estimator_reliability_summary.csv, estimator_error_diagnostics.csv, accuracy_report.csv via utils/metrics.py --research
- Metrics to watch:
  - MAE vs ground truth, pct within ±5 BPM
  - BPM jitter (std), confidence correlation with error
  - Forced output rate

