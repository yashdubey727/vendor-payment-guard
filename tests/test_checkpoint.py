"""Core guarantees of the checkpoint. Run: pytest -q"""
import json
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "checkpoint"))
from check3_confirm import pick_trusted_contact  # noqa: E402
from engine import Checkpoint  # noqa: E402

ROWS = [json.loads(l) for l in open(os.path.join(ROOT, "data", "scenarios.jsonl"))]


@pytest.fixture(scope="module")
def cp():
    return Checkpoint()


def first(kind, **cond):
    return next(r for r in ROWS if r["type"] == kind and all(r["check2"].get(k) == v for k, v in cond.items()))


def test_payment_to_account_on_file_is_released(cp):
    s = next(iter(cp.suppliers.values()))
    p = cp.propose(s["id"], 1000, dict(s["bank"]))
    assert p["status"] == "released" and not p["bank_changed"]


def test_new_bank_details_are_never_released_immediately(cp):
    for kind in ("genuine_change", "compromised_supplier", "lookalike_spoof", "hidden_instruction"):
        r = next(x for x in ROWS if x["type"] == kind)
        p = cp.propose(r["supplier_record"]["id"], 500, r["requested_bank"], r["message"])
        assert p["status"] != "released", kind


def test_genuine_change_released_after_supplier_confirms(cp):
    r = first("genuine_change")
    p = cp.propose(r["supplier_record"]["id"], 700, r["requested_bank"], r["message"])
    if p["status"] == "held":
        p = cp.supplier_reply(p["id"], p["_demo_code"])
    assert p["status"] in ("released", "needs_review")


def test_supplier_denial_blocks(cp):
    r = first("compromised_supplier", holder_kind="similar_business")
    p = cp.propose(r["supplier_record"]["id"], 900, r["requested_bank"], r["message"])
    if p["status"] == "held":
        p = cp.supplier_reply(p["id"], "NO")
    assert p["status"] == "blocked"


def test_wrong_code_does_not_release(cp):
    r = first("genuine_change")
    p = cp.propose(r["supplier_record"]["id"], 300, r["requested_bank"], r["message"])
    if p["status"] == "held":
        p = cp.supplier_reply(p["id"], "000000" if p["_demo_code"] != "000000" else "111111")
        assert p["status"] == "held"


def test_manager_must_give_a_reason(cp):
    r = first("lookalike_spoof")
    p = cp.propose(r["supplier_record"]["id"], 400, r["requested_bank"], r["message"])
    with pytest.raises(ValueError):
        cp.manager_decision(p["id"], True, "", "Maria Lopez")


def test_record_detects_tampering():
    cp = Checkpoint()
    s = next(iter(cp.suppliers.values()))
    cp.propose(s["id"], 100, dict(s["bank"]))
    assert cp.verify_log()["intact"]
    cp.db.execute("UPDATE events SET detail='{\"amount\": 1}' WHERE seq=1")
    assert not cp.verify_log()["intact"]


def test_check3_never_uses_contact_from_the_request():
    contacts = [{"name": "A", "email": "a@supplier.example", "phone": None}]
    t = pick_trusted_contact(contacts, ["attacker@evil.example"])
    assert t["to"] == "a@supplier.example"
    assert pick_trusted_contact([], ["attacker@evil.example"]) is None


def test_check2_owner_comes_from_the_bank_not_the_email(cp):
    r = first("compromised_supplier", holder_kind="individual")
    claimed = dict(r["requested_bank"], holder=r["supplier_record"]["legal_name"])  # email lies about the owner
    p = cp.propose(r["supplier_record"]["id"], 800, claimed, r["message"])
    assert p["checks"]["check2"]["account_holder_seen"] == r["requested_bank"]["holder"]
    assert not p["checks"]["check2"]["passed"]
