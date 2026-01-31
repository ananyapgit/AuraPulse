
import sys
import os
import numpy as np

# Add app to path
sys.path.append(os.getcwd())
sys.path.append(os.path.join(os.getcwd(), 'app'))

try:
    from app.processor import SingularSpectrumAnalysis, apply_ssa
    from sklearn.decomposition import FastICA
    from PyEMD import EEMD
    print("Imports: SUCCESS")
except ImportError as e:
    print(f"Imports: FAILED - {e}")
    sys.exit(1)

def test_ssa():
    print("Testing SSA...")
    # Generate noisy sine wave
    t = np.linspace(0, 10, 300)
    clean = np.sin(2 * np.pi * 1.0 * t) # 1 Hz
    noise = np.random.normal(0, 0.5, len(t))
    signal = clean + noise
    
    # Apply SSA
    ssa = SingularSpectrumAnalysis(window_size=100)
    reconstructed = ssa.fit_transform(signal)
    
    # Check correlation
    corr = np.corrcoef(clean, reconstructed)[0, 1]
    print(f"SSA Reconstruction Correlation: {corr:.4f}")
    
    if corr > 0.8:
        print("SSA: SUCCESS")
    else:
        print("SSA: FAILED (Low correlation)")

if __name__ == "__main__":
    test_ssa()
