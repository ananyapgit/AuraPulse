Baseline rPPG System Overview

Goal
- Estimate heart rate from a 2D RGB webcam with ~5–6 BPM MAE after 20 seconds.

Methods
- POS (Wang et al.) and CHROM (de Haan) projections on mean RGB from forehead and cheek ROIs.
- Detrend, normalize, bandpass 0.7–4.0 Hz.
- Frequency-domain HR estimation via FFT and Welch PSD; autocorrelation as secondary check.

Noise Sources
- Motion (global and local facial movement).
- Illumination changes and flicker.
- Facial muscle dynamics and expression changes.
- Camera auto-exposure and gain.

Stabilization
- Rolling median/exponential smoothing on BPM estimates.
- Peak tracking across windows; penalize sudden jumps unless strongly supported.
- Consensus across FFT/PSD/autocorr with conditioned weights.

Why POS/CHROM
- Classical, widely used, and validated in public rPPG implementations.
- Robust under indoor lighting and moderate motion with proper stabilization.

Accuracy Expectation
- 5–6 BPM MAE under moderate conditions using a 30 FPS RGB webcam is realistic and acceptable.
