# Known Limitations

- Motion artifacts: head movement, ROI drift, facial expressions reduce SNR and induce BPM jitter
- Skin tone sensitivity: melanin and lighting interactions alter reflectance, affecting signal strength
- Lighting flicker: 50/60 Hz flicker and auto-exposure changes contaminate the pulse band
- Camera constraints: rolling shutter, compression, and variable FPS introduce timing noise
- ROI dependence: forehead/cheeks selection can fail under occlusion, shadows, or makeup
- Physiological range: extremes (<40 or >180 BPM) require strong power to avoid false peaks
- <2 BPM accuracy unrealistic: consumer RGB webcams have low SNR and uncontrolled conditions

