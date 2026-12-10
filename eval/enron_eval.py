"""False-alarm test on REAL business email: the Enron corpus (about 500,000 emails, public).

Our training data is synthetic. This test asks: on real people's payment-related emails, which
are legitimate, how often does check 1 raise a false alarm?

1. Download and extract the corpus (about 423 MB):
       https://www.cs.cmu.edu/~enron/enron_mail_20150507.tar.gz
2. python eval/enron_eval.py /path/to/maildir [max_emails]

Two settings are reported:
  * as_invoice:      the email is treated as an ordinary invoice to the account on file
  * as_bank_change:  worst case, the same email is treated as if it came with new bank details
"""
import email
import json
import os
import random
import re
import sys
from email import policy

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "checkpoint"))
from check1_risk import RiskScorer  # noqa: E402

PAYMENT = re.compile(r"\b(invoice|payment|remit|wire transfer|wire|ach|bank account|routing|past due|amount due|vendor)\b", re.I)


def walk(maildir, limit, seed=3):
    files = []
    for dirpath, _, names in os.walk(maildir):
        if any(p in dirpath for p in ("sent", "_sent_mail", "deleted_items")):
            continue
        files += [os.path.join(dirpath, n) for n in names]
    random.Random(seed).shuffle(files)
    out = []
    for f in files:
        try:
            msg = email.message_from_binary_file(open(f, "rb"), policy=policy.default)
            part = msg.get_body(preferencelist=("plain",))
            body = part.get_content() if part else ""
        except Exception:
            continue
        subject, frm = str(msg.get("subject", "")), str(msg.get("from", ""))
        if not PAYMENT.search(subject + " " + body[:3000]) or "@" not in frm:
            continue
        out.append({"subject": subject, "from": frm, "body": body[:4000], "file": f})
        if len(out) >= limit:
            break
    return out


def scenario(e, bank_change):
    addr = re.search(r"[\w.+-]+@[\w.-]+", e["from"]).group(0).lower()
    dom = addr.split("@")[1]
    return {"message": {"from_name": "", "from_address": addr, "reply_to": None, "subject": e["subject"],
                        "body": e["body"], "attachment": None},
            "supplier_record": {"name": dom.split(".")[0], "legal_name": dom.split(".")[0], "domain": dom,
                                "contacts": [{"name": "", "email": addr}]},
            "requested_bank": {"bank": "x", "routing": "990000000", "account": "0", "holder": dom} if bank_change else None}


def main(maildir, limit=2000):
    emails = walk(maildir, limit)
    scorer = RiskScorer()
    res = {}
    examples = []
    for mode in ("as_invoice", "as_bank_change"):
        flags = 0
        for e in emails:
            r = scorer.score(scenario(e, mode == "as_bank_change"))
            if not r["passed"]:
                flags += 1
                if mode == "as_bank_change" and len(examples) < 15:
                    examples.append({"subject": e["subject"][:90], "score": r["score"], "reasons": r["reasons"]})
        res[mode] = {"emails": len(emails), "false_alarm_rate": round(flags / max(1, len(emails)), 3)}
    res["examples_flagged"] = examples
    out = os.path.join(ROOT, "models", "artifacts", "enron_eval.json")
    json.dump(res, open(out, "w"), indent=2)
    print(json.dumps({k: v for k, v in res.items() if k != "examples_flagged"}, indent=2))
    print(f"\nSaved details to {out}. Paste the numbers above into the chat.")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2000)
