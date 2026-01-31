import time
from collections import deque

import numpy as np
from scipy import signal


class RhythmUpdateResult:
    def __init__(self, stabilized_bpm, decision, reason, harmonic_selected, confidence):
        self.stabilized_bpm = stabilized_bpm
        self.decision = decision
        self.reason = reason
        self.harmonic_selected = harmonic_selected
        self.confidence = confidence


class RhythmTracker:
    def __init__(self, max_history=20, recovery_windows=3):
        self.current_bpm = 0.0
        self.confidence = 0.0
        self.last_update_time = None

        self._candidate_history = deque(maxlen=max_history)
        self._sqi_history = deque(maxlen=max_history)

        self._sqi_freeze = False
        self._sqi_recovery_count = 0
        self._recovery_windows = recovery_windows

        self._last_phase_f = None
        self._last_phase_2f = None
        self._last_phase_half = None

    def _physiological_delta_limit(self, motion_metric):
        motion_metric = float(max(0.0, motion_metric))
        if motion_metric < 2.0:
            return 3.0
        return 6.0

    def _time_scaled_delta_limit(self, motion_metric, dt):
        base = self._physiological_delta_limit(motion_metric)
        dt = max(dt, 1e-3)
        return base * dt

    def _update_sqi_freeze_state(self, sqi_final):
        if sqi_final < 0.5:
            self._sqi_freeze = True
            self._sqi_recovery_count = 0
            return
        if self._sqi_freeze:
            if sqi_final >= 0.6:
                self._sqi_recovery_count += 1
                if self._sqi_recovery_count >= self._recovery_windows:
                    self._sqi_freeze = False
                    self._sqi_recovery_count = 0
            else:
                self._sqi_recovery_count = 0

    def _rolling_stats(self):
        if not self._candidate_history:
            return 0.0, 0.0
        values = np.array([c for c, _ in self._candidate_history], dtype=np.float64)
        return float(np.mean(values)), float(np.std(values)) if len(values) > 1 else 0.0

    def _reject_single_window_spike(self, candidate_bpm):
        mean_bpm, std_bpm = self._rolling_stats()
        if len(self._candidate_history) < 5:
            return False
        if std_bpm < 1e-3:
            std_bpm = 1.0
        if abs(candidate_bpm - mean_bpm) > max(12.0, 2.5 * std_bpm):
            return True
        return False

    def _time_domain_validation(self, signal_window, time_window, candidate_bpm):
        if signal_window is None or time_window is None:
            return True, None
        if candidate_bpm <= 0:
            return False, None
        sig = np.asarray(signal_window, dtype=np.float64)
        t = np.asarray(time_window, dtype=np.float64)
        if len(sig) < 50 or len(sig) != len(t):
            return True, None

        sig = sig - np.mean(sig)
        std = np.std(sig)
        if std < 1e-6:
            return False, None
        sig = sig / std

        fs = 1.0 / np.median(np.diff(t))
        min_distance = int(max(0.3 * fs, fs * 60.0 / 220.0))
        peaks, _ = signal.find_peaks(sig, distance=min_distance, prominence=0.1)
        if len(peaks) < 3:
            return False, None

        ibis = np.diff(t[peaks])
        if np.any(ibis <= 0):
            return False, None
        ibi_mean = float(np.mean(ibis))
        ibi_std = float(np.std(ibis))
        if ibi_mean <= 0:
            return False, None

        bpm_from_ibi = 60.0 / ibi_mean
        cv = ibi_std / ibi_mean
        if cv > 0.25:
            return False, bpm_from_ibi
        if abs(bpm_from_ibi - candidate_bpm) > 10.0:
            return False, bpm_from_ibi
        return True, bpm_from_ibi

    def _harmonic_resolution(self, signal_window, time_window, candidate_bpm):
        if signal_window is None or time_window is None or candidate_bpm <= 0:
            return candidate_bpm, "f"

        sig = np.asarray(signal_window, dtype=np.float64)
        t = np.asarray(time_window, dtype=np.float64)
        if len(sig) < 50 or len(sig) != len(t):
            return candidate_bpm, "f"

        dt = np.median(np.diff(t))
        if dt <= 0:
            return candidate_bpm, "f"
        fs = 1.0 / dt
        sig = sig - np.mean(sig)

        fft_vals = np.fft.rfft(sig)
        freqs = np.fft.rfftfreq(len(sig), d=1.0 / fs)
        if len(freqs) == 0:
            return candidate_bpm, "f"

        f0 = candidate_bpm / 60.0
        if f0 <= 0:
            return candidate_bpm, "f"

        def nearest_index(target_f):
            if target_f <= 0:
                return None
            idx = int(np.argmin(np.abs(freqs - target_f)))
            if idx < 0 or idx >= len(freqs):
                return None
            return idx

        idx_f = nearest_index(f0)
        idx_2f = nearest_index(2.0 * f0)
        idx_half = nearest_index(0.5 * f0)

        def amp_phase(idx):
            if idx is None:
                return 0.0, None
            val = fft_vals[idx]
            return float(np.abs(val)), float(np.angle(val))

        amp_f, phase_f = amp_phase(idx_f)
        amp_2f, phase_2f = amp_phase(idx_2f)
        amp_half, phase_half = amp_phase(idx_half)

        def phase_stability_score(phase, last_phase):
            if phase is None or last_phase is None:
                return 0.5
            diff = abs(phase - last_phase)
            diff = min(diff, 2.0 * np.pi - diff)
            return float(1.0 / (1.0 + diff))

        score_f_phase = phase_stability_score(phase_f, self._last_phase_f)
        score_2f_phase = phase_stability_score(phase_2f, self._last_phase_2f)
        score_half_phase = phase_stability_score(phase_half, self._last_phase_half)

        amp_total = amp_f + amp_2f + amp_half + 1e-6
        w_f = amp_f / amp_total
        w_2f = amp_2f / amp_total
        w_half = amp_half / amp_total

        score_f = w_f * 0.7 + score_f_phase * 0.3
        score_2f = w_2f * 0.7 + score_2f_phase * 0.3
        score_half = w_half * 0.7 + score_half_phase * 0.3

        candidates = [
            (score_f, f0 * 60.0, "f", phase_f),
            (score_2f, 2.0 * f0 * 60.0, "2f", phase_2f),
            (score_half, 0.5 * f0 * 60.0, "f/2", phase_half),
        ]

        best_score, best_bpm, tag, phase_sel = max(candidates, key=lambda x: x[0])

        if tag == "f":
            self._last_phase_f = phase_sel
        elif tag == "2f":
            self._last_phase_2f = phase_sel
        elif tag == "f/2":
            self._last_phase_half = phase_sel

        return best_bpm, tag

    def update(self, candidate_bpm, sqi_final, peak_sharpness, harmonic_ratio, motion_metric, signal_window=None, time_window=None, timestamp=None):
        now = time.time() if timestamp is None else float(timestamp)

        if self.last_update_time is None:
            self.last_update_time = now

        if sqi_final is None:
            sqi_final = 0.0

        self._update_sqi_freeze_state(sqi_final)

        stabilized_before = self.current_bpm

        if self._sqi_freeze:
            self._candidate_history.append((candidate_bpm, sqi_final))
            self._sqi_history.append(sqi_final)
            return RhythmUpdateResult(self.current_bpm, "hold", "sqi_low_freeze", "f", self.confidence)

        if candidate_bpm is None or candidate_bpm <= 0:
            self._candidate_history.append((0.0, sqi_final))
            self._sqi_history.append(sqi_final)
            return RhythmUpdateResult(self.current_bpm, "hold", "no_candidate", "f", self.confidence)

        dt = now - self.last_update_time
        delta_limit = self._time_scaled_delta_limit(motion_metric, dt)
        if self.current_bpm > 0 and abs(candidate_bpm - self.current_bpm) > delta_limit:
            self._candidate_history.append((candidate_bpm, sqi_final))
            self._sqi_history.append(sqi_final)
            return RhythmUpdateResult(self.current_bpm, "reject", "delta_exceeds_physiology", "f", self.confidence)

        if self._reject_single_window_spike(candidate_bpm):
            self._candidate_history.append((candidate_bpm, sqi_final))
            self._sqi_history.append(sqi_final)
            return RhythmUpdateResult(self.current_bpm, "reject", "single_window_spike", "f", self.confidence)

        td_ok, bpm_from_ibi = self._time_domain_validation(signal_window, time_window, candidate_bpm)
        if not td_ok:
            self._candidate_history.append((candidate_bpm, sqi_final))
            self._sqi_history.append(sqi_final)
            return RhythmUpdateResult(self.current_bpm, "reject", "time_domain_mismatch", "f", self.confidence)

        resolved_bpm, harmonic_tag = self._harmonic_resolution(signal_window, time_window, candidate_bpm)

        if self.current_bpm <= 0:
            self.current_bpm = resolved_bpm
            self.confidence = max(0.1, min(1.0, sqi_final))
            self.last_update_time = now
            self._candidate_history.append((candidate_bpm, sqi_final))
            self._sqi_history.append(sqi_final)
            return RhythmUpdateResult(self.current_bpm, "accept", "initial_lock", harmonic_tag, self.confidence)

        alpha = min(0.4, max(0.1, sqi_final * 0.4))
        new_bpm = (1.0 - alpha) * self.current_bpm + alpha * resolved_bpm
        self.current_bpm = new_bpm
        self.confidence = max(self.confidence * 0.9, 0.0)
        self.confidence = min(1.0, self.confidence + 0.1 * sqi_final)
        self.last_update_time = now

        self._candidate_history.append((candidate_bpm, sqi_final))
        self._sqi_history.append(sqi_final)

        if abs(self.current_bpm - stabilized_before) < 0.5:
            decision = "hold"
            reason = "stable_no_change"
        else:
            decision = "accept"
            reason = "smooth_update"

        return RhythmUpdateResult(self.current_bpm, decision, reason, harmonic_tag, self.confidence)

