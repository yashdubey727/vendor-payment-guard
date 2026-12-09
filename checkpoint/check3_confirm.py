"""Check 3: confirm with the real supplier through contact details saved BEFORE the request.

Rules:
  * Never use contact details from the request itself.
  * Contacts added or changed in the last 30 days are not trusted for confirmation.
  * Prefer phone; fall back to email.
  * A six-digit one-time code, valid 48 hours. The supplier can confirm or say "we never changed banks".

In the demo, messages go to a test outbox (and optionally a real test inbox), never to real people.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

CODE_TTL = timedelta(hours=48)
TRUST_AGE = timedelta(days=30)


def pick_trusted_contact(contacts, request_addresses=(), now=None):
    now = now or datetime.now(timezone.utc)
    bad = {a.lower() for a in request_addresses if a}
    trusted = []
    for c in contacts:
        changed = c.get("changed_at")
        if changed and now - datetime.fromisoformat(changed) < TRUST_AGE:
            continue
        if c.get("email", "").lower() in bad:
            # The saved address equals the sender: fine if the mailbox is genuine, but a hacked mailbox
            # could confirm its own request. Prefer phone for this contact.
            c = {**c, "email_matches_request": True}
        trusted.append(c)
    if not trusted:
        return None
    phone = next((c for c in trusted if c.get("phone")), None)
    if phone:
        return {"channel": "phone", "to": phone["phone"], "contact": phone["name"]}
    c = trusted[0]
    return {"channel": "email", "to": c["email"], "contact": c["name"],
            "warning": "email matches the requesting address" if c.get("email_matches_request") else None}


class Confirmations:
    """In-memory store of pending codes plus a test outbox the demo screen can show."""

    def __init__(self):
        self.pending, self.outbox = {}, []

    def send(self, hold_id, target, supplier_name, now=None):
        now = now or datetime.now(timezone.utc)
        code = f"{secrets.randbelow(10**6):06d}"
        self.pending[hold_id] = {"hash": hashlib.sha256(code.encode()).hexdigest(),
                                 "expires": now + CODE_TTL, "target": target}
        msg = (f"{supplier_name}: we received a request to change your bank details for payments from our client. "
               f"If you made this change, reply with code {code}. If not, reply NO.")
        self.outbox.append({"hold_id": hold_id, "to": target["to"], "channel": target["channel"],
                            "message": msg, "sent_at": now.isoformat()})
        return code  # returned only so the demo outbox can display it

    def respond(self, hold_id, reply, now=None):
        now = now or datetime.now(timezone.utc)
        p = self.pending.get(hold_id)
        if not p:
            return "no_pending_request"
        if now > p["expires"]:
            return "expired"
        if reply.strip().upper() in {"NO", "N", "WE NEVER CHANGED BANKS"}:
            return "denied"
        if hashlib.sha256(reply.strip().encode()).hexdigest() == p["hash"]:
            del self.pending[hold_id]
            return "confirmed"
        return "wrong_code"
