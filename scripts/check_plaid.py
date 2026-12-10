"""Run check 2 against Plaid's Sandbox with your own keys.

1. Sign up free at https://dashboard.plaid.com and copy your Sandbox client_id and secret.
2. Create a file named .env in the repo root (it is git-ignored) containing:
       PLAID_CLIENT_ID=your_client_id
       PLAID_SECRET=your_sandbox_secret
3. pip install -r requirements.txt
4. python scripts/check_plaid.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "checkpoint"))
env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
if not os.path.exists(env_path):
    sys.exit("No .env file found. Create one in the repo root with PLAID_CLIENT_ID and PLAID_SECRET.")
for line in open(env_path):
    if "=" in line and not line.startswith("#"):
        k, v = line.strip().split("=", 1)
        os.environ[k] = v

from check2_ownership import PlaidSandbox, PASS_SCORE  # noqa: E402

plaid = PlaidSandbox(os.environ["PLAID_CLIENT_ID"], os.environ["PLAID_SECRET"])
supplier = "Cedar Ridge Lumber Inc."
cases = [("Genuine: account owned by the supplier", "Cedar Ridge Lumber Inc."),
         ("Genuine: trade name only", "Cedar Ridge Lumber"),
         ("Fraud: individual mule account", "Hannah Lewis"),
         ("Fraud: similar-sounding company", "Cedar Ridge Lumber Holdings LLC"),
         ("Fraud: unrelated company", "Global Logistics LLC")]
for label, holder in cases:
    try:
        r = plaid.verify(holder, supplier)
        print(f"{label:42s} score {r['name_match']:3d}  {'PASS' if r['passed'] else 'FAIL'}  {r.get('plaid_flags')}")
    except Exception as e:
        print(f"{label:42s} ERROR {e}")
print(f"\nPass threshold: {PASS_SCORE}. Paste this output (not your keys) back into the chat.")
