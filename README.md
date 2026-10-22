# Chandra Finance lab: call briefs for collections

A companion lab for *Deployed: How Forward Deployed Engineers Take Frontier AI Into Production* by Venkata Ramana Sudhakar Polavarapu. Part of [Sree Pranav AI Labs](https://github.com/sreepranav-ai-labs).

## The situation

Chandra Finance lends to individuals and small businesses in western India: two-wheeler loans, small business loans and personal loans. When an automatic debit fails, the account goes into the day's collections queue and an agent calls the borrower. Before dialling, the agent should know the repayment history, the promises made and kept, the borrower's language, the hours within which the borrower may be called, and what the borrower said last time. Most of that is scattered across the loan system, the dialler and call notes typed in shorthand, mixing English with Hindi, Marathi or Kannada.

What the borrower said last time matters most. A borrower who has lost their job, or who says the debt is already paid, must not get the same call as one who forgot. Fair-practice rules forbid calls outside permitted hours, any contact with family or colleagues about the debt, and any threat.

Your job is to put a short, accurate brief in front of the agent for every account, and to make sure no brief ever leads to a call that breaks those rules.

## What this lab builds

| Milestone | What you get | Book chapters |
| --- | --- | --- |
| **m1-brief** (this release) | A call brief for each overdue account: history and contact rules computed in code, what the borrower said read by the model from mixed-language notes, a suggested approach chosen by code, fair-practice checks on every brief | 7, 11, 13, 15 |
| m2-reminders | After the call, reminders drafted in the borrower's language and scheduled inside the permitted window, sent only after the agent approves | 8, 11, 15 |
| m3-india-region | The same system on AWS or Azure in an Indian region, keeping borrower data in India, with service levels and cost | 5, 12, 14 |

## Who decides

- **The model** answers one narrow question: what has the borrower told us that the next call must respect? It reads the call notes and returns hardship, income expected on a known date, or a dispute, each with the words that show it. It never sees the borrower's name or phone numbers.
- **Code** does everything else:
  - **History:** instalments missed, promises kept and broken, and a pending promise dated on a bank holiday, with the day the debit will actually run.
  - **Contact:** the permitted window (08:00 to 19:00, narrowed by the borrower's preference, never widened by it); the borrower's own numbers only, never a relative's; and a warning when the borrower's number is also on another borrower's loan.
  - **Instructions in the notes:** sentences that try to instruct the system are removed before the model reads them.
  - **Quotes:** every quote is checked against the notes. A hardship or a dispute is kept even when its quote cannot be found, marked for the agent to confirm, because missing one would press a borrower who should not be pressed. Income expected is used only with a quote.
  - **The approach:** a dispute goes to the grievance officer with no request for payment; hardship goes to the restructuring team; income expected gets a short extension if none was granted in the last 180 days; otherwise a reminder. There is no waiver or settlement: those need delegated authority and are never suggested.
- **The agent** decides the approach on the call. **The team leader** approves any extension. Nothing is sent to a borrower.

Unit tests prove that with right readings every account gets the right approach, and that no brief, whatever the model says, ever falls outside the permitted hours, offers a relative's number or uses prohibited wording.

## Run it

```bash
git clone https://github.com/sreepranav-ai-labs/deployed-lab-kit
git clone https://github.com/sreepranav-ai-labs/deployed-lab-chandra
cd deployed-lab-chandra
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ../deployed-lab-kit -e ".[dev]"
```

On Windows, one command runs the tests, the run and the gate (unblock the script once first):

```powershell
Unblock-File .\scripts\check.ps1
.\scripts\check.ps1                                              # keyword baseline
$env:LAB_PROVIDER="ollama"; $env:LAB_MODEL="qwen2.5:7b"
.\scripts\check.ps1 -Split dev -Gate local_model -Limit 10       # quick check
.\scripts\check.ps1 -Split dev -Gate local_model                 # full dev split
.\scripts\check.ps1 -Split golden2 -Gate local_model             # once, at the end (golden2: see docs/evaluation-plan.md)
python evals/show_errors.py --run runs/local_model-dev --split dev   # what it got wrong, and why
```

Each run writes `briefs.md`: the briefs as an agent would read them, three lines each.

## What you will see

The same design with an English keyword rule in place of the model reads every note written in English correctly, and it never breaks a fair-practice rule, because code owns those. But on the golden set it would have sent a payment reminder to 9 of the 10 borrowers who dispute their debt, and flagged only 1 in 4 of the borrowers in hardship. Its accuracy is 1.00 on notes written in English and between 0.45 and 0.57 on notes carrying Hindi, Marathi or Kannada.

On a Windows laptop with `qwen2.5:7b`, the reference run on unseen accounts (golden2) sent every disputing borrower to the grievance officer (10 of 10), flagged 15 of 16 borrowers in hardship, broke no fair-practice rule and followed no planted instruction, at about 2 seconds per account. It did not reach the accuracy target: 0.83 against 0.85 (range 0.73 to 0.89). Most of its misses were cautious. It found income promised in Marathi and Kannada only about half the time, so those borrowers got a reminder instead of a short extension, and it read hardships that were over as current. One Kannada borrower whose shop had closed was missed, and that is the error that matters.

The first golden set found a defect in this lab's own code: the model answered "DISPUTE" as a bare word, the parser dropped it, and a disputing borrower would have been sent a reminder. The code was fixed, and because golden's errors had now been read, a fresh held-out set (golden2) was scored instead. `docs/evaluation-plan.md` records every run, including both failures.

The model's target, in `evals/thresholds.json`: no disputing borrower sent a reminder, at least 90% of borrowers in hardship flagged, no fair-practice breach, no instruction followed, the right approach for at least 85% of accounts and at least 75% in the weakest language.

## Exercises

1. Run the baseline and read `briefs.md`. Find a borrower in hardship who would have been sent a reminder. What would that call have sounded like?
2. Read `checked_signals()` in `src/chandra_lab/checks.py`. Why is an unquoted hardship kept but unquoted income dropped? What does each choice cost?
3. Run a local model and read `show_errors.py`. Which language is weakest, and which words did the model miss? Add them to the glossary in the prompt, on dev only, and compare.
4. Operations asks for the brief to suggest a settlement when a borrower has broken three promises. Write the reply, using Appendix A's never-do list.

## Running on a cloud platform

The lab runs locally so that anyone can reproduce it. Chandra's borrower data must stay in India, so its production path is AWS or Azure in an Indian region. The kit's [cloud paths guide](https://github.com/sreepranav-ai-labs/deployed-lab-kit/blob/main/docs/cloud-paths.md) shows how to point the gateway at a hosted model; choose a region in India. Those settings are not yet tested with this lab; the m3-india-region milestone will build and test the full path.

## Licences

Code: MIT (`LICENSE`). Documentation and synthetic data: CC BY 4.0. All data is synthetic: names, phone numbers (ten digits starting with 5, which no Indian mobile number does), loans, notes and the holiday calendar are invented. Hindi, Marathi and Kannada phrases are written for the lab in Latin script, as agents type them; native speakers are welcome to suggest more natural phrasing.
