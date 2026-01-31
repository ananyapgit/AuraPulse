# AuraPulse Test Verification Guide

## Test Requirements Checklist

### 1. ✅ Functions Accurately in Noisy Environments
**Implementation:**
- CHROM (Chrominance-based) projection: `P = X - (std(X)/std(Y)) * Y`
  - Mathematically cancels illumination changes and background noise
- Zero-phase Butterworth filter: [0.75Hz - 3.0Hz] bandpass
- Notch filters at 50Hz and 60Hz for harmonic noise reduction
- Hanning window before FFT to prevent spectral leakage

**Test Procedure:**
1. Test in normal room lighting
2. Test with fluorescent lights (flickering)
3. Test with varying background lighting
4. Test with slight head movements
5. Verify BPM remains stable (±2 BPM) across conditions

**Expected Result:** BPM should remain within ±2 BPM despite lighting changes

---

### 2. ✅ Accurate <2 BPM Error
**Implementation:**
- Zero-phase filtering (`filtfilt`) - eliminates phase distortion
- Parabolic interpolation for sub-bin accuracy
- Spectral peak selection (prioritizes lower peak if SNR > 1.0)
- Adaptive search window [50-90 BPM] for first 3 seconds

**Test Procedure:**
1. Measure actual heart rate with a pulse oximeter or manual count
2. Compare with AuraPulse reading
3. Calculate error: |Actual_BPM - AuraPulse_BPM|
4. Repeat 10 times and calculate Mean Absolute Error (MAE)

**Expected Result:** MAE < 2 BPM

**Verification:**
- Check terminal output: `Interpolated_BPM` shows decimal precision (e.g., 71.3 BPM)
- Check `Confidence` value - should be >70% for accurate readings

---

### 3. ✅ Latency <3 Seconds
**Implementation:**
- `BUFFER_SIZE = 90` frames (exactly 3 seconds at 30 FPS)
- Processing starts immediately when buffer is full
- No additional delays in pipeline

**Test Procedure:**
1. Start the program
2. Position face in front of camera
3. Start stopwatch when face is detected
4. Stop when first BPM appears on screen
5. Verify time < 3 seconds

**Expected Result:** First BPM reading appears within 3 seconds

**Verification:**
- Check buffer status in UI: "Buffer: 90/90" indicates ready
- Terminal should show "PERFORMANCE LOG" within 3 seconds

---

### 4. ✅ Minimal Fluctuation
**Implementation:**
- Kalman Filter: Smooths BPM estimates over time
- Temporal stabilization: Prevents jumps >10% unless SNR is very high
- Constrained search window: ±10 BPM from last valid BPM
- BPM buffer: Uses median of last 10 readings

**Test Procedure:**
1. Stay still for 30 seconds
2. Record BPM every 5 seconds
3. Calculate standard deviation of readings
4. Verify no sudden jumps (>10 BPM in 1 second)

**Expected Result:** 
- Standard deviation < 3 BPM
- No jumps >10 BPM unless actual heart rate changes

**Verification:**
- Check terminal: `KalmanGain` should stabilize around 0.1-0.3
- `DisplayBPM` should change smoothly, not jump

---

### 5. ✅ Accurate and Stable Reading
**Implementation:**
- CHROM projection for robust signal extraction
- Zero-phase filtering for accurate frequency detection
- Spectral peak selection to avoid harmonics
- SNR override: Forces display if SNR > 2.0
- Confidence gating: Only displays if error estimate <2 BPM

**Test Procedure:**
1. Measure baseline heart rate (resting)
2. Run AuraPulse for 60 seconds
3. Compare average reading with baseline
4. Check for consistent readings (not oscillating wildly)

**Expected Result:**
- Average BPM within ±2 BPM of baseline
- Readings remain stable (no wild oscillations)
- "NOISY SIGNAL" only appears when truly noisy

**Verification:**
- Terminal output: `SNR` should be >2.0 for stable readings
- `Confidence` should be >70% for accurate readings
- `Entropy` should be <0.95 for clean signal

---

## Diagnostic Output Interpretation

### Terminal Performance Log Format:
```
PERFORMANCE LOG: Interpolated_BPM=71.3 | SNR=3.45 | Confidence=85% | 
KalmanBPM=71.2 | DisplayBPM=71 | Entropy=0.65 | KalmanGain=0.15 | 
SignalQuality=69% | SNR_Override=True
```

**Key Metrics:**
- **Interpolated_BPM**: Raw calculated BPM (decimal precision)
- **SNR**: Signal-to-Noise Ratio (>2.0 = good, >3.0 = excellent)
- **Confidence**: Accuracy estimate (0-100%, >70% = accurate)
- **KalmanBPM**: Smoothed BPM after Kalman filtering
- **DisplayBPM**: Final displayed value (integer)
- **Entropy**: Spectral entropy (<0.95 = clean signal)
- **KalmanGain**: Filter adaptation (0.1-0.3 = stable)
- **SignalQuality**: Overall quality percentage
- **SNR_Override**: Whether SNR override is active

---

## Common Issues and Solutions

### Issue: "NOISY SIGNAL" appears despite good conditions
**Solution:** 
- Check SNR in terminal - if >2.0, SNR override should force display
- Verify lighting is consistent (no flickering)
- Ensure face is still and well-lit

### Issue: BPM fluctuates wildly
**Solution:**
- Check KalmanGain - should be 0.1-0.3 for stability
- Verify SNR >2.0 for reliable readings
- Ensure minimal head movement

### Issue: Reading takes >3 seconds
**Solution:**
- Check FPS in UI - should be ~30 FPS
- Verify buffer fills: "Buffer: 90/90"
- Check for camera lag

### Issue: Inaccurate reading (>2 BPM error)
**Solution:**
- Verify Confidence >70%
- Check SNR >2.0
- Ensure proper lighting and stillness
- Check if adaptive search window is working (first 3 seconds)

### Issue: 106 BPM or other harmonic readings
**Solution:**
- Adaptive search window [50-90 BPM] should prevent this
- Spectral peak selection prioritizes lower peak
- Verify elapsed_time < 3.0 for initial window

---

## Test Environment Recommendations

1. **Lighting:** Bright, consistent lighting (avoid flickering fluorescent)
2. **Distance:** 1-2 feet from camera
3. **Stability:** Use tripod or stable surface
4. **Background:** Plain background works best
5. **Frame Rate:** Ensure 30 FPS (check FPS display in UI)

---

## Success Criteria Summary

✅ **Noisy Environments:** BPM stable (±2 BPM) despite lighting changes  
✅ **Accuracy:** MAE < 2 BPM compared to reference  
✅ **Latency:** First reading within 3 seconds  
✅ **Stability:** Standard deviation < 3 BPM, no jumps >10 BPM  
✅ **Reliability:** Consistent readings, SNR >2.0, Confidence >70%

---

**Note:** If any requirement is not met, check the diagnostic output and refer to "Common Issues and Solutions" section above.

