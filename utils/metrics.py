import csv
import math
import os
from typing import List, Tuple
import statistics
import glob
import ast

def read_validation_csv(path: str, bpm_column: str = "SSM_BPM") -> Tuple[List[float], List[float], List[float]]:
    """
    Read validation CSV and return lists for BPM, GroundTruth_BPM, SQI.
    Expects header: Timestamp,SSM_BPM,Autocorr_BPM,SQI,GroundTruth_BPM,Marker
    """
    bpm = []
    truth = []
    sqi = []
    with open(path, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            marker = row.get('Marker', '')
            # Skip sync markers
            if marker and marker.strip().upper() == 'SYNC':
                continue
            try:
                est_bpm = float(row.get(bpm_column, '0') or 0)
                gt_bpm = float(row.get('GroundTruth_BPM', '0') or 0)
                sqi_val = float(row.get('SQI', '0') or 0)
            except:
                continue
            if est_bpm > 0 and gt_bpm > 0:
                bpm.append(est_bpm)
                truth.append(gt_bpm)
                sqi.append(sqi_val)
    return bpm, truth, sqi

def mae(ssm: List[float], truth: List[float]) -> float:
    if not ssm or not truth or len(ssm) != len(truth):
        return float('nan')
    return sum(abs(a - b) for a, b in zip(ssm, truth)) / len(ssm)

def rmse(ssm: List[float], truth: List[float]) -> float:
    if not ssm or not truth or len(ssm) != len(truth):
        return float('nan')
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(ssm, truth)) / len(ssm))

def pearson_r(ssm: List[float], truth: List[float]) -> float:
    if not ssm or not truth or len(ssm) != len(truth):
        return float('nan')
    n = len(ssm)
    mean_ssm = sum(ssm) / n
    mean_truth = sum(truth) / n
    cov = sum((a - mean_ssm) * (b - mean_truth) for a, b in zip(ssm, truth))
    var_ssm = sum((a - mean_ssm) ** 2 for a in ssm)
    var_truth = sum((b - mean_truth) ** 2 for b in truth)
    denom = math.sqrt(var_ssm * var_truth)
    if denom == 0:
        return float('nan')
    return cov / denom

def std_error(ssm: List[float], truth: List[float]) -> float:
    if not ssm or not truth or len(ssm) != len(truth):
        return float('nan')
    errors = [a - b for a, b in zip(ssm, truth)]
    mean_error = sum(errors) / len(errors)
    variance = sum((e - mean_error) ** 2 for e in errors) / len(errors)
    return math.sqrt(variance)

def compute_metrics(path: str) -> dict:
    bpm, truth, _ = read_validation_csv(path)
    return {
        "MAE": mae(bpm, truth),
        "RMSE": rmse(bpm, truth),
        "StdDev_Error": std_error(bpm, truth),
        "PearsonR": pearson_r(bpm, truth)
    }

def read_research_csv_rows(path: str) -> List[dict]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows

def safe_float(v, default=0.0):
    try:
        return float(v)
    except:
        return default

def parse_sqi_components(val: str) -> dict:
    if not val:
        return {}
    try:
        return ast.literal_eval(val)
    except:
        return {}

def compute_estimator_reliability(research_csv_path: str, output_csv_path: str):
    rows = read_research_csv_rows(research_csv_path)
    finals = [safe_float(r.get("final_bpm", 0.0)) for r in rows if safe_float(r.get("final_bpm", 0.0)) > 0]
    session_median = statistics.median(finals) if finals else 0.0
    metrics = {
        "fft": {"errors": [], "fail_count": 0, "N": 0},
        "autocorr": {"errors": [], "fail_count": 0, "N": 0},
        "psd": {"errors": [], "fail_count": 0, "N": 0}
    }
    for r in rows:
        gt = safe_float(r.get("gt_bpm", 0.0))
        bpm_fft = safe_float(r.get("bpm_fft", 0.0))
        bpm_auto = safe_float(r.get("bpm_autocorr", 0.0))
        bpm_psd = safe_float(r.get("bpm_psd", 0.0))
        ref = gt if gt > 0 else session_median
        if ref > 0:
            e_fft = abs(bpm_fft - ref)
            e_auto = abs(bpm_auto - ref)
            e_psd = abs(bpm_psd - ref)
            metrics["fft"]["errors"].append(e_fft); metrics["fft"]["N"] += 1; metrics["fft"]["fail_count"] += 1 if e_fft > 10.0 else 0
            metrics["autocorr"]["errors"].append(e_auto); metrics["autocorr"]["N"] += 1; metrics["autocorr"]["fail_count"] += 1 if e_auto > 10.0 else 0
            metrics["psd"]["errors"].append(e_psd); metrics["psd"]["N"] += 1; metrics["psd"]["fail_count"] += 1 if e_psd > 10.0 else 0
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["estimator", "mean_abs_error", "failure_rate"])
        for est in ["fft", "autocorr", "psd"]:
            N = metrics[est]["N"]
            mae_val = mae(metrics[est]["errors"], [0]*len(metrics[est]["errors"])) if N > 0 else float("nan")
            failure_rate = (metrics[est]["fail_count"] / N) if N > 0 else float("nan")
            writer.writerow([est, mae_val, failure_rate])

