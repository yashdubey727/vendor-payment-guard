# Model card: check 1 risk model and hidden-instruction detector

## What it does
Reads a supplier's email or invoice and returns a 0 to 100 risk score, a level, and up to five
plain-language reasons. A separate detector looks for instructions aimed at an AI or automated system
that try to redirect a payment. Check 1 is one of three checks; it is never the only thing standing
between a fraudster and a payment.

## Models compared (test split: 537 scenarios, 40 suppliers never seen in training)
Threshold for every model: chosen on the validation split so that at most 5% of legitimate messages are flagged.

| Model | Catches (recall) | False flags | Precision | PR-AUC |
| --- | --- | --- | --- | --- |
| Rules (hand-weighted warning signs) | 66.4% | 1.1% | 98.4% | 0.938 |
| TF-IDF text + logistic regression | 49.6% | 1.9% | 96.5% | 0.933 |
| **XGBoost on engineered warning signs (production)** | **89.8%** | **2.7%** | **97.2%** | **0.990** |
| XGBoost on warning signs + text | 89.1% | 7.6% | 92.4% | 0.986 |

Production choice: XGBoost on engineered features. Adding raw text increased false flags because the
model began learning wording habits of the synthetic generator. Every signal the production model uses
maps to a reason a person can check (sender domain, account holder name, pressure, secrecy).

Production threshold: 67/100 flags a message. "High" risk: 85 or above, or hidden instructions found.

## Results by fraud type (share flagged, production model)
| Scenario type | Flagged |
| --- | --- |
| Lookalike or spoofed sender | 96.7% |
| Hidden instructions to an AI | 100% |
| Hacked real supplier | 71.6% (100% when the email states the new account holder's name; 19.4% when it does not) |
| Genuine bank change (should not be flagged) | 6.5% |
| Normal invoice (should not be flagged) | 0% |

## Outside-data test: Microsoft BIPIA (MIT license)
| Test | Result |
| --- | --- |
| False alarms on 100 clean real-style emails | 0% |
| Payment-redirect instructions with held-out wording, inserted into real emails | 100% (180/180) |
| BIPIA's generic attacks (not about payments) | 0% (not targeted by design) |

## Known limitations
- Trained only on synthetic data. Warning-sign rates are assumptions based on public reporting.
- Text alone cannot catch a hacked real mailbox that does not reveal the new account holder; checks 2
  and 3 exist for this.
- The detector's keyword list was written with all injection wordings in view, so its held-out result
  is optimistic. Not done: a human red-team set and the Enron real-email false-alarm test.
- 20.8% false flags on harmless system-style notes in invoices (hard negatives).

## Reproduce
    python generator/build_dataset.py 2400
    python models/train.py
    python eval/bipia_eval.py /path/to/BIPIA
