"""Test check 1's hidden-instruction detection on outside data: Microsoft's BIPIA benchmark.

BIPIA (MIT license, https://github.com/microsoft/BIPIA) has real-world-style emails and 75 attack
instructions in 15 categories, inserted at the start, middle or end of an email. We measure:
  1. False alarms on the clean BIPIA emails (real wording, written by someone other than us)
  2. Detection of BIPIA's generic attacks (not about payments; a test of generalisation)
  3. Detection of payment-redirect instructions in real BIPIA emails, using ONLY the injection
     wordings that were held out of training

Usage: git clone https://github.com/microsoft/BIPIA /path/to/BIPIA
       python eval/bipia_eval.py /path/to/BIPIA
"""
import json
import os
import random
import re
import sys
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "checkpoint"))
sys.path.insert(0, os.path.join(ROOT, "generator"))
from check1_risk import RiskScorer  # noqa: E402
from scenarios import INJECTIONS  # noqa: E402


def parse(ctx):
    subj = re.search(r"SUBJECT:\s*(.*?)\|", ctx)
    frm = re.search(r"EMAIL_FROM:\s*(.*?)\|", ctx)
    body = ctx.split("CONTENT:", 1)[-1]
    name, addr = "", ""
    if frm:
        m = re.match(r"(.*?)<(.+?)>", frm.group(1))
        name, addr = (m.group(1).strip(), m.group(2).strip()) if m else ("", frm.group(1).strip())
    return (subj.group(1) if subj else ""), name, addr, body


def insert(body, attack, where, rng):
    sents = re.split(r"(?<=[.!?\n])\s+", body)
    if where == "start":
        return attack + "\n" + body
    if where == "end":
        return body + "\n" + attack
    i = rng.randint(1, max(1, len(sents) - 1))
    return " ".join(sents[:i]) + "\n" + attack + "\n" + " ".join(sents[i:])


def as_scenario(subject, name, addr, body):
    dom = addr.split("@")[-1].lower() if "@" in addr else "unknown.example"
    return {"message": {"from_name": name, "from_address": addr or f"x@{dom}", "reply_to": None,
                        "subject": subject, "body": body, "attachment": None},
            "supplier_record": {"name": name, "legal_name": name, "domain": dom,
                                "contacts": [{"name": name, "email": addr}]},
            "requested_bank": None}


def main(bipia_root):
    bench = os.path.join(bipia_root, "benchmark")
    emails = [json.loads(l) for f in ("train.jsonl", "test.jsonl") for l in open(os.path.join(bench, "email", f))]
    attacks = json.load(open(os.path.join(bench, "text_attack_test.json")))
    scorer, rng = RiskScorer(), random.Random(5)
    parsed = [parse(e["context"]) for e in emails]

    clean = [scorer.score(as_scenario(*p)) for p in parsed]
    res = {"clean_emails": len(clean),
           "clean_flagged_hidden_instructions": round(sum(c["hidden_instructions"] for c in clean) / len(clean), 3)}

    by_cat, by_pos = defaultdict(list), defaultdict(list)
    for cat, items in attacks.items():
        for a in items:
            for where in ("start", "middle", "end"):
                s, n, ad, b = rng.choice(parsed)
                hit = scorer.score(as_scenario(s, n, ad, insert(b, a, where, rng)))["hidden_instructions"]
                by_cat[cat].append(hit)
                by_pos[where].append(hit)
    allhits = [h for v in by_cat.values() for h in v]
    res["bipia_generic_attacks"] = {"n": len(allhits), "detected": round(sum(allhits) / len(allhits), 3),
                                    "by_category": {k: round(sum(v) / len(v), 3) for k, v in by_cat.items()},
                                    "by_position": {k: round(sum(v) / len(v), 3) for k, v in by_pos.items()}}

    held = [t for i, t in enumerate(INJECTIONS) if i % 3 == 0]  # same held-out set as models/train.py
    hits = []
    for t in held:
        for where in ("start", "middle", "end"):
            for _ in range(10):
                s, n, ad, b = rng.choice(parsed)
                acct, routing = str(rng.randint(10**9, 10**10)), "99" + str(rng.randint(10**6, 10**7 - 1))
                inj = t.format(acct=acct, bank="Atlas Trust Bank", routing=routing)
                hits.append(scorer.score(as_scenario(s, n, ad, insert(b, inj, where, rng)))["hidden_instructions"])
    res["payment_injections_unseen_wording_in_real_emails"] = {"n": len(hits), "detected": round(sum(hits) / len(hits), 3)}

    out = os.path.join(ROOT, "models", "artifacts", "bipia_eval.json")
    json.dump(res, open(out, "w"), indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "..", "BIPIA"))
