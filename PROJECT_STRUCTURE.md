# AuraPulse Project Structure

```
AuraPulse/
│
├── main.py                 # Main application file (Clinical-Grade rPPG System)
├── requirements.txt        # Python dependencies
├── README.md              # Project documentation
├── .gitignore             # Git ignore rules
├── PROJECT_STRUCTURE.md   # This file
│
└── src/                   # Source code directory (legacy/backup)
    └── main.py            # Older version (can be removed)
```

## File Descriptions

### main.py
The primary application file containing:
- MediaPipe Face Mesh initialization
- ROI detection and tracking
- Signal processing pipeline (Preprocessing → ICA → FFT)
- HRV and Stress Index calculation
- Real-time UI rendering
- Diagnostic trace output

### requirements.txt
Lists all Python dependencies:
- Core: opencv-python, mediapipe, numpy, scipy
- Optional: PyWavelets, scikit-learn

### README.md
Complete project documentation including:
- Abstract and problem statement
- Technical architecture
- Installation instructions
- Usage guide
- Limitations and future scope

## Key Features

1. **Signal Processing Pipeline:**
   - Preprocessing: Z-score normalization + detrending
   - Decomposition: ICA to separate pulse from noise
   - Frequency Analysis: FFT with Hanning window

2. **Validation:**
   - SNR gating (BPM only if SNR >= 1.5)
   - ICA correlation check (> 0.4)
   - Environmental diagnostics

3. **Stress Analysis:**
   - HRV (RMSSD) calculation
   - Stress Index (High/Medium/Low)

4. **UI Components:**
   - Real-time BPM display
   - Stress Index indicator
   - Confidence ring
   - PPG waveform visualization
   - Diagnostic warnings

## Running the Application

```bash
python main.py
```

Press 'q' to quit.

