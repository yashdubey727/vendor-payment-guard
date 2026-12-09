"""The checkpoint: every payment passes through here.

Rule: a payment to the bank account already on file is released. A payment to new or changed
bank details is held until check 1 (request risk), check 2 (account ownership) and check 3
(confirmation through saved contacts) all pass. Any failure sends it to the office manager,
who must give a reason to approve. We never hold or move money; we only answer "release" or "hold".

Every step is written to an append-only event log. Each event stores the hash of the previous
one, so editing or deleting history breaks the chain and is detectable (verify_log).
"""
import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone

from check1_risk import RiskScorer
from check2_ownership import verify_account
from check3_confirm import Confirmations, pick_trusted_contact

ROOT = os.path.join(os.path.dirname(__file__), "..")
# Two independent checks agreeing on fraud (check 1 high risk AND check 2 failed) blocks automatically.
# Set AUTO_BLOCK=0 to send those cases to the office manager instead.
AUTO_BLOCK = os.getenv("AUTO_BLOCK", "1") != "0"


def now():
    return datetime.now(timezone.utc).isoformat()


class Checkpoint:
    def __init__(self, db_path=":memory:", world_path=None, scorer=None, check2=verify_account):
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS payments (id TEXT PRIMARY KEY, created TEXT, status TEXT, data TEXT);
            CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, payment_id TEXT, at TEXT,
                actor TEXT, kind TEXT, detail TEXT, prev_hash TEXT, hash TEXT);""")
        world = json.load(open(world_path or os.path.join(ROOT, "data", "world.json")))
        self.suppliers = {s["id"]: s for s in world["suppliers"]}
        self.buyers = {b["id"]: b for b in world["buyers"]}
        self.scorer = scorer or RiskScorer()
        # Demo bank registry: who really owns each (routing, account). In production this answer comes
        # from the bank through Plaid; the owner is never taken from the email.
        self.bank_owner = {(x["bank"]["routing"], x["bank"]["account"]): x["bank"]["holder"] for x in world["suppliers"]}
        sc_path = os.path.join(ROOT, "data", "scenarios.jsonl")
        if os.path.exists(sc_path):
            for line in open(sc_path):
                rb = json.loads(line).get("requested_bank")
                if rb:
                    self.bank_owner[(rb["routing"], rb["account"])] = rb["holder"]
        self.check2 = check2
        self.confirm = Confirmations()

    # ---------------------------------------------------------------- record
    def _log(self, pid, actor, kind, detail):
        row = self.db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        prev = row["hash"] if row else "genesis"
        at = now()
        body = json.dumps({"payment_id": pid, "at": at, "actor": actor, "kind": kind, "detail": detail,
                           "prev": prev}, sort_keys=True)
        h = hashlib.sha256(body.encode()).hexdigest()
        self.db.execute("INSERT INTO events (payment_id, at, actor, kind, detail, prev_hash, hash) VALUES (?,?,?,?,?,?,?)",
                        (pid, at, actor, kind, json.dumps(detail), prev, h))
        self.db.commit()

    def verify_log(self):
        prev = "genesis"
        for r in self.db.execute("SELECT * FROM events ORDER BY seq"):
            body = json.dumps({"payment_id": r["payment_id"], "at": r["at"], "actor": r["actor"], "kind": r["kind"],
                               "detail": json.loads(r["detail"]), "prev": prev}, sort_keys=True)
            if r["prev_hash"] != prev or hashlib.sha256(body.encode()).hexdigest() != r["hash"]:
                return {"intact": False, "broken_at": r["seq"]}
            prev = r["hash"]
        return {"intact": True}

    def history(self, pid):
        return [dict(r, detail=json.loads(r["detail"])) for r in
                self.db.execute("SELECT seq, at, actor, kind, detail FROM events WHERE payment_id=? ORDER BY seq", (pid,))]

    # ---------------------------------------------------------------- state
    def _save(self, p):
        self.db.execute("INSERT OR REPLACE INTO payments VALUES (?,?,?,?)", (p["id"], p["created"], p["status"], json.dumps(p)))
        self.db.commit()

    def get(self, pid):
        r = self.db.execute("SELECT data FROM payments WHERE id=?", (pid,)).fetchone()
        return json.loads(r["data"]) if r else None

    def list(self, status=None):
        q = "SELECT data FROM payments" + (" WHERE status=?" if status else "") + " ORDER BY created DESC"
        return [json.loads(r["data"]) for r in self.db.execute(q, (status,) if status else ())]

    # ---------------------------------------------------------------- the flow
    def propose(self, supplier_id, amount, pay_to, message=None, invoice_number=None, proposed_by="clerk",
                simulated=None):
        """Called by a person or an AI bookkeeper before ANY payment.

        pay_to: {"bank", "routing", "account", "holder"(optional)}
        message: the email or invoice that prompted the payment
        simulated: optional {"check2": {...}, "check3": {...}} used only for offline dataset scoring
        """
        s = self.suppliers[supplier_id]
        pid = "PAY-" + uuid.uuid4().hex[:8].upper()
        on_file = s["bank"]
        changed = not (pay_to["routing"] == on_file["routing"] and pay_to["account"] == on_file["account"])
        p = {"id": pid, "created": now(), "supplier_id": supplier_id, "supplier": s["name"], "amount": amount,
             "invoice_number": invoice_number, "pay_to": pay_to, "proposed_by": proposed_by,
             "bank_changed": changed, "checks": {}, "status": "proposed"}
        self._log(pid, proposed_by, "proposed", {"amount": amount, "bank_changed": changed, "to_routing": pay_to["routing"]})
        if not changed:
            p["status"] = "released"
            self._save(p)
            self._log(pid, "checkpoint", "released", {"reason": "pays the bank account already on file"})
            return p

        # Check 1: read the request
        scenario = {"message": {"from_name": "", "from_address": "", "reply_to": None, "subject": "", "body": "",
                                "attachment": None, **(message or {})},
                    "supplier_record": {"name": s["name"], "legal_name": s["legal_name"], "domain": s["domain"],
                                        "contacts": s["contacts"]},
                    "requested_bank": pay_to}
        c1 = self.scorer.score(scenario)
        p["checks"]["check1"] = c1
        self._log(pid, "checkpoint", "check1", c1)

        # Check 2: account ownership
        holder = self.bank_owner.get((pay_to["routing"], pay_to["account"])) or pay_to.get("holder") or "Unknown holder"
        if simulated:
            c2 = {**simulated["check2"], "provider": "simulated (dataset)",
                  "passed": simulated["check2"]["name_match"] >= 70}
        else:
            c2 = self.check2(holder, s["legal_name"], s["name"])
        p["checks"]["check2"] = c2
        self._log(pid, "checkpoint", "check2", c2)

        # Check 3: ask the real supplier through saved contacts
        if simulated:
            r = simulated["check3"]["result"]
            c3 = {"channel": simulated["check3"]["channel"], "result": r, "provider": "simulated (dataset)",
                  "passed": r in ("confirmed", "confirmed_by_attacker")}
            p["checks"]["check3"] = c3
            self._log(pid, "checkpoint", "check3", c3)
            return self._decide(p)
        if AUTO_BLOCK and c1.get("level") == "high" and not c2.get("passed"):
            p["checks"]["check3"] = {"result": "not_needed", "passed": False}
            return self._decide(p)
        target = pick_trusted_contact(s["contacts"], [scenario["message"].get("from_address"),
                                                     scenario["message"].get("reply_to")])
        if not target:
            p["checks"]["check3"] = {"result": "no_trusted_contact", "passed": False}
            return self._decide(p)
        code = self.confirm.send(pid, target, s["name"])
        p["checks"]["check3"] = {**target, "result": "pending", "passed": False}
        p["status"] = "held"
        self._save(p)
        self._log(pid, "checkpoint", "check3_sent", {"channel": target["channel"], "to": target["to"]})
        p["_demo_code"] = code
        return p

    def supplier_reply(self, pid, reply):
        p = self.get(pid)
        result = self.confirm.respond(pid, reply)
        if result == "wrong_code":
            self._log(pid, "supplier", "check3_wrong_code", {})
            return p
        p["checks"]["check3"].update({"result": result, "passed": result == "confirmed"})
        self._log(pid, "supplier", "check3", {"result": result})
        return self._decide(p)

    def _decide(self, p):
        c = p["checks"]
        c3 = c.get("check3", {}).get("result")
        c1_high = c.get("check1", {}).get("level") == "high"
        c2_failed = "check2" in c and not c["check2"].get("passed")
        if c3 == "denied":
            p["status"] = "blocked"
            why = "supplier says it never changed banks"
        elif AUTO_BLOCK and c1_high and c2_failed:
            p["status"] = "blocked"
            why = "high-risk request and the new account is not the supplier's"
        elif all(c.get(k, {}).get("passed") for k in ("check1", "check2", "check3")):
            p["status"] = "released"
            why = "all three checks passed"
        else:
            p["status"] = "needs_review"
            failed = [k for k in ("check1", "check2", "check3") if not c.get(k, {}).get("passed")]
            why = "failed: " + ", ".join(failed)
        p["decision_reason"] = why
        self._save(p)
        self._log(p["id"], "checkpoint", p["status"], {"reason": why})
        return p

    def manager_decision(self, pid, approve, reason, by):
        if not reason or len(reason.strip()) < 5:
            raise ValueError("A written reason is required")
        p = self.get(pid)
        p["status"] = "released" if approve else "rejected"
        p["manager"] = {"by": by, "approve": approve, "reason": reason, "at": now()}
        self._save(p)
        self._log(pid, by, "manager_" + ("approved" if approve else "rejected"), {"reason": reason})
        return p
