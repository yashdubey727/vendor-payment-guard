"""Checkpoint API. The office manager screen and the AI bookkeeper both talk to this.

Run: uvicorn api:app --reload --app-dir checkpoint
Docs: http://127.0.0.1:8000/docs
"""
import os
from typing import Optional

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