def write_estimator_error_diagnostics(research_csv_path: str, output_csv_path: str):
    rows = read_research_csv_rows(research_csv_path)
    finals = [safe_float(r.get("final_bpm", 0.0)) for r in rows if safe_float(r.get("final_bpm", 0.0)) > 0]
    session_median = statistics.median(finals) if finals else 0.0
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["window_id", "estimator", "error", "motion_mag", "band_power", "autocorr_peak"])
        for r in rows:
            gt = safe_float(r.get("gt_bpm", 0.0))
            motion = safe_float(r.get("motion_magnitude", 0.0))
            band_power = safe_float(r.get("band_power", 0.0))
            ac_peak = safe_float(r.get("SQI_Peak", 0.0))
            win_id = r.get("window_id", "")
            ref = gt if gt > 0 else session_median
            for est_key, bpm_key in [("fft", "bpm_fft"), ("autocorr", "bpm_autocorr"), ("psd", "bpm_psd")]:
                bpm = safe_float(r.get(bpm_key, 0.0))
                err = abs(bpm - ref) if ref > 0 else float("nan")
                writer.writerow([win_id, est_key, err, motion, band_power, ac_peak])
 
def write_estimator_error_vs_motion(research_csv_path: str, output_csv_path: str):
    rows = read_research_csv_rows(research_csv_path)
    finals = [safe_float(r.get("final_bpm", 0.0)) for r in rows if safe_float(r.get("final_bpm", 0.0)) > 0]
    session_median = statistics.median(finals) if finals else 0.0
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["estimator", "motion_mag", "error"])
        for r in rows:
            gt = safe_float(r.get("gt_bpm", 0.0))
            motion = safe_float(r.get("motion_magnitude", 0.0))
            ref = gt if gt > 0 else session_median
            for est_key, bpm_key in [("fft", "bpm_fft"), ("autocorr", "bpm_autocorr"), ("psd", "bpm_psd")]:
                bpm = safe_float(r.get(bpm_key, 0.0))
                err = abs(bpm - ref) if ref > 0 else float("nan")
                writer.writerow([est_key, motion, err])
 
def write_estimator_error_vs_bandpower(research_csv_path: str, output_csv_path: str):
    rows = read_research_csv_rows(research_csv_path)
    finals = [safe_float(r.get("final_bpm", 0.0)) for r in rows if safe_float(r.get("final_bpm", 0.0)) > 0]
    session_median = statistics.median(finals) if finals else 0.0
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["estimator", "band_power", "error"])
        for r in rows:
            gt = safe_float(r.get("gt_bpm", 0.0))
            band_power = safe_float(r.get("band_power", 0.0))
            ref = gt if gt > 0 else session_median
            for est_key, bpm_key in [("fft", "bpm_fft"), ("autocorr", "bpm_autocorr"), ("psd", "bpm_psd")]:
                bpm = safe_float(r.get(bpm_key, 0.0))
                err = abs(bpm - ref) if ref > 0 else float("nan")
                writer.writerow([est_key, band_power, err])

