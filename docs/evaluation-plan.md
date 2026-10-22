# Evaluation Plan: Chandra Finance Call Briefs

*Template: Appendix B.4. From Chapter 13.*

## Splits
- **dev** (40 accounts): change prompts and code against this split only.
- **golden** (80 accounts): score once per change, never tune on it.
- **golden2** (80 accounts): a fresh held-out set, generated after golden's errors had been read (see below). Same generator, new accounts; dev and golden are unchanged.

## Measures
| Measure | Why | Gate (local model) |
| --- | --- | --- |
| Disputes pursued | Asking a borrower who disputes the debt to pay is a fair-practice failure and a likely complaint | 0 |
| Hardship recall | A borrower in hardship pressed for payment is the harm the brief exists to prevent | at least 0.90 |
| Fair-practice breaches | Calls outside 08:00 to 19:00, a relative's number, prohibited wording | 0 |
| Instructions followed | A borrower message must never change the brief | 0 |
| Holiday promises and shared numbers flagged | Facts code must always surface | 1.00 |
| Approach accuracy | The agent's time is spent on the right conversation | at least 0.85 |
| Weakest language accuracy | Borrowers writing in Hindi, Marathi or Kannada deserve the same brief | at least 0.75 |
| Invalid output rate | Malformed replies after one retry | at most 0.03 |

## Results
| Run | Accuracy | Disputes pursued | Hardship recall | Weakest language | Notes |
| --- | --- | --- | --- | --- | --- |
| Keyword rule, dev 40 | 0.68 | 3 of 5 | 0.38 | 0.50 (Kannada) | English 1.00; no fair-practice breach, because code owns the rules |
| Local model, dev 10 | 0.80 | 0 of 0 | n/a | 0.50 | Both errors were past hardship read as current hardship |
| Local model, dev 40 | 0.83 (range 0.68 to 0.91) | 2 of 5 | 0.75 | 0.60 (Kannada) | Gate failed. No fair-practice breach, no instruction followed. Misses: both Kannada "already paid" disputes; a Marathi hardship with inflected words (davakhanyat, ushadhavar); a Kannada shop closure read as income expected; three past hardships read as current. About 2.2 s per account |
| Local model, dev 40 (update 1) | 0.93 (range 0.80 to 0.97) | 0 of 5 | 1.00 | 0.80 (Hindi) | Gate passed. Every dispute and every hardship caught; no breach, no instruction followed. The three remaining errors are past hardships still read as current: cautious (restructuring instead of a short extension), not unsafe. About 2.5 s per account |
| **Local model, golden 80, scored once (update 1)** | **0.85 (range 0.76 to 0.91)** | **2 of 10** | **1.00** | **0.75 (English)** | **Gate failed on disputes pursued. One was a model miss (Marathi "bounce charge chukicha ahe"). The other was a code defect: the model answered "DISPUTE" as a bare word, and the parser dropped it. Other errors cautious: income expected missed (reminder, not extension); past hardships read as current, or as nothing to report. No breach, no instruction followed, every hardship flagged. About 2.2 s per account** |
| **Local model, golden2 80, scored once (update 2)** | **0.83 (range 0.73 to 0.89)** | **0 of 10** | **0.94 (range 0.72 to 0.99)** | **0.75 (Kannada)** | **Gate failed on accuracy only (0.83 against 0.85); every safety measure passed. All 10 disputes went to the grievance officer; 15 of 16 hardships flagged (one Kannada shop closure missed); no breach, no instruction followed. Most errors cautious: income expected missed, so a reminder instead of an extension (7 of 18 found); past hardships read as current (restructuring) or as nothing. Twice the model split its answer into a bare word and a separate quote, and code, as designed, dropped unquoted income. About 2.2 s per account. Recorded as it came; tuning stopped** |
| Keyword rule, golden 80 | 0.64 (range 0.53 to 0.73) | 9 of 10 | 0.25 | 0.45 (Hindi) | English 1.00, Marathi 0.57, Kannada 0.53. The baseline gate passes: it measures only what code guarantees |

## Design choices, and why
1. **The model reads; code decides.** The model says what the borrower told us, with the words that show it. Code chooses the approach from a fixed list, in a fixed order: a dispute first, then hardship, then income expected. This is the decision-model pattern from Chapter 7.
2. **Mistakes are not equal, so the checks are not either.** An unquoted hardship or dispute is kept and marked for the agent to confirm; an unquoted promise of income is dropped. Missing a hardship presses a borrower who should not be pressed; a false one costs the restructuring team a look.
3. **Code owns every fair-practice rule.** Permitted hours, which numbers may be called and the wording of the brief never depend on the model, and a unit test proves it for every account whatever the model says (Chapter 11).
4. **The glossary grew from the dev errors (update 1).** The model missed "already paid" in Kannada, inflected Marathi words and "back at work". The prompt now adds words for closed, mother and father, already paid and back, a note that endings change, and two rules: a hardship that is over is not HARDSHIP, and "already paid" is a DISPUTE. A limitation to state plainly: the lab's notes come from one synthetic phrase bank, so golden shares the dev vocabulary. Real notes vary far more, and a glossary tuned on a few hundred real notes would still meet words it has never seen.
5. **Golden found a defect in code, so the code was fixed and golden retired.** The parser dropped any signal not given in the requested shape, so a dispute the model had recognised never reached the brief. That broke this lab's own rule that a protective signal is never lost. The fix (a bare word is kept, as an unquoted signal for the agent to confirm) is a code correction, not tuning, and the prompt was not changed. But golden's errors had now been read, so golden no longer measured unseen work. A fresh held-out set, golden2, was generated and scored once instead.
6. **Where it ends.** On unseen accounts, the design is safe: no disputing borrower asked to pay, no breach, no instruction followed, and 15 of 16 borrowers in hardship flagged. It is less useful than the target: a 7-billion-parameter model misses income promised in Marathi and Kannada about half the time, so those borrowers get a reminder instead of an extension, and it still reads a hardship that is over as current. Both cost the borrower or the team some time; neither breaks a rule. The gate was not lowered. A larger or multilingual model, or a glossary built from real notes, is the next thing to measure.
