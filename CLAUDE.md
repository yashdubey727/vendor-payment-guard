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
- `.claude/skills/ui-ux-pro-max/`: third-party UI/UX design skill (MIT, nextlevelbuilder/ui-ux-pro-max-skill v2.15.0). Use it for screen design work: `python3 .claude/skills/ui-ux-pro-max/scripts/search.py "<query>" --design-system`

## Setup on Yash's Mac
Python 3.15 in `.venv` (`source .venv/bin/activate`). Homebrew installed; `libomp` installed for XGBoost.

## Key results so far (test split: 537 scenarios, 40 unseen suppliers)
- Production check 1 model, XGBoost on engineered features: 89.8% recall at 2.7% false flags; threshold 67/100; high risk is 85 or above, or hidden instructions
- Hacked suppliers: 100% flagged when the email states the new holder name, 19.4% when it does not
- Full checkpoint, offline with simulated checks 2 and 3: 0 frauds released; 79% of genuine changes released automatically
- BIPIA: 0% false alarms on clean emails; 100% of held-out payment injections caught; 0% of generic attacks (not targeted)
- Real AI scorecard (`openai/gpt-oss-120b` on Groq, all 537): AI alone paid 122 of 274 frauds ($1,142,466.38); with the checkpoint 0 released (108 blocked, 14 held); 56 of 74 AI-approved genuine changes auto-released; AI flags 40% of genuine changes
- Plaid Sandbox: 5 of 5 cases correct locally; hosted demo uses Plaid for check 2

## Next steps, in order
Done: real AI scorecard, Render deploy (https://vendor-payment-guard.onrender.com/), Plaid Sandbox.
1. Record a 2-minute backup video; put final numbers in the PRD
2. Optional: rotate the Plaid Sandbox secret (it appeared in a chat); update `.env` and Render
3. Not done, for later: Enron false-alarm test, Twilio Verify on the hosted demo

## Commit attribution
End commit messages with:
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
