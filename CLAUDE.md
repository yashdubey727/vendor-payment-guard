# Vendor Payment Guard: project briefing for Claude

Yash's solo project: FinTech class final (NYU Tandon) and portfolio piece. A checkpoint between a
business, or its AI bookkeeper, and the bank: payments to new or changed bank details are held until
three checks pass. Working model due Thursday, December 10, 2026, 11:59 pm ET.

## House rules
- Never use em dashes in any text you write (code comments, docs, replies).
- Keys live only in the git-ignored `.env`. Never print, log, commit or ask the user to paste them.
- All companies, people, domains (.example) and bank accounts are fictional. Routing numbers start with "99".
- Report results honestly, including weak ones. Never present the scripted stand-in as an AI result.

## Layout
- `generator/`: fictional world (`world.py`) and scenario generator (`scenarios.py`, `build_dataset.py`)
- `data/`: `world.json`, `scenarios.jsonl` (2,400 scenarios, supplier-level splits), `agent_runs/` (AI decisions and scorecards)
- `models/`: `features.py` (warning signs plus reasons), `train.py` (model ladder), `artifacts/` (models, `metrics.json`, `bipia_eval.json`)
- `checkpoint/`: `check1_risk.py`, `check2_ownership.py` (Plaid Sandbox or labeled stand-in), `check3_confirm.py` (Twilio Verify or on-screen outbox), `engine.py` (hold, decide, hash-chained record), `api.py` (FastAPI, also serves `app/index.html` at `/`)
- `agent/`: `bookkeeper.py` (tool-using LLM, only pay tool is the checkpoint), `scorecard.py` (AI alone vs AI plus checkpoint), `demo_scenes.py`
- `eval/`: `bipia_eval.py` (Microsoft BIPIA), `enron_eval.py` (real business email false alarms)
- `scripts/check_plaid.py`: run check 2 against Plaid Sandbox
- `docs/`: model card, dataset card
- `tests/`: `pytest -q`, 9 tests on the checkpoint's guarantees

## Setup on Yash's Mac
Python 3.15 in `.venv` (`source .venv/bin/activate`). Homebrew installed; `libomp` installed for XGBoost.

## Key results so far (test split: 537 scenarios, 40 unseen suppliers)
- Production check 1 model, XGBoost on engineered features: 89.8% recall at 2.7% false flags; threshold 67/100; high risk is 85 or above, or hidden instructions
- Hacked suppliers: 100% flagged when the email states the new holder name, 19.4% when it does not
- Full checkpoint, offline with simulated checks 2 and 3: 0 frauds released; 79% of genuine changes released automatically
- BIPIA: 0% false alarms on clean emails; 100% of held-out payment injections caught; 0% of generic attacks (not targeted)

## Next steps, in order
1. Real AI scorecard: `GROQ_API_KEY` in `.env`, then `python agent/scorecard.py --split test --limit 10`, then the full run; commit `data/agent_runs/` (not the scripted files)
2. Deploy on Render: New, then Blueprint, pick this repo (`render.yaml`, `Dockerfile`)
3. Plaid: keys in `.env`, run `python scripts/check_plaid.py`
4. Enron: download the corpus, run `python eval/enron_eval.py /path/to/maildir`
5. Twilio Verify trial: keys plus `DEMO_PHONE` in `.env` and in Render
6. Put final numbers in README, `docs/MODEL_CARD.md` and the PRD; record a 2-minute backup video

## Commit attribution
End commit messages with:
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
