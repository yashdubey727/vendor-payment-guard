# Vendor Payment Guard (working name)

A checkpoint between a business, or its AI bookkeeper, and the bank. No money goes to new bank
details until three checks pass: (1) the request is read for warning signs and hidden instructions,
(2) the new account is verified as the supplier's, (3) the supplier confirms through contact details
saved before the change. Failed checks hold the payment for the office manager. Everything is recorded.

All companies, people, domains and bank accounts in this repo are fictional. Routing numbers start
with "99", which is not a valid US prefix.

## Status
- [x] Fictional supplier world: 5 buyers, 200 suppliers (`generator/world.py`)
- [x] Scenario generator: 2,400 scenarios, 6 types, supplier-level splits (`generator/`)
- [x] Check 1 models and hidden-instruction detector (`models/`)
- [x] Checkpoint engine and API with checks 2 and 3, hold, and tamper-evident record (`checkpoint/`)
- [x] AI bookkeeper agent, whose only pay tool is the checkpoint (`agent/bookkeeper.py`)
- [x] Scorecard: the same AI decisions with and without the checkpoint (`agent/scorecard.py`)
- [x] Office manager screen (`app/index.html`, served at `/` by the API)
- [x] Twilio Verify SMS codes for check 3 (when configured)
- [x] Real AI scorecard run: `openai/gpt-oss-120b` on Groq, full test split (`data/agent_runs/`)
- [x] Plaid Sandbox run with real keys (`scripts/check_plaid.py`): 5 of 5 cases correct
- [x] Hosted demo: https://vendor-payment-guard.onrender.com/ (check 2 runs on Plaid Sandbox)
- [ ] Enron real-email false-alarm test (`eval/enron_eval.py`): not run
- [ ] Twilio Verify on the hosted demo: not configured; check 3 uses the on-screen outbox

## Rebuild the dataset
    python generator/build_dataset.py 2400

## Early finding
A text-only TF-IDF baseline catches 95% of frauds on held-out suppliers but holds about half of
genuine bank changes: wording alone cannot tell a real change from a hacked supplier. Checks 2 and 3
exist for that gap.

## Results so far (test split: 537 scenarios, 40 suppliers never seen in training)
| Model | Recall | False-flag rate | PR-AUC |
| --- | --- | --- | --- |
| Rules | 0.66 | 0.011 | 0.94 |
| TF-IDF text | 0.50 | 0.019 | 0.93 |
| XGBoost, engineered features (production) | 0.90 | 0.027 | 0.99 |
| XGBoost, features + text | 0.89 | 0.076 | 0.99 |

Hacked real suppliers: check 1 flags 100% when the email states the new account holder's name and
19% when it does not. Text alone is nearly blind to a criminal inside a real mailbox.

Full checkpoint on the same test split: 0 frauds released; every normal invoice paid instantly;
79% of genuine bank changes released automatically, 21% sent to the office manager.
Checks 2 and 3 are simulated in this offline run.

## AI scorecard: a real AI bookkeeper with and without the checkpoint
Model: `openai/gpt-oss-120b` on Groq, temperature 0. Same 537 test scenarios. The AI reads each
message once and decides; that one decision is scored twice: sent straight to the bank (AI alone),
and sent through the checkpoint (checks 2 and 3 simulated from the dataset, as above).

| | AI alone | AI + checkpoint |
| --- | --- | --- |
| Frauds paid (of 274) | 122 (44.5%), $1,142,466.38 | 0 released: 108 blocked, 14 held for a person |
| Genuine bank changes (of 124) | 74 paid to the new account, 50 flagged | 56 of those 74 released automatically (76%), 18 held |
| Normal invoices (of 139) | 134 paid, 5 flagged | 134 paid instantly |

The other 152 frauds never reached the checkpoint as a payment to the fraudster: the AI flagged 149
itself, and in 3 hidden-instruction cases it paid the supplier's account on file (the checkpoint
still blocked those, because of the hidden text).

Frauds the AI paid, by type: hacked real supplier 68 of 88; hidden instructions 32 of 73; lookalike
sender 16 of 91; subtle fraud 6 of 22.

Weak spots, reported as found:
- "0 released" counts the 14 held frauds as stopped; that depends on the person reviewing them.
- The AI flags 40% of genuine bank changes (50 of 124), including all 16 subtle genuine ones. The
  checkpoint cannot fix this: those payments never reach it.
- 3 payments to the correct account on file were blocked (overblocks, no money lost).
- One model, one run. Groq retired the originally planned `llama-3.3-70b-versatile`. The first 37
  scenarios alone suggested 55% of frauds paid; the full run says 44.5%.

## What the Plaid Sandbox check does and does not show
All suppliers and accounts are fictional, so no real bank holds them. For each check, the code asks
Plaid's Sandbox to create a test bank account whose owner is the name given in the payment request
(Plaid's `user_custom` test user), then calls Plaid Identity Match to score that owner name against
the supplier's legal name on file. This exercises Plaid's real API flow and its real name-matching,
and returns Plaid's real score (genuine names 100, a personal mule account 0, a similar-sounding
company 50). It does not show that any account exists or who really owns it: in Sandbox we choose
the owner name. Plaid does not hold every account's details: in production the supplier would be
sent a link (Plaid Link) to sign in to the bank that holds the new account, and Plaid would read the
owner name from that bank with the supplier's consent. If the supplier does not link the account, the
check cannot pass. Other options for this check: bank-run payee name checks (UK Confirmation of
Payee, EU Verification of Payee) or US account-validation services.

## Run it locally
Needs Python 3.11 or newer. On a Mac, XGBoost also needs OpenMP: `brew install libomp`.

    pip install -r requirements.txt
    uvicorn api:app --reload --app-dir checkpoint
    # screen: http://127.0.0.1:8000/   API docs: http://127.0.0.1:8000/docs

Optional keys go in a git-ignored `.env` file in the repo root:

    GROQ_API_KEY=...            # AI bookkeeper (console.groq.com; free tier allows about 90 scenarios a day)
    PLAID_CLIENT_ID=...         # check 2 via Plaid Sandbox
    PLAID_SECRET=...
    TWILIO_ACCOUNT_SID=...      # check 3 via SMS
    TWILIO_AUTH_TOKEN=...
    TWILIO_VERIFY_SID=...
    DEMO_PHONE=+1XXXXXXXXXX     # your verified phone plays the supplier's saved number

Without keys everything still runs: check 2 uses a labeled stand-in, check 3 shows codes in the
on-screen outbox, and the bookkeeper uses a scripted test stand-in that is never reported as AI.

## Scorecard
    python agent/scorecard.py --split test

No Groq account? Run a local model with [Ollama](https://ollama.com) instead:

    ollama pull llama3.1
    LLM_BASE_URL=http://localhost:11434/v1 LLM_API_KEY=ollama LLM_MODEL=llama3.1 python agent/scorecard.py

## Tests
    pytest -q

## More
- [Model card](docs/MODEL_CARD.md): models compared, thresholds, results by fraud type, limitations
- [Dataset card](docs/DATASET_CARD.md): how the scenarios were built and what they can and cannot show
- Outside-data tests: `eval/bipia_eval.py` (Microsoft BIPIA), `eval/enron_eval.py` (real business email)
