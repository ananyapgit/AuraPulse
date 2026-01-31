
import sys
import os
import numpy as np
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app.processor as processor

def test_new_pipeline():
    print("Testing Obligated Biometric Lock Pipeline...")
    
    # Mock data (25 seconds at 30fps)
    fs = 30.0
    duration = 25.0
    t = np.linspace(0, duration, int(fs * duration))
    
    # 1. Strong Signal Case (72 BPM) with Spectral Subtraction Test
    # Signal: 1.2 Hz (72 BPM) in G channel only
    heart_signal = np.sin(2 * np.pi * 1.2 * t)
    
    # Noise: Common Mode Noise in R, G, B (e.g., 88 BPM = 1.46 Hz)
    # This noise should be spectrally subtracted
    noise_freq = 1.46 # 88 BPM
    common_noise = 2.0 * np.sin(2 * np.pi * noise_freq * t) # Stronger than signal
    
    # Motion noise (0.5 Hz) - should be filtered by 0.75 Hz low cut
    lf_noise = 0.5 * np.sin(2 * np.pi * 0.5 * t)
    
    g = heart_signal + common_noise + lf_noise
    r = common_noise + lf_noise # R contains the noise profile
    b = common_noise + lf_noise # B contains the noise profile
    
    print("\n--- Test Case 1: Strong Signal + Spectral Noise Subtraction ---")
    bpm, confidence, pslr, snr, status = processor.process_signal_chrom(r, g, b, t, last_avg_bpm=0)
    
    print(f"BPM: {bpm:.2f}")
    print(f"Confidence: {confidence:.2f}%")
    print(f"PSLR: {pslr:.2f}")
    print(f"SNR: {snr:.2f} dB")
    print(f"Status: {status}")
    
    # Assertions
    # Should find 72 BPM (1.2 Hz) not 88 BPM (1.46 Hz)
    assert 68 <= bpm <= 76, f"BPM {bpm} should be near 72 (Noise at 88 BPM should be cancelled)"
    assert confidence > 50, f"Confidence {confidence} should be high for clean signal"
    
    # 2. Weak Signal Case
    # Mostly noise
    g_weak = np.random.normal(0, 1.0, len(t))
    r_weak = np.random.normal(0, 1.0, len(t))
    b_weak = np.random.normal(0, 1.0, len(t))
    
    print("\n--- Test Case 2: Pure Noise ---")
    bpm, confidence, pslr, snr, status = processor.process_signal_chrom(r_weak, g_weak, b_weak, t, last_avg_bpm=0)
    print(f"BPM: {bpm:.2f}")
    print(f"Confidence: {confidence:.2f}%")
    print(f"Status: {status}")
    
    assert confidence < 50, f"Confidence {confidence} should be low for noise"
    
    # 3. ICA Test Case
    print("\n--- Test Case 3: ICA Blind Source Separation ---")
    # Source 1: Heart (1.2 Hz = 72 BPM) - High Kurtosis/Peakiness
    s1 = np.sin(2 * np.pi * 1.2 * t)
    # Source 2: Motion Jitter (98 BPM = 1.63 Hz) - User mentioned 98 BPM jitter
    s2 = np.sin(2 * np.pi * 1.63 * t) 
    # Source 3: Low Freq Sway (0.2 Hz)
    s3 = np.sin(2 * np.pi * 0.2 * t)
    
    # Mixing Matrix
    # G has strong heart, but also motion
    # R/B have motion and sway
    
    S = np.c_[s1, s2, s3]
    # Mixing matrix A
    A = np.array([[0.5, 0.8, 0.2], [0.8, 0.5, 0.2], [0.5, 0.8, 0.2]]) 
    X = np.dot(S, A.T)
    
    r_ica = X[:, 0]
    g_ica = X[:, 1]
    b_ica = X[:, 2]
    
    # Add some noise
    r_ica += np.random.normal(0, 0.05, len(t))
    g_ica += np.random.normal(0, 0.05, len(t))
    b_ica += np.random.normal(0, 0.05, len(t))
    
    bpm, confidence, pslr, snr, status = processor.process_signal_ica(r_ica, g_ica, b_ica, t, last_avg_bpm=0)
    print(f"BPM: {bpm:.2f}")
    print(f"Confidence: {confidence:.2f}%")
    print(f"Status: {status}")
    
    assert 68 <= bpm <= 76, f"ICA should recover 72 BPM from mixed signals, got {bpm}"
    
    print("\nPipeline Verification: PASS")

if __name__ == "__main__":
    try:
        test_new_pipeline()
    except AssertionError as e:
        print(f"FAIL: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)
