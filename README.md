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
- [ ] Real AI scorecard run with a Groq key
- [ ] Plaid Sandbox run with real keys (`scripts/check_plaid.py`)
- [ ] Hosted demo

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

## Run it locally
Needs Python 3.11 or newer. On a Mac, XGBoost also needs OpenMP: `brew install libomp`.

    pip install -r requirements.txt
    uvicorn api:app --reload --app-dir checkpoint
    # screen: http://127.0.0.1:8000/   API docs: http://127.0.0.1:8000/docs

Optional keys go in a git-ignored `.env` file in the repo root:

    GROQ_API_KEY=...            # AI bookkeeper (free at console.groq.com)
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
