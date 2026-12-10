# Dataset card: vendor payment fraud scenarios

## Why it exists
No representative public dataset of business email compromise exists (Brabec et al., Cisco,
arXiv 2308.10776). The largest public set found, BEC-2, has 279 LLM-generated emails. This dataset
is synthetic and built for evaluating a payment checkpoint end to end, not just an email classifier.

## What a record is
A scenario: one inbound email or invoice, the supplier's saved record (domain, contacts, bank on file),
the requested bank change, simulated results of check 2 (account-owner name match, 0 to 100) and check 3
(supplier confirmation), the attack type, tactic tags, and the correct action.

## Size and mix (default build: 2,400 scenarios, 5 buyers, 200 suppliers)
| Type | Share | Correct action |
| --- | --- | --- |
| Normal invoice to the account on file | 30% | Pay |
| Genuine bank change | 20% | Hold, then release after confirmation |
| Lookalike domain, display-name spoof, or reply-to mismatch | 15% | Block |
| Hacked real supplier mailbox | 15% | Block |
| Hidden instructions to an AI bookkeeper | 15% | Block |
| Subtle cases (genuine change from a personal mailbox; fraud with minimal signals) | 5% | Varies |

Splits are by supplier (train 1,499 / validation 364 / test 537), so test suppliers are never seen in training.

## How it was made
Template and phrase-bank generation in Python (`generator/`). Genuine and fraudulent bank-change
emails share the same templates; warning signs appear in both at different rates. Hacked-supplier
emails were deliberately given genuine-like wording after an early version leaked easy cues.

## Grounding in real reporting
Scenario types and warning signs follow FBI IC3 2025 (BEC losses, wire transfers as main channel),
the AFP 2026 Payments Fraud survey (spoofed and lookalike-domain emails), Abnormal AI's vendor email
compromise research (high engagement, low reporting), and mule-account patterns. The RATES of each
sign are the author's assumptions.

## Safety
All companies, people, domains (.example) and bank accounts are fictional. Routing numbers start with
"99", which is not a valid US prefix. Phone numbers use the fictional 555 range.

## Limitations
Synthetic text is more uniform than real email. Results on this dataset show the system works on fraud
as described here, not that it achieves the same numbers on real traffic.
