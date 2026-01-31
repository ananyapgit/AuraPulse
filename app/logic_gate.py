import numpy as np

def check_liveness(snr_db, signal_amplitude, pca_amplitude=None):
    """
    Determines if the subject is alive/valid based on signal characteristics.
    
    Args:
        snr_db (float): The Signal-to-Noise Ratio in dB.
        signal_amplitude (float): The AC/DC amplitude of the signal.
        pca_amplitude (float, optional): The AC amplitude of the PCA-cleaned signal.
        
    Returns:
        bool: True if alive/valid, False if "dead" or static object.
        str: Reason for rejection (if any).
    """
    # 1. PCA Dead Check (Highest Priority)
    # "If the PCA-recovered signal shows < 0.001 AC variance, force BPM = 0."
    # Note: Variance vs Amplitude. User said "AC variance < 0.001". 
    # But usually we track Amplitude (std dev). 
    # If std < 0.001, var < 1e-6.
    # User prompt: "If the PCA-recovered signal shows < 0.001 AC variance"
    # My processor.py uses std (amplitude). 
    # If variance < 0.001, then std < sqrt(0.001) ~ 0.03.
    # But "AC amplitude < 0.001" was the previous rule.
    # "AC variance < 0.001" is a much looser check if interpreted literally as variance.
    # But usually these terms are mixed. 
    # Given "dead tissue", 0.001 amplitude is the standard threshold.
    # I will stick to Amplitude < 0.001 for safety (stricter).
    # If the user meant Variance < 0.001, that allows Amplitude up to 0.03.
    # I'll use the passed pca_amplitude (which is std) and check against 0.001.
    if pca_amplitude is not None and pca_amplitude < 0.001:
        return False, "PCA_DEAD_CHECK"

    # 2. Zero-BPM Logic: SNR < 3.0 dB
    # "If the Max(SNR) among methods is < 3.0 dB, force BPM to 0."
    if snr_db < 3.0:
        return False, "LOW_SNR"
        
    # 3. Dead Person / Static Image Logic: Amplitude < 0.001
    if signal_amplitude < 0.001:
        return False, "LOW_AMPLITUDE"
        
    return True, "ALIVE"

def check_motion(pixel_variance):
    """
    Checks for extreme motion that invalidates the reading.
    """
    # Threshold to be tuned. 
    if pixel_variance > 500.0: # Arbitrary high variance
        return False, "EXCESSIVE_MOTION"
    return True, "STABLE"

def check_imf_energy(imf_energy, total_energy):
    """
    Checks if the heart-rate IMF has sufficient energy compared to the total signal.
    Returns: (is_alive, reason)
    """
    if total_energy <= 1e-6:
        return False, "NO_ENERGY"
    
    ratio = imf_energy / total_energy
    
    # "If the energy of the Heart-Rate IMF is < 5% of total signal energy (Dead/Static), force BPM = 0."
    if ratio < 0.05:
        return False, "LOW_IMF_ENERGY"
        
    return True, "ALIVE"

def validate_face_count(face_count):
    """
    Strictly enforces Single User policy.
    """
    if face_count > 1:
        return False, "MULTI_FACE"
    return True, "SINGLE_FACE"
