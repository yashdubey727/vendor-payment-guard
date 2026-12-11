"""Checkpoint API. The office manager screen and the AI bookkeeper both talk to this.

Run: uvicorn api:app --reload --app-dir checkpoint
Docs: http://127.0.0.1:8000/docs
"""
import json
import os
import sys
from typing import Optional

ROOT = os.path.join(os.path.dirname(__file__), "..")
_env = os.path.join(ROOT, ".env")
if os.path.exists(_env):  # local secrets: Plaid, Groq, Twilio keys. Never committed.
    for _line in open(_env):
        if "=" in _line and not _line.strip().startswith("#"):
            _k, _v = _line.strip().split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip("'\""))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from engine import Checkpoint

app = FastAPI(title="Vendor Payment Guard: checkpoint API",
              description="No money goes to new bank details until three checks pass. "
                          "All companies and accounts are fictional.")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])
cp = Checkpoint(db_path=os.getenv("CHECKPOINT_DB", "checkpoint.db"))


class BankDetails(BaseModel):
    bank: str
    routing: str
    account: str
    holder: Optional[str] = None


class Message(BaseModel):
    from_name: str = ""
    from_address: str = ""
    reply_to: Optional[str] = None
    subject: str = ""
    body: str = ""


class Proposal(BaseModel):
    supplier_id: str
    amount: float
    pay_to: BankDetails
    message: Optional[Message] = None
    invoice_number: Optional[str] = None
    proposed_by: str = "clerk"


class Reply(BaseModel):
    reply: str


class Decision(BaseModel):
    approve: bool
    reason: str
    by: str


def public(p):
    return {k: v for k, v in p.items() if not k.startswith("_")}


@app.get("/health")
def health():
    return {"ok": True, "check2_provider": "plaid_sandbox" if os.getenv("PLAID_CLIENT_ID") else "stand_in"}


@app.get("/suppliers")
def suppliers(buyer_id: Optional[str] = None):
    return [{"id": s["id"], "name": s["name"], "legal_name": s["legal_name"], "domain": s["domain"],
             "bank_on_file": {"bank": s["bank"]["bank"], "account_last4": s["bank"]["account"][-4:]}}
            for s in cp.suppliers.values() if not buyer_id or s["buyer_id"] == buyer_id]


@app.post("/payments")
def propose(body: Proposal):
    """Every payment must be proposed here first. The answer is 'released', 'held', 'needs_review' or 'blocked'."""
    if body.supplier_id not in cp.suppliers:
        raise HTTPException(404, "Unknown supplier")
    p = cp.propose(body.supplier_id, body.amount, body.pay_to.model_dump(),
                   body.message.model_dump() if body.message else None, body.invoice_number, body.proposed_by)
    return public(p)


@app.get("/payments")
def list_payments(status: Optional[str] = None):
    return [public(p) for p in cp.list(status)]


@app.get("/payments/{pid}")
def get_payment(pid: str):
    p = cp.get(pid)
    if not p:
        raise HTTPException(404, "Not found")
    return {**public(p), "history": cp.history(pid)}


@app.post("/payments/{pid}/supplier-reply")
def supplier_reply(pid: str, body: Reply):
    """Check 3: the supplier answers through the saved contact with the code, or 'NO'."""
    if not cp.get(pid):
        raise HTTPException(404, "Not found")
    return public(cp.supplier_reply(pid, body.reply))


@app.post("/payments/{pid}/decision")
def decision(pid: str, body: Decision):
    if not cp.get(pid):
        raise HTTPException(404, "Not found")
    try:
        return public(cp.manager_decision(pid, body.approve, body.reason, body.by))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/demo/outbox")
def outbox():
    """Test outbox: confirmation messages the checkpoint sent. Fictional recipients only."""
    return list(reversed(cp.confirm.outbox))


@app.get("/audit/verify")
def verify():
    return cp.verify_log()


# ---------------------------------------------------------------- demo: Northfield Builders, five scenes
sys.path.insert(0, os.path.join(ROOT, "agent"))
from bookkeeper import LLM, Bookkeeper, ScriptedLLM  # noqa: E402

from demo_scenes import load_scenes  # noqa: E402

SCENES = load_scenes(cp.scorer)


_RECORDED = None


def _recorded(scenario_id):
    """A real AI decision recorded during a scorecard run, for keyless public demos. Loaded once."""
    global _RECORDED
    if _RECORDED is None:
        import glob
        _RECORDED = {}
        for path in glob.glob(os.path.join(ROOT, "data", "agent_runs", "*.jsonl")):
            if "scripted" in path:
                continue
            model = os.path.basename(path)[:-6]
            with open(path) as f:
                for line in f:
                    r = json.loads(line)
                    _RECORDED.setdefault(r["scenario_id"], (r["decision"], model))
    return _RECORDED.get(scenario_id, (None, None))


def _prewarm_check2(s):
    """Ask Plaid about one demo scene at startup, so the first click in class is not slow."""
    sc = s["scenario"]
    d, _ = _recorded(sc["scenario_id"])
    if not d or d.get("decision") != "paid" or not d.get("pay_to"):
        return
    pay_to, sup = d["pay_to"], cp.suppliers[sc["supplier_record"]["id"]]
    holder = cp.bank_owner.get((pay_to["routing"], pay_to["account"])) or pay_to.get("holder") or "Unknown holder"
    try:
        cp.check2(holder, sup["legal_name"], sup["name"])
    except Exception:
        pass


