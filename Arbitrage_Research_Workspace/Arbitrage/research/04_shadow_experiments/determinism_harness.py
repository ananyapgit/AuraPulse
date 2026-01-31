"""
Determinism Harness (Shadow/Offline)

TODO:
- Re-run identical deal snapshots multiple times.
- Log primary reasons per run to results/determinism_log.csv.
- Diagnose any determinism violations (no production changes).
"""

import csv
import os
from datetime import datetime

def write_header(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["deal_id","run_index","primary_reason","secondary_reasons","timestamp","notes"])

def append_row(path, deal_id, run_index, primary_reason, secondary_reasons):
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([deal_id, run_index, primary_reason, secondary_reasons, datetime.utcnow().isoformat(), "TODO"])

def main():
    out_path = os.path.join(os.path.dirname(__file__), "results", "determinism_log.csv")
    write_header(out_path)
    # TODO: Load frozen snapshots and loop runs
    for i in range(3):
        append_row(out_path, "DEAL-EXAMPLE-1", i, "REASON_X", "[]")

if __name__ == "__main__":
    main()

