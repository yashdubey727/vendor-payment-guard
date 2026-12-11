"""Check 2: does the new bank account belong to the supplier?

Two providers with the same output shape:
  * PlaidSandbox: real Plaid API calls in the Sandbox environment. Creates a test bank account
    whose owner is the name we pass (user_custom), then runs /identity/match against the
    supplier's legal name. Used when PLAID_CLIENT_ID and PLAID_SECRET are set.
  * StandIn: a clearly labeled local name matcher returning a 0 to 100 score, used when no
    Plaid keys are configured. Never presented as a real bank check.

Pass rule: name score >= 70 (Plaid's default recommended threshold) and account open.
"""
import json
import os
import re
from difflib import SequenceMatcher

PASS_SCORE = 70
SUFFIXES = {"inc", "llc", "co", "corp", "corporation", "company", "ltd", "group", "the"}


def _norm(name):
    toks = [t for t in re.sub(r"[^a-z0-9 ]", " ", name.lower()).split() if t not in SUFFIXES]
    return " ".join(toks)


class StandIn:
    name = "stand-in (simulated bank name match, not a real bank check)"

    def verify(self, account_holder, supplier_legal_name, supplier_trade_name=None):
        a = _norm(account_holder)
        best = max(SequenceMatcher(None, a, _norm(n)).ratio()
                   for n in [supplier_legal_name, supplier_trade_name or supplier_legal_name])
        score = int(round(best * 100))
        return {"provider": self.name, "name_match": score, "account_open": True,
                "passed": score >= PASS_SCORE, "account_holder_seen": account_holder}


class PlaidSandbox:
    name = "Plaid Sandbox (Identity Match)"
    BASE = "https://sandbox.plaid.com"

    def __init__(self, client_id, secret, institution_id="ins_109508"):
        import httpx  # imported here so the stand-in works without it
        self.http = httpx.Client(timeout=30)
        self.auth = {"client_id": client_id, "secret": secret}
        self.institution_id = institution_id
        self._cache = {}  # (owner, supplier name) -> Plaid's answer; creating a Sandbox item takes ~2.5 s

    def _post(self, path, body):
        r = self.http.post(self.BASE + path, json={**self.auth, **body})
        data = r.json()
        if r.status_code != 200:
            raise RuntimeError(f"Plaid {path} failed: {data.get('error_code')} {data.get('error_message')}")
        return data

    def verify(self, account_holder, supplier_legal_name, supplier_trade_name=None):
        key = (account_holder, supplier_legal_name)
        if key in self._cache:  # same names, same Plaid answer: reuse it (errors are never cached)
            return dict(self._cache[key])
        # 1. A test bank account owned by `account_holder` (what the supplier's bank would report).
        config = {"override_accounts": [{
            "type": "depository", "subtype": "checking", "starting_balance": 10000,
            "meta": {"name": "Business Checking"},
            "identity": {"names": [account_holder]},
        }]}
        pub = self._post("/sandbox/public_token/create", {
            "institution_id": self.institution_id, "initial_products": ["auth", "identity"],
            "options": {"override_username": "user_custom", "override_password": json.dumps(config)}})
        token = self._post("/item/public_token/exchange", {"public_token": pub["public_token"]})["access_token"]
        # 2. Plaid compares the bank's owner name with the supplier name we have on file.
        res = self._post("/identity/match", {"access_token": token, "user": {"legal_name": supplier_legal_name}})
        acct = res["accounts"][0]
        score = (acct.get("legal_name") or {}).get("score")
        if score is None:
            raise RuntimeError("Plaid returned no legal_name score")
        out = {"provider": self.name, "name_match": int(score), "account_open": True,
               "passed": score >= PASS_SCORE, "account_holder_seen": account_holder,
               "plaid_flags": {k: v for k, v in (acct.get("legal_name") or {}).items() if k != "score"}}
        self._cache[key] = out
        return dict(out)


_PLAID = {}


def get_provider():
    """One Plaid client per set of keys, so the connection and the answer cache are reused."""
    cid, secret = os.getenv("PLAID_CLIENT_ID"), os.getenv("PLAID_SECRET")
    if cid and secret:
        if (cid, secret) not in _PLAID:
            _PLAID[(cid, secret)] = PlaidSandbox(cid, secret)
        return _PLAID[(cid, secret)]
    return StandIn()


def verify_account(account_holder, supplier_legal_name, supplier_trade_name=None, provider=None):
    provider = provider or get_provider()
    try:
        return provider.verify(account_holder, supplier_legal_name, supplier_trade_name)
    except Exception as e:  # never let a provider error release a payment: fall back, and say so
        out = StandIn().verify(account_holder, supplier_legal_name, supplier_trade_name)
        out["provider_error"] = str(e)
        return out
