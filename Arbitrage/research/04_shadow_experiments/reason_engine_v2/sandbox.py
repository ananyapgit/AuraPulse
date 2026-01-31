import csv
import json
import os
from datetime import datetime

def load_s1_csv():
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "01_setup", "S1_recent_deals.csv"))
    deals = []
    if not os.path.exists(base):
        return deals
    with open(base, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            deals.append({
                "deal_id": row.get("deal_id"),
                "production_primary_reason": row.get("production_primary_reason"),
                "attributes_json": row.get("attributes_json"),
                "decision_trace_json": row.get("decision_trace_json"),
                "underlying_conditions_json": row.get("underlying_conditions_json")
            })
    return deals

def run_shadow_reasoning(deals):
    out = []
    for d in deals:
        out.append({
            "deal_id": d.get("deal_id"),
            "production_primary_reason": d.get("production_primary_reason"),
            "shadow_primary_reason": "TODO",
            "shadow_secondary_reasons": [],
            "shadow_score": 0.0,
            "timestamp": datetime.utcnow().isoformat(),
            "notes": "Placeholder entry. Replace with shadow results."
        })
    return out

def write_results(entries, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)

def main():
    deals = load_s1_csv()
    if not deals:
        deals = [{"deal_id": "DEAL-EXAMPLE-1", "production_primary_reason": "REASON_X"}]
    results = run_shadow_reasoning(deals)
    write_results(results, os.path.join(os.path.dirname(__file__), "results", "shadow_reasons.json"))

if __name__ == "__main__":
    main()
