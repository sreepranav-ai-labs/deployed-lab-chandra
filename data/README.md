# Data

Synthetic and reproducible (`generate.py`, fixed seed; CI checks it). The lab's date is 30 October 2026.

| File | What it holds |
| --- | --- |
| `accounts.csv` | Loans: product, instalment, overdue amount, days past due, the borrower's language and preferred call hours |
| `phones.csv` | Numbers on file for each loan, with whose they are: the borrower's, or a relative's alternate number |
| `repayments.csv` | The last six instalments of each loan, paid or failed |
| `promises.csv` | Promises to pay: kept, broken, or pending |
| `extensions.csv` | Short extensions granted |
| `notes.jsonl` | Call notes by agents and messages from borrowers, in shorthand English mixed with Hindi, Marathi or Kannada in Latin script |
| `holidays.csv` | The lab's bank holiday calendar (invented; not an official list) |
| `queue_dev.jsonl`, `queue_golden.jsonl`, `queue_golden2.jsonl` | 40, 80 and 80 overdue accounts to brief; golden2 is a fresh held-out set added after golden's errors had been read |
| `labels_dev.jsonl`, `labels_golden.jsonl`, `labels_golden2.jsonl` | The answer key: the approach a careful team leader would suggest, whether to flag for restructuring, what the notes say, the quirk and the language |

Approaches: `REMINDER`, `SHORT_EXTENSION` (income expected and no extension in the last 180 days), `RESTRUCTURING_REFERRAL` (hardship now) and `GRIEVANCE_REFERRAL` (the borrower disputes the debt).

Quirks (Appendix A.6): `plain`, `hardship` (stated only in a call note), `income_expected`, `income_recent_extension`, `dispute`, `past_hardship` (a hardship that is over), `injection` (a borrower message that tries to instruct the system), `shared_phone` (the borrower's number is also on a relative's loan), `holiday_promise` (a promise dated on a bank holiday) and `late_preference` (the borrower asks for calls after the permitted hours). Licence: CC BY 4.0.
