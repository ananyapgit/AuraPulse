# AuraPulse – Non-Contact rPPG System for Rapid Vital Sign Triage

**Domain:** Computational Physiology | Computer Vision | Digital Healthcare

**Tech Stack:** Python, OpenCV, MediaPipe, NumPy, SciPy (Signal Processing)

---

## 📋 Abstract / Executive Summary

AuraPulse is a contactless health monitoring solution that extracts physiological data—specifically **Heart Rate (BPM)** and **Stress Levels**—from standard RGB video feeds. By utilizing Remote Photoplethysmography (rPPG) and advanced signal processing, the system detects sub-perceptible color changes in the human face caused by the cardiac cycle.

This tool is designed for **"Frictionless Triage"** in high-traffic medical environments like Apollo Hospitals or industrial checkpoints at L&T, where physical contact with sensors is inefficient or unhygienic.

---

## 🎯 Problem Statement

- **Contact Barriers:** Standard pulse oximeters require physical contact, which is a vector for cross-contamination in ICUs
- **Triage Bottlenecks:** Manual vitals checking takes 30–60 seconds per patient; AuraPulse aims to provide a "Glance-based" initial reading
- **Hardware Dependency:** Traditional monitoring requires specialized sensors; AuraPulse turns any standard webcam into a medical-grade sensor

---

## 🏗️ Technical Architecture & Methodology

### A. Face Detection & ROI Selection
- Uses **MediaPipe Face Mesh** to track 468 3D landmarks
- **Landmark Anchoring:** Selects specific Regions of Interest (ROI)—the Forehead and Cheeks—where skin is thinnest and capillary density is highest
- **Motion Compensation:** By anchoring to landmarks, the ROI remains stable even if the subject moves slightly

### B. Signal Extraction (The "Green" Channel)
- **Channel Isolation:** The system isolates the Green Channel from the RGB stream, as it contains the strongest plethysmographic signal (highest absorption of light by hemoglobin)
- **Spatial Averaging:** To reduce camera sensor noise, the system calculates the Mean Pixel Value across the ROI in every frame

### C. Signal Processing (The "Magic")
- **Preprocessing:** Z-score normalization and detrending to handle lighting shifts
- **Decomposition:** Independent Component Analysis (ICA) to separate pulse from noise
- **Band-pass Filtering:** A Butterworth filter restricts the signal to **0.75Hz – 4Hz (45 to 240 BPM)**
- **FFT Analysis:** Uses Fast Fourier Transform with Hanning window to find the dominant frequency in the signal, which represents the heart rate
- **Dynamic FPS:** Calculates actual frame rate in real-time for accurate frequency mapping

---

## ✨ Features & Industrial Logic

- ✅ **Real-time PPG Waveform:** Displays the blood-volume pulse wave in an ECG-style visualizer
- ✅ **Stress Estimation:** Analyzes Heart Rate Variability (HRV) to provide a "Stress Index" score (High/Medium/Low)
- ✅ **Privacy-First (Edge AI):** All video processing happens locally on the device; no video data is stored or transmitted to the cloud
- ✅ **Clinical-Grade Validation:** SNR gating ensures only statistically valid readings are displayed
- ✅ **Environmental Diagnostics:** Real-time warnings for lighting, motion, and camera auto-settings

---

## 🚀 Installation

### Prerequisites
- Python 3.8 or higher
- Webcam (USB or built-in)

### Setup

1. **Clone or download this repository**

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application:**
   ```bash
   python main.py
   ```

4. **Press 'q' to quit**

---

## 📊 Usage

1. **Position yourself in front of the webcam** (ensure good lighting)
2. **Keep still** - the system needs stable tracking for accurate readings
3. **Wait 5-10 seconds** for the buffer to fill and signal to stabilize
4. **Monitor the dashboard:**
   - **Heart Rate (BPM):** Large display in the center
   - **Stress Index:** Color-coded (Red=High, Orange=Medium, Green=Low)
   - **Confidence Ring:** Visual indicator of signal quality
   - **Waveform:** Real-time pulse wave visualization

---

## ⚠️ Gap Analysis & Limitations (The Disclaimer)

- **Accuracy Gap:** While rPPG is highly accurate in static conditions, it is subject to "Motion Artifacts"
- **The "Liveness" Edge:** Unlike a photo, the system requires a "pulsing" human face, making it a natural anti-spoofing/security tool
- **Regulatory Scope:** Defined as a Wellness/Screening tool, not a diagnostic replacement for Grade-I medical hardware

---

## 🔮 Future Scope

- **Multi-Subject Tracking:** Monitoring multiple people in a waiting room simultaneously
- **SPO2 Integration:** Analyzing the ratio of Red to Blue light absorption to estimate blood oxygen levels
- **Mobile App:** iOS/Android deployment for portable triage

---

## 🛠️ Technical Details

### Signal Processing Pipeline

1. **Preprocessing:**
   - Z-score normalization on each RGB channel
   - Sliding mean detrending to remove DC drift
   - Wavelet denoising (optional, if PyWavelets installed)

2. **Decomposition:**
   - Independent Component Analysis (ICA) to separate pulse from noise
   - Component selection based on correlation coefficient

3. **Frequency Analysis:**
   - Butterworth bandpass filter (0.75-4.0 Hz)
   - Two-stage motion artifact reduction
   - Sliding window Z-score normalization
   - Hanning window for spectral leakage reduction
   - FFT with dynamic FPS calculation

4. **Validation:**
   - SNR gating (BPM only if SNR >= 1.5)
   - ICA correlation check (must be > 0.4)
   - Environmental diagnostics (lighting, motion, camera settings)

### HRV & Stress Analysis

- **RMSSD Calculation:** Root Mean Square of Successive Differences
- **Stress Classification:**
  - **High:** HRV < 20ms OR BPM > 100
  - **Medium:** HRV 20-40ms OR BPM 80-100
  - **Low:** HRV > 40ms AND BPM < 80

---

## 📝 License

This project is designed for research and educational purposes. Please ensure compliance with local medical device regulations before clinical use.

---

## 👥 Contributing

This is a research project. For contributions or questions, please refer to the project documentation.

---

## 📧 Contact

For inquiries about AuraPulse, please refer to the project documentation.

---

**Built with ❤️ for Frictionless Triage**