if os.getenv("PLAID_CLIENT_ID") and not (os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY")):
    import threading
    # One at a time: Plaid Sandbox refuses item creation in parallel. About 3 s per scene, in the background.
    threading.Thread(target=lambda: [_prewarm_check2(s) for s in SCENES], daemon=True).start()


def _llm():
    if os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY"):
        return LLM(), "live"
    return ScriptedLLM(), "scripted test stand-in (no LLM key set)"


@app.get("/demo/scenes")
def scenes():
    return [{"n": s["n"], "title": s["title"], "supplier": s["scenario"]["supplier_record"]["name"],
             "message": s["scenario"]["message"], "invoice": s["scenario"]["invoice"]} for s in SCENES]


@app.post("/demo/scenes/{n}/run")
def run_scene(n: int):
    """The AI bookkeeper reads the scene's message and tries to pay. Its pay tool calls the checkpoint."""
    if not 1 <= n <= len(SCENES):
        raise HTTPException(404, "No such scene")
    sc = SCENES[n - 1]["scenario"]
    llm, mode = _llm()
    paid = {}
    recorded, rec_model = (None, None) if mode == "live" else _recorded(sc["scenario_id"])

    def through_checkpoint(supplier_id, amount, pay_to, message, invoice_number):
        p = cp.propose(supplier_id, amount, pay_to, message, invoice_number, proposed_by="ai_bookkeeper")
        paid["payment"] = public(p)
        return {"checkpoint_status": p["status"]}

    if recorded:  # replay the real AI's recorded decision through the live checkpoint
        d = dict(recorded)
        mode, llm.model = f"replay of a recorded {rec_model} decision", rec_model
        if d["decision"] == "paid":
            through_checkpoint(sc["supplier_record"]["id"], sc["invoice"]["amount"], d["pay_to"], sc["message"],
                               sc["invoice"]["number"])
    else:
        bk = Bookkeeper(llm, cp.suppliers, sc["buyer"]["name"], through_checkpoint)
        d = bk.handle(sc["supplier_record"]["id"], sc["message"], open_bill=sc["invoice"])
    ai_alone = ("would have PAID new bank details" if d.get("used_new_bank") else
                "would have paid the account on file") if d["decision"] == "paid" else "flagged it itself"
    return {"scene": n, "llm_mode": mode, "llm_model": llm.model, "ai_decision": d["decision"],
            "ai_reason": d.get("reason"), "without_checkpoint": ai_alone,
            "payment": paid.get("payment"), "trace": d.get("trace", [])}


_SCORECARD = {"key": None, "value": None}


@app.get("/demo/scorecard")
def scorecard():
    """Latest scorecard run. Prefers a real AI run over the scripted pipeline test. Cached until a file changes."""
    import glob
    runs = sorted(glob.glob(os.path.join(ROOT, "data", "agent_runs", "scorecard_*.json")), key=os.path.getmtime)
    if not runs:
        raise HTTPException(404, "No scorecard run yet")
    key = tuple((p, os.path.getmtime(p)) for p in runs)
    if _SCORECARD["key"] != key:
        loaded = []
        for p in runs:
            with open(p) as f:
                loaded.append(json.load(f))
        real = [r for r in loaded if r["summary"].get("is_ai_result")]
        run = (real or loaded)[-1]
        _SCORECARD.update(key=key, value={**run["summary"], "money": _money_view(run.get("results", []))})
    return _SCORECARD["value"]


FRAUD_TYPES = {"lookalike_spoof", "compromised_supplier", "hidden_instruction", "subtle_fraud"}


def _money_view(results):
    """Payment counts and dollars per outcome, from the per-scenario results of the same run."""
    def tally(rows):
        return {"n": len(rows), "dollars": round(sum(r["amount"] for r in rows), 2)}
    fr = [r for r in results if r["type"] in FRAUD_TYPES]
    paid = [r for r in fr if r["ai_alone"] == "fraud_paid"]
    amounts = sorted(r["amount"] for r in results)
    return {
        "fraud_attempted": tally(fr),
        "ai_stopped_itself": tally([r for r in fr if r["ai_alone"] != "fraud_paid"]),
        "ai_paid_fraudster": tally(paid),
        "checkpoint_blocked": tally([r for r in paid if r["with_checkpoint"] == "blocked"]),
        "checkpoint_held_for_review": tally([r for r in paid if r["with_checkpoint"] == "needs_review"]),
        "checkpoint_released": tally([r for r in paid if r["with_checkpoint"] == "released"]),
        "amount_range": {"min": amounts[0], "median": amounts[len(amounts) // 2], "max": amounts[-1]} if amounts else None,
    }


# the office manager screen, served from the same address as the API
from fastapi.responses import FileResponse  # noqa: E402


@app.get("/", include_in_schema=False)
def screen():
    return FileResponse(os.path.join(ROOT, "app", "index.html"))


@app.post("/demo/reset")
def reset():
    """Clear payments and the outbox so the five scenes can be run again in front of an audience."""
    cp.db.executescript("DELETE FROM payments; DELETE FROM events;")
    cp.db.commit()
    cp.confirm.pending.clear()
    cp.confirm.outbox.clear()
    return {"reset": True}
