import csv
import datetime
import os


class ResearchLogger:
    def __init__(self, file_path, fieldnames):
        self.file_path = file_path
        self._file = open(file_path, "w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=fieldnames, extrasaction="ignore")
        self._writer.writeheader()
        self._file.flush()

    def log(self, row):
        self._writer.writerow(row)
        self._file.flush()

    def close(self):
        try:
            self._file.close()
        except Exception:
            pass


def setup_research_logging(n_bands=16):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_dir = os.path.join(base_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = os.path.join(log_dir, f"research_session_{timestamp}.csv")

    band_cols_power = [f"band_{i:02d}_power" for i in range(1, n_bands + 1)]
    band_cols_weight = [f"band_{i:02d}_weight" for i in range(1, n_bands + 1)]
    fieldnames = [
        "Timestamp",
        "window_id",
        "timestamp_start",
        "timestamp_end",
        "gt_bpm",
        "bpm_fft",
        "bpm_autocorr",
        "bpm_psd",
        "final_bpm",
        "Candidate_BPM",
        "Stabilized_BPM",
        "confidence",
        "forced_output",
        "motion_magnitude",
        "band_power",
        "sqi_components",
        "prev_bpm",
        "jump_penalized",
        "notes",
        "weight_fft",
        "weight_autocorr",
        "weight_psd",
        "rf_fft",
        "rf_psd",
        "rf_autocorr",
        "agreement",
        "motion_norm",
        "power_norm",
        "temporal_term",
        "dominance_state",
        "lock_duration",
        "error_fft",
        "error_autocorr",
        "error_psd",
        "error_final",
        "failure_fft",
        "failure_autocorr",
        "failure_psd",
        "Conf",
        "SQI_Final",
        "SQI_Peak",
        "SQI_Band",
        "SQI_Motion",
        "SQI_Signal",
        "SQI_Stability",
        "SQI_Var",
        "SQI_Stab",
        "Motion_Mag",
        "Harmonic_Selected",
        "BPM_Update_Decision",
        "Rejection_Reason",
        "Channel_R_SNR",
        "Channel_G_SNR",
        "Channel_B_SNR"
    ] + band_cols_power + band_cols_weight
    return ResearchLogger(file_path, fieldnames), file_path

def _ensure_dirs():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_dir = os.path.join(base_dir, "logs")
    doc_dir = os.path.join(base_dir, "docs")
    os.makedirs(log_dir, exist_ok=True)
    os.makedirs(doc_dir, exist_ok=True)
    return log_dir, doc_dir

def init_session_artifacts(session_id):
    log_dir, doc_dir = _ensure_dirs()
    raw_rgb_path = os.path.join(log_dir, "raw_rgb_signal.csv")
    rppg_sig_path = os.path.join(log_dir, "rppg_signal.csv")
    freq_path = os.path.join(log_dir, "frequency_spectrum.csv")
    bpm_time_path = os.path.join(log_dir, "bpm_over_time.csv")
    metrics_path = os.path.join(log_dir, "metrics_summary.csv")
    roi_pixels_path = os.path.join(log_dir, "roi_pixel_count.csv")
    grid_rgb_path = os.path.join(log_dir, "grid_cell_rgb.csv")
    session_meta_path = os.path.join(doc_dir, "session_metadata.txt")
    f_raw = open(raw_rgb_path, "w", newline="", encoding="utf-8")
    w_raw = csv.writer(f_raw)
    w_raw.writerow(["timestamp", "R_mean", "G_mean", "B_mean"])
    f_rppg = open(rppg_sig_path, "w", newline="", encoding="utf-8")
    w_rppg = csv.writer(f_rppg)
    w_rppg.writerow(["timestamp", "rppg_raw", "rppg_bandpassed"])
    f_freq = open(freq_path, "w", newline="", encoding="utf-8")
    w_freq = csv.writer(f_freq)
    w_freq.writerow(["frequency_hz", "power"])
    f_bpm = open(bpm_time_path, "w", newline="", encoding="utf-8")
    w_bpm = csv.writer(f_bpm)
    w_bpm.writerow(["window_start_time", "bpm_estimate", "method", "stabilized_bpm", "confidence"])
    f_metrics = open(metrics_path, "w", newline="", encoding="utf-8")
    w_metrics = csv.writer(f_metrics)
    w_metrics.writerow(["session_id", "duration_seconds", "final_bpm", "mean_bpm", "bpm_std", "signal_power", "confidence_score"])
    f_roi = open(roi_pixels_path, "w", newline="", encoding="utf-8")
    w_roi = csv.writer(f_roi)
    w_roi.writerow(["timestamp", "face_pixels", "valid_grid_cells", "reason"])
    f_grid = open(grid_rgb_path, "w", newline="", encoding="utf-8")
    w_grid = csv.writer(f_grid)
    w_grid.writerow(["timestamp", "cell_id", "r_mean", "g_mean", "b_mean", "pixel_count"])
    return {
        "session_id": session_id,
        "raw_rgb": (f_raw, w_raw),
        "rppg": (f_rppg, w_rppg),
        "freq": (f_freq, w_freq),
        "bpm_time": (f_bpm, w_bpm),
        "metrics": (f_metrics, w_metrics),
        "roi_pixels": (f_roi, w_roi),
        "grid_rgb": (f_grid, w_grid),
        "session_meta_path": session_meta_path
    }

def append_raw_rgb(artifacts, timestamp, r_mean, g_mean, b_mean):
    _, w = artifacts["raw_rgb"]
    w.writerow([timestamp, float(r_mean), float(g_mean), float(b_mean)])

def append_rppg_signal(artifacts, timestamps, raw_signal, band_signal):
    _, w = artifacts["rppg"]
    n = min(len(timestamps), len(raw_signal), len(band_signal))
    for i in range(n):
        w.writerow([float(timestamps[i]), float(raw_signal[i]), float(band_signal[i])])

def append_roi_pixels(artifacts, timestamp, face_pixels, valid_grid_cells, reason=""):
    _, w = artifacts["roi_pixels"]
    w.writerow([float(timestamp), int(face_pixels), int(valid_grid_cells), str(reason)])

def append_grid_cell_rgb(artifacts, timestamp, cell_id, r_mean, g_mean, b_mean, pixel_count):
    _, w = artifacts["grid_rgb"]
    w.writerow([float(timestamp), int(cell_id), float(r_mean), float(g_mean), float(b_mean), int(pixel_count)])

def append_frequency_spectrum(artifacts, freqs, power):
    _, w = artifacts["freq"]
    n = min(len(freqs), len(power))
    for i in range(n):
        w.writerow([float(freqs[i]), float(power[i])])

def append_bpm_over_time(artifacts, window_start_time, bpm_estimate, method, stabilized_bpm, confidence):
    _, w = artifacts["bpm_time"]
    w.writerow([float(window_start_time), float(bpm_estimate), str(method), float(stabilized_bpm), float(confidence)])

def write_session_metadata(artifacts, metadata_dict):
    path = artifacts["session_meta_path"]
    lines = []
    for k, v in metadata_dict.items():
        lines.append(f"{k}: {v}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

def write_metrics_summary(artifacts, row_dict):
    _, w = artifacts["metrics"]
    w.writerow([
        row_dict.get("session_id", ""),
        float(row_dict.get("duration_seconds", 0.0)),
        float(row_dict.get("final_bpm", 0.0)),
        float(row_dict.get("mean_bpm", 0.0)),
        float(row_dict.get("bpm_std", 0.0)),
        float(row_dict.get("signal_power", 0.0)),
        float(row_dict.get("confidence_score", 0.0)),
    ])

def close_session_artifacts(artifacts):
    for key in ["raw_rgb", "rppg", "freq", "bpm_time", "metrics", "roi_pixels", "grid_rgb"]:
        f, _ = artifacts[key]
        try:
            f.close()
        except:
            pass
