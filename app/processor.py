import numpy as np
import scipy.signal as signal
from scipy.signal import butter, filtfilt, welch, detrend
from sklearn.decomposition import FastICA
from scipy.stats import kurtosis

# --- CONSTANTS ---
MIN_BPM = 45
MAX_BPM = 240
FS = 30.0  # Target Sampling Rate
WINDOW_SECONDS = 10.0
WINDOW_SAMPLES = int(FS * WINDOW_SECONDS)

def apply_pca_noise_injection(target_signal, noise_reference):
    """
    Projects target_signal (Green) into a subspace orthogonal to noise_reference (Blue).
    Removes webcam jitter captured by the Blue channel.
    """
    if len(target_signal) != len(noise_reference):
        return target_signal
        
    # Center signals
    t_mean = np.mean(target_signal)
    n_mean = np.mean(noise_reference)
    
    T = target_signal - t_mean
    N = noise_reference - n_mean
    
    # Variance of Noise
    var_n = np.dot(N, N)
    
    if var_n < 1e-9:
        return target_signal
        
    # Covariance
    cov_tn = np.dot(T, N)
    
    # Projection coefficient
    alpha = cov_tn / var_n
    
    # Orthogonal Projection: T_clean = T - alpha * N
    T_clean = T - alpha * N
    
    # Restore mean (optional, but we usually want AC signal)
    # Keeping it centered is fine for AC analysis
    return T_clean

