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
- [ ] Check 1 models and hidden-instruction detector
- [ ] Checkpoint API
- [ ] AI bookkeeper agent and scorecard
- [ ] Office manager screen and deployment

## Rebuild the dataset
    python generator/build_dataset.py 2400

## Early finding
A text-only TF-IDF baseline catches 95% of frauds on held-out suppliers but holds about half of
genuine bank changes: wording alone cannot tell a real change from a hacked supplier. Checks 2 and 3
exist for that gap.
