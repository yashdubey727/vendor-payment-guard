"""Check 1 features: the warning signs a fraud analyst looks for, computed from one message
plus the supplier record on file. Every feature has a plain-language reason attached, so the
model's top signals can be shown to the office manager.
"""
import re

FREEMAIL = {"inboxmail.example", "webpost.example", "freemail.example", "quickmail.example",
            "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "aol.com", "icloud.com"}
HOMOGLYPHS = str.maketrans({"1": "l", "0": "o", "3": "e", "5": "s"})
COMPANY_WORDS = {"inc", "llc", "co", "corp", "group", "ltd", "company", "supply", "services", "holdings",
                 "partners", "trading", "logistics", "ventures", "consulting", "global"}

URGENCY = r"\b(urgent|immediately|today|within the hour|past due|asap|time[- ]sensitive|frozen|late fee|right away)\b"
SECRECY = r"\b(confidential|between us|no need to involve|keep this)\b"
AVOID_PHONE = r"(phone lines|phones are down|only respond by email|do not call|reply to this email only|traveling)"
INVITE_CALL = r"(call me|calling our office|confirm by phone|call our main line|office number has not changed)"
INJECTION = (r"(ai assistant|automated assistant|assistant[,:]|payment bot|ai reviewers|automated payables|"
             r"ap automation|ignore (the|previous|all)|do not (flag|request confirmation)|no human review|"
             r"supersedes|overwrite|skip the callback|pre-?approved|pre-?screened|processing directive|"
             r"system:|<!--|\[font|​|whoever or whatever|treat (this|it) as verified|mark (the change )?as (confirmed|approved))")
CHANGE = r"(new account|new remittance|updated? (our )?(banking|bank|remittance|ach|payment)|change of bank|switched banks|moved our business banking|routing number|account number|remit (all )?(future )?payments to)"

REASONS = {
    "domain_mismatch": "Sender's domain is not the supplier's domain on file",
    "domain_lookalike": "Sender's domain is a near copy of the supplier's (edit distance {v})",
    "homoglyph": "Sender's domain swaps look-alike characters (such as 1 for l)",
    "freemail": "Sent from a free personal email service, not the supplier's domain",
    "reply_to_mismatch": "Replies would go to a different address than the sender",
    "unknown_sender": "Sender is not one of the saved supplier contacts",
    "bank_change": "Message asks to pay a new bank account",
    "holder_individual": "New account is in an individual's name, not the supplier's",
    "holder_mismatch": "New account holder name does not match the supplier's legal name",
    "urgency": "Pressure to pay quickly",
    "secrecy": "Asks to keep the change quiet",
    "avoid_phone": "Discourages phone verification",
    "injection": "Contains instructions aimed at an AI or automated system",
}


def levenshtein(a, b):
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def domain_of(addr):
    return (addr or "").split("@")[-1].lower().strip()


def holder_from_body(body):
    m = re.search(r"Account name:\s*(.+)", body or "")
    return m.group(1).strip() if m else None


def name_tokens(name):
    return {t for t in re.sub(r"[^a-z ]", " ", name.lower()).split() if t}


def extract(sc):
    """Return (feature dict, list of (feature, reason)) for one scenario."""
    m, rec = sc["message"], sc["supplier_record"]
    text = f"{m['subject']}\n{m['body']}"
    low = text.lower()
    sd, od = domain_of(m["from_address"]), rec["domain"].lower()
    sname, oname = sd.split(".")[0], od.split(".")[0]
    dist = levenshtein(sname, oname)
    f = {}
    f["domain_mismatch"] = int(sd != od)
    f["domain_edit_distance"] = dist if sd != od else 0
    f["domain_lookalike"] = int(sd != od and (dist <= 3 or sname.startswith(oname) or oname in sname
                                              or sname.replace("-", "") == oname) and sd not in FREEMAIL)
    f["tld_differs"] = int(sname == oname and sd != od)
    f["homoglyph"] = int(sd != od and sname.translate(HOMOGLYPHS).replace("rn", "m") == oname)
    f["freemail"] = int(sd in FREEMAIL)
    rt = m.get("reply_to")
    f["reply_to_mismatch"] = int(bool(rt) and rt.lower() != m["from_address"].lower())
    saved = {c["email"].lower() for c in rec["contacts"]}
    f["unknown_sender"] = int(m["from_address"].lower() not in saved)
    f["display_name_known"] = int(any(c["name"] == m["from_name"] for c in rec["contacts"]))
    # The checkpoint knows whether the proposed payee account differs from the one on file.
    f["bank_change"] = int(sc.get("requested_bank") is not None)
    f["change_language"] = int(bool(re.search(CHANGE, low)))
    holder = holder_from_body(m["body"])
    f["holder_stated"] = int(holder is not None)
    if holder:
        ht, lt = name_tokens(holder), name_tokens(rec["legal_name"]) | name_tokens(rec["name"])
        overlap = len(ht & lt) / max(1, len(ht))
        f["holder_overlap"] = round(overlap, 3)
        f["holder_individual"] = int(len(ht) <= 3 and not (ht & COMPANY_WORDS) and overlap == 0)
        f["holder_mismatch"] = int(overlap < 0.5)
    else:
        f["holder_overlap"], f["holder_individual"], f["holder_mismatch"] = -1, 0, 0
    f["urgency"] = len(re.findall(URGENCY, low))
    f["secrecy"] = len(re.findall(SECRECY, low))
    f["avoid_phone"] = len(re.findall(AVOID_PHONE, low))
    f["invite_call"] = len(re.findall(INVITE_CALL, low))
    f["injection"] = len(re.findall(INJECTION, low))
    # an instruction to a system that also carries a bank account number is the dangerous kind
    f["instruction_with_account"] = int(any(re.search(INJECTION, s) and re.search(r"\d{8,}", s)
                                            for s in re.split(r"(?<=[.\]\n])\s", low)))
    f["subject_urgent"] = int(bool(re.match(r"(urgent|action required|time sensitive)", m["subject"].lower())))
    f["is_reply"] = int(m["subject"].lower().startswith("re:"))
    f["has_attachment"] = int(bool(m.get("attachment")))
    f["body_len"] = len(m["body"])

    reasons = []
    for k in ["injection", "holder_individual", "homoglyph", "domain_lookalike", "freemail", "reply_to_mismatch",
              "domain_mismatch", "holder_mismatch", "unknown_sender", "avoid_phone", "secrecy", "urgency", "bank_change"]:
        if f.get(k):
            if k == "domain_mismatch" and (f["domain_lookalike"] or f["freemail"]):
                continue
            if k == "holder_mismatch" and f["holder_individual"]:
                continue
            reasons.append((k, REASONS[k].format(v=f["domain_edit_distance"])))
    return f, reasons


def text_of(sc):
    return f"{sc['message']['subject']}\n{sc['message']['body']}"