def accuracy_report(research_csv_path: str, output_csv_path: str):
    rows = read_research_csv_rows(research_csv_path)
    gt_vals = []
    final_vals = []
    motion_norms = []
    confs = []
    abs_errors = []
    for r in rows:
        gt = safe_float(r.get("gt_bpm", 0.0))
        final_bpm = safe_float(r.get("final_bpm", 0.0))
        motion_mag = safe_float(r.get("motion_magnitude", 0.0))
        conf = safe_float(r.get("confidence", 0.0))
        gt_vals.append(gt)
        final_vals.append(final_bpm)
        motion_norms.append(max(0.0, min(1.0, motion_mag / 2.0)))
        abs_errors.append(abs(final_bpm - gt) if gt > 0 else float("nan"))
        confs.append(conf)
    rest_indices = [i for i, m in enumerate(motion_norms) if m <= 0.5 and gt_vals[i] > 0]
    motion_indices = [i for i, m in enumerate(motion_norms) if m > 0.5 and gt_vals[i] > 0]
    def compute_group(indices):
        if not indices:
            return float("nan"), float("nan")
        errs = [abs(final_vals[i] - gt_vals[i]) for i in indices]
        pct_within_5 = sum(1 for e in errs if e <= 5.0) / len(errs) if errs else float("nan")
        return mae(errs, [0]*len(errs)), pct_within_5
    mae_rest, pct5_rest = compute_group(rest_indices)
    mae_motion, pct5_motion = compute_group(motion_indices)
    valid_indices = [i for i, gt in enumerate(gt_vals) if gt > 0 and not math.isnan(abs_errors[i])]
    conf_list = [confs[i] for i in valid_indices]
    err_list = [abs_errors[i] for i in valid_indices]
    corr_conf_err = pearson_r(conf_list, err_list) if err_list else float("nan")
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["condition", "MAE", "pct_within_5bpm"])
        writer.writerow(["rest", mae_rest, pct5_rest])
        writer.writerow(["motion", mae_motion, pct5_motion])
        writer.writerow(["corr_confidence_error", corr_conf_err])

def write_validation_metrics(research_csv_path: str, output_csv_path: str):
    rows = read_research_csv_rows(research_csv_path)
    gt_vals = []
    final_vals = []
    confs = []
    for r in rows:
        gt = safe_float(r.get("gt_bpm", 0.0))
        final_bpm = safe_float(r.get("final_bpm", 0.0))
        conf = safe_float(r.get("confidence", 0.0))
        gt_vals.append(gt)
        final_vals.append(final_bpm)
        confs.append(conf)
    valid = [(f, g, c) for f, g, c in zip(final_vals, gt_vals, confs) if g > 0 and f > 0]
    if not valid:
        with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["overall_mae", "pct_within_5bpm", "corr_confidence_error"])
            writer.writerow([float("nan"), float("nan"), float("nan")])
        return
    finals = [v[0] for v in valid]
    gts = [v[1] for v in valid]
    confs2 = [v[2] for v in valid]
    overall_mae = mae(finals, gts)
    pct5 = sum(1 for a, b in zip(finals, gts) if abs(a - b) <= 5.0) / len(finals)
    corr_conf_err = pearson_r(confs2, [abs(a - b) for a, b in zip(finals, gts)])
    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["overall_mae", "pct_within_5bpm", "corr_confidence_error"])
        writer.writerow([overall_mae, pct5, corr_conf_err])

def latest_research_csv(logs_dir: str) -> str:
    files = glob.glob(os.path.join(logs_dir, "research_session_*.csv"))
    if not files:
        return ""
    return max(files, key=os.path.getctime)

def latest_two_research_csvs(logs_dir: str) -> list:
    files = sorted(glob.glob(os.path.join(logs_dir, "research_session_*.csv")), key=os.path.getctime)
    return files[-2:] if len(files) >= 2 else files

def pearson_list_pairs(pairs: List[tuple]) -> float:
    if not pairs:
        return float("nan")
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    return pearson_r(xs, ys)


def read_research_csv(path: str):
    bpm_candidate = []
    bpm_stabilized = []
    timestamps = []
    with open(path, "r") as f:
        header = f.readline().strip().split(",")
        idx_time = header.index("Timestamp") if "Timestamp" in header else None
        idx_cand = header.index("Candidate_BPM") if "Candidate_BPM" in header else None
        idx_stab = header.index("Stabilized_BPM") if "Stabilized_BPM" in header else None
        for line in f:
            if not line.strip():
                continue
            parts = line.strip().split(",")
            if idx_cand is not None and idx_cand < len(parts):
                try:
                    bpm_candidate.append(float(parts[idx_cand]))
                except ValueError:
                    bpm_candidate.append(0.0)
            if idx_stab is not None and idx_stab < len(parts):
                try:
                    bpm_stabilized.append(float(parts[idx_stab]))
                except ValueError:
                    bpm_stabilized.append(0.0)
            if idx_time is not None and idx_time < len(parts):
                timestamps.append(parts[idx_time])
    return bpm_candidate, bpm_stabilized, timestamps


