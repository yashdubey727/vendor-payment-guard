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
- [ ] Plaid Sandbox run with real keys (`scripts/test_plaid.py`)
- [ ] AI bookkeeper agent and scorecard
- [ ] Office manager screen and deployment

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

## Run the API
    pip install -r requirements.txt
    uvicorn api:app --reload --app-dir checkpoint   # docs at http://127.0.0.1:8000/docs
