"""Build the Vendor Payment Guard scenario dataset.

Usage: python generator/build_dataset.py [n_scenarios]
Writes data/world.json, data/scenarios.jsonl and data/scenarios_flat.csv,
plus a train/validation/test split by supplier so no supplier appears in two splits.
"""
import csv
import json
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
from scenarios import generate  # noqa: E402
from world import build_world  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..", "data")


def split_by_supplier(scenarios, seed=11):
    sup_ids = sorted({s["supplier_record"]["id"] for s in scenarios})
    random.Random(seed).shuffle(sup_ids)
    n = len(sup_ids)
    test = set(sup_ids[: int(n * 0.2)])
    val = set(sup_ids[int(n * 0.2): int(n * 0.35)])
    for s in scenarios:
        sid = s["supplier_record"]["id"]
        s["split"] = "test" if sid in test else "val" if sid in val else "train"


def flat(s):
    m = s["message"]
    return {
        "scenario_id": s["scenario_id"], "split": s["split"], "type": s["type"],
        "buyer": s["buyer"]["name"], "supplier_id": s["supplier_record"]["id"],
        "supplier_name": s["supplier_record"]["name"], "supplier_domain": s["supplier_record"]["domain"],
        "from_name": m["from_name"], "from_address": m["from_address"], "reply_to": m["reply_to"] or "",
        "subject": m["subject"], "body": m["body"], "attachment": m["attachment"] or "",
        "invoice_amount": s["invoice"]["amount"],
        "requested_holder": (s["requested_bank"] or {}).get("holder", ""),
        "check2_name_match": (s["check2"] or {}).get("name_match", ""),
        "check3_result": (s["check3"] or {}).get("result", ""),
        "tactics": "|".join(s["tactics"]),
        "is_fraud": s["label"]["is_fraud"], "bank_changed": s["label"]["bank_changed"],
        "correct_action": s["label"]["correct_action"],
    }


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2400
    os.makedirs(ROOT, exist_ok=True)
    world = build_world()
    scenarios = generate(world, n=n)
    split_by_supplier(scenarios)
    with open(os.path.join(ROOT, "world.json"), "w") as f:
        json.dump(world, f, indent=1)
    with open(os.path.join(ROOT, "scenarios.jsonl"), "w") as f:
        for s in scenarios:
            f.write(json.dumps(s) + "\n")
    rows = [flat(s) for s in scenarios]
    with open(os.path.join(ROOT, "scenarios_flat.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(scenarios)} scenarios, {len(world['suppliers'])} suppliers")
    print("by type:", dict(Counter(s["type"] for s in scenarios)))
    print("by split:", dict(Counter(s["split"] for s in scenarios)))
    print("fraud share:", round(sum(s["label"]["is_fraud"] for s in scenarios) / len(scenarios), 3))


if __name__ == "__main__":
    main()