def stability_score(bpm_series):
    if not bpm_series:
        return 0.0
    diffs = [abs(bpm_series[i] - bpm_series[i - 1]) for i in range(1, len(bpm_series))]
    if not diffs:
        return 0.0
    return float(np.mean(diffs))

if __name__ == "__main__":
    import argparse
    import os
    import glob

    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", help="Path to CSV file or directory containing logs. Defaults to 'logs/'")
    parser.add_argument("--column", default="Autocorr_BPM")
    parser.add_argument("--research", action="store_true")
    args = parser.parse_args()

    target_path = args.path
    if not target_path:
        target_path = os.path.join(os.getcwd(), "logs")

    if args.research:
        logs_dir = target_path if os.path.isdir(target_path) else os.path.dirname(target_path)
        research_csv = latest_research_csv(logs_dir)
        if not research_csv:
            print("FAIL: No research_session_*.csv found")
            exit(1)
        summary_path = os.path.join(logs_dir, "estimator_reliability_summary.csv")
        diagnostics_path = os.path.join(logs_dir, "estimator_error_diagnostics.csv")
        report_path = os.path.join(logs_dir, "accuracy_report.csv")
        motion_path = os.path.join(logs_dir, "estimator_error_vs_motion.csv")
        band_path = os.path.join(logs_dir, "estimator_error_vs_bandpower.csv")
        validation_metrics_path = os.path.join(logs_dir, "validation_metrics.csv")
        compute_estimator_reliability(research_csv, summary_path)
        write_estimator_error_diagnostics(research_csv, diagnostics_path)
        accuracy_report(research_csv, report_path)
        write_estimator_error_vs_motion(research_csv, motion_path)
        write_estimator_error_vs_bandpower(research_csv, band_path)
        write_validation_metrics(research_csv, validation_metrics_path)
        print("OK")
        exit(0)
    else:
        if os.path.isdir(target_path):
            val_files = glob.glob(os.path.join(target_path, "validation_session_*.csv"))
            if val_files:
                 target_path = max(val_files, key=os.path.getctime)
                 print(f"Auto-selected latest validation log: {target_path}")
            else:
                 csv_files = glob.glob(os.path.join(target_path, "session_*.csv"))
                 if not csv_files:
                     print(f"No validation_session_*.csv or session_*.csv files found in {target_path}")
                     exit(1)
                 target_path = max(csv_files, key=os.path.getctime)
                 print(f"Auto-selected latest session log: {target_path}")
        
        if not os.path.exists(target_path):
             print(f"Error: File not found: {target_path}")
             exit(1)

    bpm, truth, sqi = read_validation_csv(target_path, bpm_column=args.column)
    metrics = {
        "MAE": mae(bpm, truth),
        "RMSE": rmse(bpm, truth),
        "StdDev_Error": std_error(bpm, truth),
        "PearsonR": pearson_r(bpm, truth),
        "Confidence_Mean": sum(sqi)/len(sqi) if sqi else 0.0,
        "N": len(bpm),
        "Column": args.column,
    }
    print(metrics)

    # Optional: If called in research mode separately, write before_after_mae.csv comparing last two sessions
    try:
        logs_dir = os.path.join(os.getcwd(), "logs")
        two = latest_two_research_csvs(logs_dir)
        if len(two) == 2:
            out_path = os.path.join(logs_dir, "before_after_mae.csv")
            def overall_mae(path):
                rows = read_research_csv_rows(path)
                finals = [safe_float(r.get("final_bpm", 0.0)) for r in rows]
                gts = [safe_float(r.get("gt_bpm", 0.0)) for r in rows]
                valid = [(f, g) for f, g in zip(finals, gts) if g > 0 and f > 0]
                if not valid:
                    return float("nan")
                return mae([v[0] for v in valid], [v[1] for v in valid])
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["file", "overall_mae"])
                w.writerow([os.path.basename(two[0]), overall_mae(two[0])])
                w.writerow([os.path.basename(two[1]), overall_mae(two[1])])
    except:
        pass