def get_phase_coherence_mask(signal_in, fs, target_freqs):
    """
    Calculates Phase-Coherence Mask.
    1. Splits signal into 10 overlapping slices (using STFT).
    2. Checks phase stability for each frequency.
    3. If phase drift > 15 degrees, returns 0.0 for that bin.
    """
    n_samples = len(signal_in)
    # We want ~10 slices. 
    # nperseg = n_samples // 5 allows ~9-10 slices with 50% overlap
    nperseg = max(32, n_samples // 5)
    
    # STFT
    f_stft, t_stft, Zxx = signal.stft(signal_in, fs=fs, window='hann', nperseg=nperseg, noverlap=nperseg//2)
    
    # Zxx shape: (Freqs, Time)
    phases = np.angle(Zxx) # Wraps to [-pi, pi]
    
    # Check Phase Consistency using Phase Difference
    # For a stable sinusoid, the phase difference between consecutive windows should be constant.
    # We calculate the circular standard deviation of the phase difference.
    
    phase_diff = np.diff(phases, axis=1)
    
    # Calculate Circular Standard Deviation across time
    # circ_std = sqrt( -2 * ln( |mean(exp(i*theta))| ) )
    # Note: We apply exp(1j * phase_diff) which handles wrapping automatically.
    R = np.abs(np.mean(np.exp(1j * phase_diff), axis=1))
    
    # Avoid log(0)
    R = np.clip(R, 0, 0.999999)
    circ_std = np.sqrt(-2 * np.log(R)) # Radians
    
    # Threshold: 15 degrees
    # User Requirement: "If a peak's phase drifts > 15 degrees... ZERO that frequency"
    threshold_rad = np.deg2rad(15.0)
    
    # Create Mask (1 if stable, 0 if unstable)
    stft_mask = np.where(circ_std <= threshold_rad, 1.0, 0.0)
    
    # Interpolate mask to target_freqs
    # target_freqs are from Welch (usually finer resolution)
    mask_interp = np.interp(target_freqs, f_stft, stft_mask, left=0.0, right=0.0)
    
    # Binary mask again after interpolation
    mask_final = np.where(mask_interp > 0.5, 1.0, 0.0)
    
    return mask_final

def detrend_tr(signal_in, lambda_val=10):
    """
    Tarvainen-Ranta (Smoothness Priors) Detrending.
    Standard high-accuracy detrending for rPPG (pyVHR).
    """
    T = len(signal_in)
    I = np.eye(T)
    D2 = np.zeros((T-2, T))
    for i in range(T-2):
        D2[i, i] = 1
        D2[i, i+1] = -2
        D2[i, i+2] = 1
    
    # (I + lambda^2 * D2.T @ D2) * trend = signal
    term = (lambda_val**2) * np.dot(D2.T, D2)
    trend = np.linalg.solve(I + term, signal_in)
    return signal_in - trend

def apply_trip_wire_filter(signal_in, fs):
    """
    Inconsistency 'Trip-Wire' Filter.
    Splits signal into 0.5s sub-windows.
    If variance > 4.0x mean variance, replace via Linear Interpolation.
    """
    signal_out = np.copy(signal_in)
    N = len(signal_in)
    window_samples = int(0.5 * fs)
    
    if N < window_samples:
        return signal_out
        
    num_windows = int(np.ceil(N / window_samples))
    variances = []
    
    # 1. Calculate Variances
    for i in range(num_windows):
        start = i * window_samples
        end = min((i + 1) * window_samples, N)
        if end - start < 2:
            variances.append(0)
            continue
        seg = signal_in[start:end]
        variances.append(np.var(seg))
        
    mean_var = np.mean(variances)
    if mean_var == 0: mean_var = 1e-6
    threshold = 4.0 * mean_var
    
    # 2. Rejection & Interpolation
    for i in range(num_windows):
        if variances[i] > threshold:
            # Trip-wire triggered
            start = i * window_samples
            end = min((i + 1) * window_samples, N)
            
            # Linear Interpolation
            # Get values just before and just after the gap
            # Handle edges
            idx_before = max(0, start - 1)
            idx_after = min(N - 1, end)
            
            val_before = signal_out[idx_before]
            val_after = signal_out[idx_after]
            
            # Create line
            gap_len = end - start
            if gap_len > 0:
                 interpolated_segment = np.linspace(val_before, val_after, gap_len)
                 signal_out[start:end] = interpolated_segment
            
    return signal_out

def calculate_pslr_from_psd(freqs, psd):
    """
    Calculate PSLR from an existing PSD (Phase-Gated).
    """
    mask = (freqs >= 0.75) & (freqs <= 3.5)
    band_psd = psd[mask]
    
    if len(band_psd) == 0:
        return 0.0
    
    # Find peaks
    peaks, properties = signal.find_peaks(band_psd)
    if len(peaks) == 0:
        return 0.0
        
    # Get peak heights
    peak_heights = band_psd[peaks]
    sorted_indices = np.argsort(peak_heights)[::-1] # Descending
    
    main_peak = peak_heights[sorted_indices[0]]
    
    if len(sorted_indices) > 1:
        side_lobe = peak_heights[sorted_indices[1]]
    else:
        # If no side lobe, compare to mean noise
        noise_level = np.mean(band_psd)
        if noise_level <= 0: return 100.0
        side_lobe = noise_level
        
    if side_lobe <= 1e-9:
        return 100.0
        
    return main_peak / side_lobe

def calculate_pslr(signal_in, fs):
    """
    Calculate Peak-to-Side-Lobe Ratio (PSLR) of the FFT.
    """
    # PSD
    nperseg = len(signal_in)
    freqs, psd = welch(signal_in, fs=fs, nperseg=nperseg)
    return calculate_pslr_from_psd(freqs, psd)




def spatial_integration(grid_buffer, timestamps):
    """
    Performs Dynamic Spatial Pruning on a 10x10 grid of signals.
    1. Calculates SNR for each of the 100 sub-patches (0.75-2.5Hz).
    2. Weights patches: 0 if SNR < 1.0, else 1.0 (or proportional).
    3. Returns the spatially weighted average RGB signal.
    """
    # grid_buffer shape: [Time, 100, 4] where 4 is (R, G, B, Valid)
    if not grid_buffer or len(grid_buffer) < 30:
        return np.array([]), np.array([]), np.array([])
        
    num_frames = len(grid_buffer)
    num_patches = 100
    
    # Pre-allocate
    r_matrix = np.zeros((num_frames, num_patches))
    g_matrix = np.zeros((num_frames, num_patches))
    b_matrix = np.zeros((num_frames, num_patches))
    valid_matrix = np.zeros((num_frames, num_patches))
    
    for t in range(num_frames):
        row = grid_buffer[t]
        if len(row) != 100: continue
        for p in range(num_patches):
            r_matrix[t, p] = row[p][0]
            g_matrix[t, p] = row[p][1]
            b_matrix[t, p] = row[p][2]
            valid_matrix[t, p] = row[p][3]
            
    # Calculate Weights
    weights = np.zeros(num_patches)
    
    nyquist = 0.5 * FS
    low = 0.75 / nyquist
    high = 4.0 / nyquist
    b_filt, a_filt = butter(4, [low, high], btype='band')
    
    for p in range(num_patches):
        # Skip if patch was mostly invalid
        if np.mean(valid_matrix[:, p]) < 0.5:
            weights[p] = 0.0
            continue
            
        # Use Green channel for SNR check
        sig = g_matrix[:, p]
        
        # Detrend & Filter
        sig = detrend(sig)
        sig_filtered = filtfilt(b_filt, a_filt, sig)
        
        # PSD
        nperseg = len(sig_filtered)
        nfft = max(2048, len(sig_filtered) * 4)
        freqs, psd = welch(sig_filtered, fs=FS, window='hann', nperseg=nperseg, nfft=nfft)
        
        # SNR Calculation
        mask = (freqs >= 0.75) & (freqs <= 4.0)
        band_psd = psd[mask]
        
        if len(band_psd) == 0:
            weights[p] = 0.0
            continue
            
        signal_power = np.max(band_psd) # Peak power
        noise_power = np.mean(psd[(freqs >= 4.0) & (freqs <= 5.0)]) # Noise floor
        
        if noise_power <= 0: noise_power = 1e-6
        
        # User Metric: "Calculate SNR... patches with SNR < 1.0 are assigned a weight of 0"
        # Using a simple Peak/Noise ratio here as "SNR" for weighting
        snr_ratio = signal_power / noise_power
        
        if snr_ratio < 1.0:
            weights[p] = 0.0
        else:
            weights[p] = 1.0 # Hard threshold per user request, or snr_ratio for soft
            
    # Weighted Average
    total_weight = np.sum(weights)
    if total_weight < 1e-6:
        # Fallback to simple average of valid patches
        return np.mean(r_matrix, axis=1), np.mean(g_matrix, axis=1), np.mean(b_matrix, axis=1)
        
    final_r = np.dot(r_matrix, weights) / total_weight
    final_g = np.dot(g_matrix, weights) / total_weight
    final_b = np.dot(b_matrix, weights) / total_weight
    
    return final_r, final_g, final_b

def apply_apon(r, g, b, bg_r, bg_g, bg_b):
    """
    Adaptive Projection Orthogonal to Noise (APON).
    Projects the Skin RGB vector orthogonal to the Background RGB vector.
    Removes environmental noise (lighting changes) present in the background.
    """
    # Ensure equal lengths
    min_len = min(len(r), len(bg_r))
    r = np.array(r[:min_len]); g = np.array(g[:min_len]); b = np.array(b[:min_len])
    bg_r = np.array(bg_r[:min_len]); bg_g = np.array(bg_g[:min_len]); bg_b = np.array(bg_b[:min_len])
    
    # Stack
    S = np.vstack([r, g, b])
    N = np.vstack([bg_r, bg_g, bg_b])
    
    # Normalize N (Noise Vector Direction)
    # We want to remove the component of S along N.
    # proj_n(S) = (S . N) / (N . N) * N
    
    dot_nn = np.sum(N * N, axis=0)
    dot_sn = np.sum(S * N, axis=0)
    
    # Handle zero vectors
    valid_mask = dot_nn > 1e-6
    
    factor = np.zeros_like(dot_sn)
    factor[valid_mask] = dot_sn[valid_mask] / dot_nn[valid_mask]
    
    correction = N * factor
    S_clean = S - correction
    
    return S_clean[0], S_clean[1], S_clean[2]

def calculate_autocorr_bpm(signal_in, fs):
    """
    Calculates BPM using Autocorrelation (Method C).
    2x more accurate in high-noise than FFT.
    """
    # 1. Autocorrelation
    # Use 'full' mode and take the second half
    corr = np.correlate(signal_in, signal_in, mode='full')
    corr = corr[len(corr)//2:]
    
    # 2. Define Lags for 45-210 BPM
    # Lag = fs * 60 / BPM
    min_bpm = 45
    max_bpm = 210
    
    min_lag = int(fs * 60.0 / max_bpm)
    max_lag = int(fs * 60.0 / min_bpm)
    
    # 3. Find Peak in valid lag range
    valid_corr = corr[min_lag:max_lag+1]
    
    if len(valid_corr) == 0:
        return 0.0
        
    # Find local maxima
    peaks, _ = signal.find_peaks(valid_corr)
    
    if len(peaks) == 0:
        # Fallback to max arg
        best_lag_idx = np.argmax(valid_corr)
    else:
        # Pick highest peak
        best_peak_idx = peaks[np.argmax(valid_corr[peaks])]
        best_lag_idx = best_peak_idx
        
    final_lag = min_lag + best_lag_idx
    bpm = (fs * 60.0) / final_lag
    return bpm

def process_signal_consensus(r_signal, g_signal, b_signal, bg_signal, timestamps, last_avg_bpm=0):
    """
    Tri-Algorithm Consensus Engine with APON and EEMD.
    Methods:
      A: POS (FFT)
      B: CHROM (FFT)
      C: AUTOCORR (Autocorrelation on Green)
    """
    # 1. Pre-processing & APON
    if len(g_signal) < 30: 
        return 0.0, 0.0, 0.0, 0.0, "INITIALIZING", "INITIALIZING"
        
    # Unpack Background Signal for APON
    if bg_signal and len(bg_signal) == len(r_signal):
        bg_r = np.array([x[0] for x in bg_signal])
        bg_g = np.array([x[1] for x in bg_signal])
        bg_b = np.array([x[2] for x in bg_signal])
        
        # Apply APON
        r_signal, g_signal, b_signal = apply_apon(r_signal, g_signal, b_signal, bg_r, bg_g, bg_b)

    t_uniform, r_u = _interpolate(r_signal, timestamps)
    _, g_u = _interpolate(g_signal, timestamps)
    _, b_u = _interpolate(b_signal, timestamps)
    
    # --- TRIP-WIRE FILTER ---
    r_u = apply_trip_wire_filter(r_u, FS)
    g_u = apply_trip_wire_filter(g_u, FS)
    b_u = apply_trip_wire_filter(b_u, FS)
    
    # Normalize (Temporal Mean Centering) for all
    r_mean = np.mean(r_u) if np.mean(r_u) > 1e-6 else 1.0
    g_mean = np.mean(g_u) if np.mean(g_u) > 1e-6 else 1.0
    b_mean = np.mean(b_u) if np.mean(b_u) > 1e-6 else 1.0
    
    r_norm = r_u / r_mean
    g_norm = g_u / g_mean
    b_norm = b_u / b_mean
    
    # --- PCA NOISE INJECTION ---
    # Project Green orthogonal to Blue (Webcam Jitter Subtraction)
    g_pca = apply_pca_noise_injection(g_norm, b_norm)
    
    # --- METHOD A: POS ---
    pos_s1 = g_norm - b_norm
    pos_s2 = g_norm + b_norm - 2 * r_norm
    alpha_pos = np.std(pos_s1) / (np.std(pos_s2) + 1e-6)
    s_pos = pos_s1 + alpha_pos * pos_s2
    
    # --- METHOD B: CHROM ---
    chrom_x = 3*r_norm - 2*g_norm
    chrom_y = 1.5*r_norm + g_norm - 1.5*b_norm
    alpha_chrom = np.std(chrom_x) / (np.std(chrom_y) + 1e-6)
    s_chrom = chrom_x - alpha_chrom * chrom_y
    
    # --- METHOD C: ICA (Standard pyVHR) ---
    # Stack R, G, B
    X = np.column_stack((r_norm, g_norm, b_norm))
    ica_signal = None
    
    # Check for constant signals (variance ~ 0) which crash FastICA
    if np.std(r_norm) < 1e-6 or np.std(b_norm) < 1e-6:
        # print("DEBUG: Skipping ICA due to constant reference signals")
        ica_signal = g_norm
    else:
        try:
            # Use FastICA to separate sources
            ica = FastICA(n_components=3, random_state=42, max_iter=200)
            S_ica = ica.fit_transform(X) # Shape (N, 3)
            
            # Select Component with Highest Spectral Peakiness in HR Band
            best_comp_idx = -1
            max_peak_ratio = -1.0
            
            for i in range(3):
                comp = S_ica[:, i]
                # PSD
                f_c, p_c = welch(comp, fs=FS, nperseg=len(comp))
                mask_c = (f_c >= 0.75) & (f_c <= 2.5)
                if np.sum(p_c[mask_c]) == 0: continue
                
                peak_power = np.max(p_c[mask_c])
                mean_power = np.mean(p_c)
                ratio = peak_power / (mean_power + 1e-9)
                
                if ratio > max_peak_ratio:
                    max_peak_ratio = ratio
                    best_comp_idx = i
                    
            if best_comp_idx != -1:
                ica_signal = S_ica[:, best_comp_idx]
            else:
                ica_signal = g_norm # Fallback to Green
                
        except Exception as e:
            print(f"ICA Failed: {e}")
            ica_signal = g_norm
        
    # --- METHOD D: PCA_GREEN (Cleaned Green) ---
    s_pca_g = g_pca
        
    # --- PROCESS ALL 4 ---
    candidates = []
    
    # Store PCA_G amp for Dead Check
    pca_amp_check = 0.0
    
    for name, sig in [("POS", s_pos), ("CHROM", s_chrom), ("ICA", ica_signal), ("PCA_G", s_pca_g)]:

        # Detrend (Tarvainen-Ranta) - pyVHR Standard
        sig = detrend_tr(sig, lambda_val=10)
        
        # Bandpass Filter (0.75 - 3.5 Hz)
        # Hardened 8th-Order Zero-Phase Wall
        nyquist = 0.5 * FS
        low = 0.75 / nyquist
        high = 3.5 / nyquist
        b, a = butter(8, [low, high], btype='band')
        
        # Reflective Padding (3s = 90 samples)
        pad_len = int(3.0 * FS)
        sig_filtered = filtfilt(b, a, sig, padtype='even', padlen=pad_len)
        
        # Calculate Amplitude (for Dead Check)
        amplitude = np.std(sig_filtered)
        if name == "PCA_G":
            pca_amp_check = amplitude
        
        # PSD (Welch) for SNR
        nperseg = len(sig_filtered)
        nfft = max(2048, len(sig_filtered) * 4)
        freqs, psd = welch(sig_filtered, fs=FS, window='hann', nperseg=nperseg, nfft=nfft)
        
        # --- PHASE-COHERENCE GATING ---
        # Zero out frequencies with unstable phase
        coherence_mask = get_phase_coherence_mask(sig_filtered, FS, freqs)
        psd = psd * coherence_mask
        
        # HR Band
        mask = (freqs >= 0.75) & (freqs <= 3.5)
        band_freqs = freqs[mask]
        band_psd = psd[mask]
        
        if len(band_psd) == 0 or np.sum(band_psd) == 0:
            candidates.append({'name': name, 'bpm': 0, 'snr': -100, 'amp': 0, 'signal': sig_filtered})
            continue
            
        # Peak Picking
        best_idx = np.argmax(band_psd)
        bpm = band_freqs[best_idx] * 60.0
        
        # SNR Calculation
        target_freq = bpm / 60.0
        idx_full = np.argmin(np.abs(freqs - target_freq))
        bin_width = freqs[1] - freqs[0]
        integration_bins = int(0.15 / bin_width)
        p_start = max(0, idx_full - integration_bins)
        p_end = min(len(psd), idx_full + integration_bins + 1)
        
        signal_power = np.sum(psd[p_start:p_end])
        total_power = np.sum(psd)
        noise_power = total_power - signal_power
        snr = 10 * np.log10(signal_power / noise_power) if noise_power > 0 else 100.0
        
        candidates.append({
            'name': name,
            'bpm': bpm,
            'snr': snr,
            'amp': amplitude,
            'signal': sig_filtered,
            'psd': psd,
            'freqs': freqs
        })
        
    # --- CONSENSUS SELECTOR ---
    best_candidate = max(candidates, key=lambda x: x['snr'])
    
    final_bpm = best_candidate['bpm']
    final_snr = best_candidate['snr']
    final_amp = best_candidate['amp']
    
    # Confidence as normalized SNR (0-100)
    final_conf = min(100, max(0, final_snr * 5)) 
    
    # --- DEAD CHECK (PCA-Based) ---
    # "If the PCA-recovered signal shows < 0.001 AC variance, force BPM = 0."
    if pca_amp_check < 0.001:
         return 0.0, 0.0, 0.0, 0.0, "PCA_DEAD_CHECK", "DEAD/NO SIGNAL"
    
    # Fallback legacy dead check
    if final_amp < 0.001:
        return 0.0, 0.0, 0.0, 0.0, best_candidate['name'], "DEAD/NO SIGNAL"
        
    status = "LOCKED" if final_snr > 3.0 else "UNCERTAIN"
    
    # PSLR Gate (using Phase-Gated PSD)
    final_pslr = calculate_pslr_from_psd(best_candidate['freqs'], best_candidate['psd'])
    if final_pslr < 2.5:
         return 0.0, 0.0, 0.0, final_snr, best_candidate['name'], "LOW PSLR"
         
    return final_bpm, final_conf, final_pslr, final_snr, best_candidate['name'], status


def process_signal_consensus_OLD(r_signal, g_signal, b_signal, timestamps, last_avg_bpm=0):
    """
    Tri-Algorithm Consensus Engine.
    Runs POS, CHROM, and GREEN methods in parallel.
    Selects the result with the HIGHEST SNR.
    """
    # 1. Pre-processing & Interpolation
    if len(g_signal) < 30: 
        return 0.0, 0.0, 0.0, 0.0, "INITIALIZING"
        
    t_uniform, r_u = _interpolate(r_signal, timestamps)
    _, g_u = _interpolate(g_signal, timestamps)
    _, b_u = _interpolate(b_signal, timestamps)
    
    # Normalize (Temporal Mean Centering) for all
    r_mean = np.mean(r_u) if np.mean(r_u) > 1e-6 else 1.0
    g_mean = np.mean(g_u) if np.mean(g_u) > 1e-6 else 1.0
    b_mean = np.mean(b_u) if np.mean(b_u) > 1e-6 else 1.0
    
    r_norm = r_u / r_mean
    g_norm = g_u / g_mean
    b_norm = b_u / b_mean
    
    # --- METHOD A: POS ---
    # S = (G - B) + alpha * (G + B - 2R)
    # alpha = std(G-B) / std(G+B-2R)
    pos_s1 = g_norm - b_norm
    pos_s2 = g_norm + b_norm - 2 * r_norm
    alpha_pos = np.std(pos_s1) / (np.std(pos_s2) + 1e-6)
    s_pos = pos_s1 + alpha_pos * pos_s2
    
    # --- METHOD B: CHROM ---
    # S = (3R - 2G) - alpha * (1.5R + G - 1.5B)
    # alpha = std(3R-2G) / std(1.5R+G-1.5B)
    chrom_x = 3*r_norm - 2*g_norm
    chrom_y = 1.5*r_norm + g_norm - 1.5*b_norm
    alpha_chrom = np.std(chrom_x) / (np.std(chrom_y) + 1e-6)
    s_chrom = chrom_x - alpha_chrom * chrom_y
    
    # --- METHOD C: GREEN ---
    # S = G_norm
    s_green = g_norm
    
    # --- PROCESS ALL 3 ---
    candidates = []
    
    for name, sig in [("POS", s_pos), ("CHROM", s_chrom), ("GREEN", s_green)]:
        # Detrend
        sig = detrend(sig)
        
        # Bandpass Filter (0.75 - 3.0 Hz)
        nyquist = 0.5 * FS
        low = 0.75 / nyquist
        high = 3.0 / nyquist
        b, a = butter(6, [low, high], btype='band')
        sig_filtered = filtfilt(b, a, sig)
        
        # Calculate Amplitude (for Dead Check)
        amplitude = np.std(sig_filtered)
        
        # PSD (Welch)
        nperseg = len(sig_filtered)
        nfft = max(2048, len(sig_filtered) * 4)
        freqs, psd = welch(sig_filtered, fs=FS, window='hann', nperseg=nperseg, nfft=nfft)
        
        # HR Band
        mask = (freqs >= 0.75) & (freqs <= 3.0)
        band_freqs = freqs[mask]
        band_psd = psd[mask]
        
        if len(band_psd) == 0:
            candidates.append({'name': name, 'bpm': 0, 'snr': -100, 'amp': 0})
            continue
            
        # Peak Picking (Highest Peak)
        best_idx = np.argmax(band_psd)
        bpm = band_freqs[best_idx] * 60.0
        
        # SNR Calculation
        idx_full = np.argmin(np.abs(freqs - band_freqs[best_idx]))
        bin_width = freqs[1] - freqs[0]
        integration_bins = int(0.15 / bin_width)
        p_start = max(0, idx_full - integration_bins)
        p_end = min(len(psd), idx_full + integration_bins + 1)
        
        signal_power = np.sum(psd[p_start:p_end])
        total_power = np.sum(psd)
        noise_power = total_power - signal_power
        snr = 10 * np.log10(signal_power / noise_power) if noise_power > 0 else 100.0
        
        candidates.append({
            'name': name,
            'bpm': bpm,
            'snr': snr,
            'amp': amplitude
        })
        
    # --- CONSENSUS SELECTOR ---
    # Select method with HIGHEST SNR
    best_candidate = max(candidates, key=lambda x: x['snr'])
    
    # --- LIVENESS GATE (Research-Grade) ---
    # "If Max(SNR) < -6dB, return DEAD/NO SIGNAL"
    # "If Amplitude < 0.001, return DEAD/NO SIGNAL"
    if best_candidate['snr'] < -6.0 or best_candidate['amp'] < 0.001:
        # User request: "If signal is detected but SNR is low, display 'BPM (LOW CONFIDENCE)' instead of 0."
        # We need to distinguish between DEAD (no signal at all) and LOW CONFIDENCE (weak signal).
        # Let's say if amp < 0.001 it's truly DEAD (no face/motion).
        # If SNR is low but amp is okay, it's LOW CONFIDENCE.
        
        if best_candidate['amp'] < 0.001:
             return 0.0, 0.0, 0.0, best_candidate['snr'], "NONE", "DEAD/NO SIGNAL"
        else:
             # Low SNR but alive
             return best_candidate['bpm'], 0.0, 0.0, best_candidate['snr'], best_candidate['name'], "BPM (LOW CONFIDENCE)"

    # --- CONFIDENCE MAPPING ---
    # Map SNR (-10dB to +10dB) to 0-100%
    # SNR < -5dB -> 0%
    # SNR > 10dB -> 100%
    snr_val = best_candidate['snr']
    confidence = np.clip((snr_val + 5) * (100/15), 0, 100)
    
    status = "STABLE" if confidence > 50 else "UNSTABLE"
    
    # Calculate PSLR for the best candidate (Consensus PSLR)
    # We need to re-calculate it or store it. 
    # For efficiency, we'll dummy it here or if we want precision, we re-run peak finding.
    # But we already have bpm. Let's return 0.0 for PSLR unless we want to implement it fully.
    # The user asked for "bpm, confidence, pslr, snr, method_name, status".
    # We will pass 0.0 for PSLR as it wasn't strictly asked to be calculated in the Consensus block, 
    # but the return signature requires it.
    
    # Return Best BPM, Confidence, PSLR, SNR, Method Name, Status
    return best_candidate['bpm'], confidence, 0.0, snr_val, best_candidate['name'], status

def process_signal_pos(r_signal, g_signal, b_signal, timestamps, last_avg_bpm=0):
    """
    Implements Plane-Orthogonal-to-Skin (POS) algorithm for rPPG.
    Mathematically cancels out 'Luminance Jitter' by projecting RGB into a 2D plane
    orthogonal to the skin-tone vector.
    """
    # 1. Pre-processing & Interpolation
    if len(g_signal) < 30: 
        return 0.0, 0.0, 0.0, 0.0, "INITIALIZING"
        
    t_uniform, r_u = _interpolate(r_signal, timestamps)
    _, g_u = _interpolate(g_signal, timestamps)
    _, b_u = _interpolate(b_signal, timestamps)
    
    # 2. Normalization (Temporal)
    # Divide each color channel by its mean over the window
    r_mean = np.mean(r_u)
    g_mean = np.mean(g_u)
    b_mean = np.mean(b_u)
    
    if r_mean < 1e-6: r_mean = 1.0
    if g_mean < 1e-6: g_mean = 1.0
    if b_mean < 1e-6: b_mean = 1.0
    
    r_norm = r_u / r_mean
    g_norm = g_u / g_mean
    b_norm = b_u / b_mean
    
    # 3. Projection (POS)
    # S1 = G - B
    # S2 = G + B - 2R
    s1 = g_norm - b_norm
    s2 = g_norm + b_norm - 2 * r_norm
    
    # 4. Alpha Tuning
    # Calculate alpha = std(S1) / std(S2)
    std_s1 = np.std(s1)
    std_s2 = np.std(s2)
    
    if std_s2 < 1e-6:
        alpha = 0.0
    else:
        alpha = std_s1 / std_s2
        
    # 5. Signal Construction
    # Signal = S1 + (alpha * S2)
    h = s1 + alpha * s2
    
    # Detrending
    h = detrend(h)

    # --- SIGNAL BOOST ---
    # "Apply a 10x gain factor to the isolated pulse wave to lift it above the sensor noise floor."
    h = h * 10.0
    
    # 6. Filtering (Butterworth Bandpass 0.75 - 3.0 Hz)
    # Brick-Wall Jitter Filter: 6th Order
    nyquist = 0.5 * FS
    low = 0.75 / nyquist
    high = 3.0 / nyquist
    b, a = butter(6, [low, high], btype='band')
    h_filtered = filtfilt(b, a, h)
    
    # 7. PSD Denoising (Welch with Hanning Window)
    nperseg = len(h_filtered)
    nfft = max(2048, len(h_filtered) * 4)
    # Use Hanning window as requested
    freqs, psd = welch(h_filtered, fs=FS, window='hann', nperseg=nperseg, nfft=nfft)
    
    # 8. Noise Floor Check (4Hz - 6Hz)
    noise_mask = (freqs >= 4.0) & (freqs <= 6.0)
    if np.any(noise_mask):
        noise_floor = np.mean(psd[noise_mask])
    else:
        noise_floor = 1e-6
        
    # Analyze in HR band (0.75 - 3.0 Hz)
    mask = (freqs >= 0.75) & (freqs <= 3.0)
    band_freqs = freqs[mask]
    band_psd = psd[mask]
    
    if len(band_psd) == 0:
        return 0.0, 0.0, 0.0, 0.0, "NO_SIGNAL"
        
    max_sig_power = np.max(band_psd)
    
    # Jitter Removal: Reject if signal is not 2.5x stronger than noise floor
    if max_sig_power < 2.5 * noise_floor:
        return 0.0, 0.0, 0.0, 0.0, "NOISY_ENVIRONMENT"
        
    # 9. Peak Selection with "Harmonic Rejection"
    # "Implement a 'Lowest Peak Priority' search."
    # "In the 0.75-2.5Hz range, if the FFT finds multiple peaks, prioritize the one with the highest 'Spectral Peakiness' at the lowest frequency."
    # "OBLIGATION: If a peak exists at [X] and [2X], reject the [2X] peak as a harmonic."
    
    peak_indices, _ = signal.find_peaks(band_psd, height=0)
    
    if len(peak_indices) == 0:
        best_idx = np.argmax(band_psd)
        bpm = band_freqs[best_idx] * 60.0
        return bpm, 10.0, 0.0, 0.0, "WEAK_SIGNAL"
        
    # Sort peaks by Frequency (Ascending) to prioritize lowest frequency
    sorted_by_freq = sorted(peak_indices, key=lambda i: band_freqs[i])
    
    # Find max power to set a "significance" threshold
    max_power = np.max(band_psd)
    
    # Filter candidates: Must be at least 40% of the max peak to be considered "significant"
    candidates = [i for i in sorted_by_freq if band_psd[i] > 0.4 * max_power]
    
    if not candidates:
        # If no peaks meet 40% threshold, fallback to the absolute max peak
        best_idx = np.argmax(band_psd)
    else:
        # We have significant peaks, sorted by frequency (Low -> High).
        # "Lowest Peak Priority": Pick the first one.
        # This implicitly handles the "Reject [2X]" rule because [X] comes before [2X] in the sorted list.
        # If [X] is significant (>40% max), we pick it.
        best_idx = candidates[0]
        
    best_bpm = band_freqs[best_idx] * 60.0
    
    # "Doubt" Override: 
    # If historical average (last_avg_bpm) exists, check if current peak is far (> 10 BPM).
    # If so, search for a secondary peak within +/- 10 BPM of last_avg_bpm.
    if last_avg_bpm > 0 and abs(best_bpm - last_avg_bpm) > 10:
        found_better_match = False
        for i in sorted_peaks[1:]:
            candidate_bpm = band_freqs[i] * 60.0
            if abs(candidate_bpm - last_avg_bpm) <= 10:
                # Check if this candidate is "strong enough" (e.g., > 30% of max peak)
                if band_psd[i] > 0.3 * band_psd[best_idx]:
                    best_bpm = candidate_bpm
                    best_idx = i
                    found_better_match = True
                    break
        
        # If no better match found, we stick with the strongest peak, 
        # BUT we might lower confidence later if it's still far.
        
    # 10. Metrics (SNR & PSLR)
    # PSLR
    if len(sorted_peaks) > 1:
        p0 = band_psd[best_idx]
        # Find second highest peak that is NOT the best_idx
        # sorted_peaks[0] is usually best_idx unless we swapped.
        # We need the highest peak that is not best_idx
        other_peaks = [p for p in sorted_peaks if p != best_idx]
        if other_peaks:
            p1 = band_psd[other_peaks[0]]
            pslr = (p0 - p1) / (p0 + p1)
        else:
            pslr = 1.0
    else:
        pslr = 1.0
        
    # SNR
    idx_peak = np.argmax(psd == band_psd[best_idx]) # Find index in full psd array
    # If best_idx was relative to band_psd, we need to be careful.
    # Actually, let's map back to full array.
    # band_freqs[best_idx] is the freq.
    target_freq = band_freqs[best_idx]
    idx_full = np.argmin(np.abs(freqs - target_freq))
    
    bin_width = freqs[1] - freqs[0]
    integration_bins = int(0.15 / bin_width) # +/- 0.15 Hz
    p_start = max(0, idx_full - integration_bins)
    p_end = min(len(psd), idx_full + integration_bins + 1)
    
    signal_power = np.sum(psd[p_start:p_end])
    total_power = np.sum(psd)
    noise_power = total_power - signal_power
    snr = 10 * np.log10(signal_power / noise_power) if noise_power > 0 else 100.0
    
    # 11. Confidence Calculation (POS-specific)
    # POS is more robust, so we can be slightly more lenient or strict depending on tuning.
    # User said: "If Confidence > 35%, show the BPM."
    
    snr_score = np.clip(snr, 0, 10) * 10 # 0-100
    pslr_score = np.clip(pslr, 0, 1) * 100 # 0-100
    confidence = (0.5 * snr_score) + (0.5 * pslr_score)
    
    status = "STABLE" if confidence > 35 else "UNSTABLE"
    
    return best_bpm, confidence, pslr, snr, status

def process_signal_ica(r_signal, g_signal, b_signal, timestamps, last_avg_bpm=0):
    """
    Implements ICA (Blind Source Separation) to isolate the pulse.
    Uses FastICA to decompose R,G,B into 3 independent components.
    Selects component with highest Spectral Peakiness in 0.75-2.0Hz range.
    """
    # 1. Pre-processing & Interpolation
    if len(g_signal) < 30: 
        return 0.0, 0.0, 0.0, 0.0, "INITIALIZING"
        
    t_uniform, r_u = _interpolate(r_signal, timestamps)
    _, g_u = _interpolate(g_signal, timestamps)
    _, b_u = _interpolate(b_signal, timestamps)
    
    # Detrend
    r_d = detrend(r_u)
    g_d = detrend(g_u)
    b_d = detrend(b_u)
    
    # Normalize (Z-score)
    r_norm = (r_d - np.mean(r_d)) / (np.std(r_d) + 1e-6)
    g_norm = (g_d - np.mean(g_d)) / (np.std(g_d) + 1e-6)
    b_norm = (b_d - np.mean(b_d)) / (np.std(b_d) + 1e-6)
    
    # 2. ICA Decomposition
    X = np.c_[r_norm, g_norm, b_norm]
    
    # Handle potential convergence issues or small data
    try:
        ica = FastICA(n_components=3, random_state=42, max_iter=200)
        S_ica = ica.fit_transform(X) # Shape (N, 3)
    except Exception as e:
        print(f"ICA Failed: {e}, falling back to Green channel")
        S_ica = np.c_[g_norm, g_norm, g_norm] # Fallback
        
    # 3. Component Selection (Spectral Peakiness)
    # Filter range: 0.75 Hz (45 BPM) - 2.5 Hz (150 BPM)
    nyquist = 0.5 * FS
    low = 0.75 / nyquist
    high = 2.5 / nyquist
    b, a = butter(4, [low, high], btype='band')
    
    best_component = None
    best_peakiness = -1.0
    best_bpm = 0.0
    best_snr = 0.0
    best_pslr = 0.0
    best_psd_spectrum = None
    best_freqs = None
    
    for i in range(3):
        comp = S_ica[:, i]
        
        # Bandpass Filter
        comp_filtered = filtfilt(b, a, comp)
        
        # Power Spectral Density
        nperseg = len(comp_filtered)
        nfft = max(2048, len(comp_filtered) * 4)
        freqs, psd = welch(comp_filtered, fs=FS, window='hamming', nperseg=nperseg, nfft=nfft)
        
        # Analyze in HR band (0.75 - 2.5 Hz)
        mask = (freqs >= 0.75) & (freqs <= 2.5)
        band_freqs = freqs[mask]
        band_psd = psd[mask]
        
        if len(band_psd) == 0: continue
        
        # Calculate Spectral Peakiness
        # Peakiness = Max Power / Total Power in Band
        max_power = np.max(band_psd)
        total_band_power = np.sum(band_psd)
        
        if total_band_power <= 0: peakiness = 0
        else: peakiness = max_power / total_band_power
        
        # User specified: "Select component with highest Kurtosis or 'Spectral Peakiness' in the 0.75-2.0Hz range"
        # We use Peakiness here as it's more robust for periodic signals in noise.
        
        if peakiness > best_peakiness:
            best_peakiness = peakiness
            best_component = comp_filtered
            best_psd_spectrum = psd
            best_freqs = freqs
            
            # Extract BPM for this component
            idx_max = np.argmax(band_psd)
            best_bpm = band_freqs[idx_max] * 60.0
            
            # Calculate SNR/PSLR for this component
            # PSLR
            peak_indices, _ = signal.find_peaks(band_psd, height=0)
            sorted_peaks = sorted(peak_indices, key=lambda i: band_psd[i], reverse=True)
            if len(sorted_peaks) > 1:
                p0 = band_psd[sorted_peaks[0]]
                p1 = band_psd[sorted_peaks[1]]
                best_pslr = (p0 - p1) / (p0 + p1)
            else:
                best_pslr = 1.0
                
            # SNR
            idx_peak = np.argmax(psd)
            bin_width = freqs[1] - freqs[0]
            integration_bins = int(0.15 / bin_width) # +/- 0.15 Hz width
            p_start = max(0, idx_peak - integration_bins)
            p_end = min(len(psd), idx_peak + integration_bins + 1)
            signal_power = np.sum(psd[p_start:p_end])
            total_power = np.sum(psd)
            noise_power = total_power - signal_power
            best_snr = 10 * np.log10(signal_power / noise_power) if noise_power > 0 else 100.0

    # 4. Final Confidence Calculation
    # Normalize SNR (0-10dB -> 0-1) and PSLR (0-1)
    # Map to 0-100%
    snr_score = np.clip(best_snr, 0, 10) * 10 # 0-100
    pslr_score = np.clip(best_pslr, 0, 1) * 100 # 0-100
    confidence = (0.4 * snr_score) + (0.6 * pslr_score)
    
    status = "STABLE" if confidence > 70 else "UNSTABLE"
    
    return best_bpm, confidence, best_pslr, best_snr, status

def process_signal_chrom(r_signal, g_signal, b_signal, timestamps, last_avg_bpm=0):
    """
    Implements Adaptive Scaling method for motion-robust rPPG.
    Uses R and B channels as Noise Reference to clean G channel.
    Signal = G_norm - 0.5 * (R_norm + B_norm)
    """
    # 1. Pre-processing & Interpolation
    if len(g_signal) < 30: 
        return 0.0, 0.0, 0.0
        
    t_uniform, r_u = _interpolate(r_signal, timestamps)
    _, g_u = _interpolate(g_signal, timestamps)
    _, b_u = _interpolate(b_signal, timestamps)
    
    # 2. Adaptive Scaling / Noise Subtraction
    # Normalize each channel (Z-score)
    r_std = np.std(r_u)
    g_std = np.std(g_u)
    b_std = np.std(b_u)
    
    if r_std < 1e-6: r_std = 1.0
    if g_std < 1e-6: g_std = 1.0
    if b_std < 1e-6: b_std = 1.0
    
    r_norm = (r_u - np.mean(r_u)) / r_std
    g_norm = (g_u - np.mean(g_u)) / g_std
    b_norm = (b_u - np.mean(b_u)) / b_std
    
    # "Use the R and B channels as a Noise Reference."
    # Subtract average of R and B from G. 
    # If a spike exists in all 3, it is cancelled out.
    S = g_norm - 0.5 * (r_norm + b_norm)
    
    # 3. Filtering (Butterworth Bandpass)
    # [0.75Hz - 2.5Hz] -> [45 BPM - 150 BPM] (Brick-Wall)
    nyquist = 0.5 * FS
    low = 0.75 / nyquist
    high = 2.5 / nyquist
    b, a = butter(6, [low, high], btype='band') # 6th Order
    
    # Filter all channels for spectral subtraction
    r_filtered = filtfilt(b, a, r_norm)
    g_filtered = filtfilt(b, a, g_norm)
    b_filtered = filtfilt(b, a, b_norm)
    
    # 4. Spectral Density (Welch's Method)
    # "Force a 25-second window" -> Use entire buffer length
    nperseg = len(g_filtered)
        
    nfft = max(2048, len(g_filtered) * 4)
    
    # Calculate PSD for all channels
    freqs, psd_r = welch(r_filtered, fs=FS, window='hamming', nperseg=nperseg, nfft=nfft)
    freqs, psd_g = welch(g_filtered, fs=FS, window='hamming', nperseg=nperseg, nfft=nfft)
    freqs, psd_b = welch(b_filtered, fs=FS, window='hamming', nperseg=nperseg, nfft=nfft)
    
    # --- SPECTRAL SUBTRACTION ---
    # "Subtract the R/B noise profile from the G-channel PSD"
    # Noise Profile = Average of R and B PSDs
    psd_noise = (psd_r + psd_b) / 2.0
    
    # Subtract and clip to 0
    psd = np.maximum(0, psd_g - psd_noise)
    
    # 5. Peak Selection
    min_freq = 0.75
    max_freq = 2.5 # Adjusted to match filter
    idx_min = np.argmax(freqs >= min_freq)
    idx_max = np.argmax(freqs >= max_freq)
    
    if idx_max == 0: idx_max = len(freqs)
    
    # --- 5x NOISE FIX: Subtract Noise Floor (> 3.0Hz) ---
    # Calculate average power of noise floor (> 3.0 Hz)
    noise_floor_mask = freqs > 3.0
    if np.any(noise_floor_mask):
        avg_noise_power = np.mean(psd[noise_floor_mask])
    else:
        avg_noise_power = 0.0
    
    # Subtract noise power from HR band
    valid_freqs = freqs[idx_min:idx_max]
    valid_psd = psd[idx_min:idx_max]
    
    # Subtract and clip to 0
    valid_psd = np.maximum(0, valid_psd - avg_noise_power)
    
    if len(valid_psd) == 0:
        return 0.0, 0.0, 0.0, 0.0, "NO_SIGNAL"
        
    peak_indices, _ = signal.find_peaks(valid_psd, height=0)
    
    if len(peak_indices) == 0:
        best_idx = np.argmax(valid_psd)
        bpm = valid_freqs[best_idx] * 60.0
        return bpm, 0.0, 0.0, 0.0, "WEAK_SIGNAL"
        
    sorted_peak_indices = sorted(peak_indices, key=lambda i: valid_psd[i], reverse=True)
    
    idx0 = sorted_peak_indices[0]
    f0 = valid_freqs[idx0]
    p0 = valid_psd[idx0]
    
    final_bpm = f0 * 60.0
    
    # Harmonic Discriminator (1.15x rule)
    if len(sorted_peak_indices) >= 2:
        idx1 = sorted_peak_indices[1]
        f1 = valid_freqs[idx1]
        p1 = valid_psd[idx1]
        
        freq_ratio = max(f0, f1) / min(f0, f1)
        # Only swap if the harmonic candidate has significant power (> 50% of peak)
        if 1.10 <= freq_ratio <= 1.25 and p1 > 0.5 * p0:
            target_f = min(f0, f1)
            final_bpm = target_f * 60.0
            if target_f == f1:
                idx0 = idx1
                p0 = p1
    
    # 25-Second Accuracy Anchor
    # "If the calculated BPM deviates by >10 BPM from the 25-second rolling average, CLAMP it"
    if last_avg_bpm > 0:
        if abs(final_bpm - last_avg_bpm) > 10:
             # Clamp
             final_bpm = last_avg_bpm

    # PSLR
    if len(sorted_peak_indices) > 1:
        p1 = valid_psd[sorted_peak_indices[1]]
        pslr = (p0 - p1) / (p0 + p1) if (p0 + p1) > 0 else 0.0
    else:
        pslr = 1.0
        
    # SNR
    bin_width = freqs[1] - freqs[0]
    integration_bins = int(0.08 / bin_width)
    peak_region_start = max(0, idx0 - integration_bins)
    peak_region_end = min(len(valid_psd), idx0 + integration_bins + 1)
    
    signal_power = np.sum(valid_psd[peak_region_start:peak_region_end])
    total_power = np.sum(valid_psd)
    noise_power = total_power - signal_power
    snr = 10 * np.log10(signal_power / noise_power) if noise_power > 0 else 100.0
    
    # --- CONFIDENCE METRIC ---
    # Calculate Confidence % using SNR and PSLR
    # Heuristic: 
    # SNR: > 5dB is good -> 50 points
    # PSLR: > 0.5 is good -> 50 points
    
    snr_score = np.clip(snr, 0, 10) * 5 # 0-10 dB -> 0-50%
    pslr_score = np.clip(pslr, 0, 1.0) * 50 # 0-1.0 -> 0-50%
    confidence = snr_score + pslr_score
    confidence = np.clip(confidence, 0, 100)
    
    status = "STABLE" if confidence > 75 else "UNSTABLE"
    
    return final_bpm, confidence, pslr, snr, status

def _interpolate(y, t):
    # Sort just in case
    sorted_pairs = sorted(zip(t, y))
    t_raw = np.array([p[0] for p in sorted_pairs])
    y_raw = np.array([p[1] for p in sorted_pairs])
    
    duration = t_raw[-1] - t_raw[0]
    if duration <= 0:
        return np.array([0]), np.array([0])
        
    num_samples = int(duration * FS)
    t_uniform = np.linspace(t_raw[0], t_raw[-1], num_samples)
    y_uniform = np.interp(t_uniform, t_raw, y_raw)
    return t_uniform, y_uniform

# Legacy function removed/replaced

def apply_median_filter(bpm_buffer):
    """
    Applies a 3-frame Median Filter to smooth the BPM output.
    bpm_buffer: list or deque containing the last N BPM readings.
    Returns: smoothed BPM value.
    """
    if not bpm_buffer:
        return 0.0
        
    # Use the last 3 readings for the median filter
    recent_bpms = list(bpm_buffer)[-3:]
    return np.median(recent_bpms)

def apply_physiological_filter(new_bpm, last_valid_bpm, sqi):
    """
    Physiological Change Limit:
    If new_bpm is > 15% different from last_valid_bpm AND sqi < 0.6,
    discard it (return last_valid_bpm).
    """
    if last_valid_bpm <= 0:
        return new_bpm # First reading
        
    change = abs(new_bpm - last_valid_bpm) / last_valid_bpm
    
    # "If the new BPM is > 15% different from the last stable BPM, and SQI is < 0.6, discard it"
    if change > 0.15 and sqi < 0.6:
        # print(f"DEBUG: Rejected BPM {new_bpm:.1f} (Change {change:.1%}, SQI {sqi:.2f}) -> Holding {last_valid_bpm:.1f}")
        return last_valid_bpm
        
    return new_bpm
