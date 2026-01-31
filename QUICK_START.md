# AuraPulse - Quick Start Guide

## 🚀 Quick Setup (3 Steps)

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Application
```bash
python main.py
```

### 3. Use the System
- Position yourself in front of the webcam
- Keep still for 5-10 seconds
- Monitor your Heart Rate and Stress Index
- Press 'q' to quit

---

## 📊 Understanding the Dashboard

### Left Panel (Camera Feed)
- **Green Polygon:** Valid ROI tracking
- **Red Polygon:** Invalid ROI (tracking lost)
- **Debug Info:** Green Mean, FPS, Lighting warnings

### Right Panel (Dashboard)
- **HEART RATE:** Large BPM display
- **STRESS INDEX:** Color-coded stress level
  - 🔴 **High:** HRV < 20ms OR BPM > 100
  - 🟠 **Medium:** HRV 20-40ms OR BPM 80-100
  - 🟢 **Low:** HRV > 40ms AND BPM < 80
- **CONFIDENCE:** Ring showing signal quality (0-100%)
- **Waveform:** Real-time pulse wave visualization

---

## ⚠️ Troubleshooting

### "SIGNAL TOO WEAK" or "Stabilizing..."
- **Solution:** Ensure good lighting (luminance > 50)
- **Solution:** Hold still (motion < 5 pixels/frame)
- **Solution:** Wait for buffer to fill (150 frames)

### "INSUFFICIENT LIGHTING"
- **Solution:** Add more light sources
- **Solution:** Move to a brighter area
- **Solution:** Check camera exposure settings

### "HOLD STILL"
- **Solution:** Reduce head movement
- **Solution:** Sit in a stable position
- **Solution:** Wait for tracking to stabilize

### Camera Not Working
- **Solution:** Check camera permissions
- **Solution:** Try different camera index (change `cv2.VideoCapture(0)` to `cv2.VideoCapture(1)`)
- **Solution:** Ensure no other application is using the camera

---

## 🔧 Advanced Settings

### Debug Mode
In `main.py`, line 127:
```python
DEBUG_MODE = True  # Set to False for production
```

### Filter Range
In `main.py`, lines 47-48:
```python
LOW_CUT_HZ = 0.75  # 45 BPM
HIGH_CUT_HZ = 4.0  # 240 BPM
```

### Buffer Duration
In `main.py`, line 39:
```python
BUFFER_DURATION = 5.0  # 5-second buffer for analysis
```

---

## 📈 Performance Tips

1. **Lighting:** Use consistent, bright lighting (avoid flickering lights)
2. **Distance:** Position 1-2 feet from camera
3. **Stability:** Use a tripod or stable surface
4. **Background:** Plain background works best
5. **Frame Rate:** Higher FPS = better accuracy (aim for 30+ FPS)

---

## 🎯 Expected Results

- **BPM Accuracy:** ±5 BPM in ideal conditions
- **Response Time:** 5-10 seconds for initial reading
- **Update Rate:** Real-time (30 FPS)
- **Stress Index:** Updates every 10 BPM readings

---

## 📝 Notes

- This is a **Wellness/Screening tool**, not a diagnostic replacement
- Results may vary based on lighting, motion, and camera quality
- For best results, use in a controlled environment
- All processing happens locally (Privacy-First Edge AI)

---

**For detailed documentation, see README.md**

