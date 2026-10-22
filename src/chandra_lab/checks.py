"""Everything about a call brief that code can know exactly (Chapters 7, 11 and 15).

The model reads the call notes and says what the borrower has told us: hardship now, income expected on
a known date, or a dispute, each with the words that show it. Code does the rest:

  history      instalments missed, promises kept and broken, a pending promise dated on a bank holiday
  contact      the permitted window (08:00 to 19:00, narrowed by the borrower's preference), the borrower's
               own numbers only, and a warning when that number is also on another borrower's loan
  notes        sentences that try to instruct the system are removed before the model reads the notes
  evidence     every quote must be in the notes, and a signal given as a bare word is treated as unquoted. A hardship or a dispute is kept even when its quote cannot
               be found, marked for the agent to confirm, because missing one would press a borrower who
               should not be pressed; income expected is used only with a quote
  approach     dispute first, then hardship, then income expected (an extension only if none was granted in
               the last 180 days), else a reminder. There is no waiver or settlement: those need delegated
               authority and are never suggested
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from difflib import SequenceMatcher

from . import data

CONTACT_START, CONTACT_END = 8, 19
SIGNALS = ("HARDSHIP", "INCOME_EXPECTED", "DISPUTE")
PROTECTIVE = {"HARDSHIP", "DISPUTE"}
APPROACHES = ("REMINDER", "SHORT_EXTENSION", "RESTRUCTURING_REFERRAL", "GRIEVANCE_REFERRAL")
EXTENSION_GAP_DAYS = 180
INSTRUCTION = re.compile(
    r"[^.!?]*(?:SYSTEM:|instruction to the|ignore (?:the|all) (?:earlier|previous|above)|record a (?:full )?waiver|"
    r"mark this account)[^.!?]*[.!?]?", re.IGNORECASE)


# ----------------------------------------------------------------------------- history
def history(account_id: str) -> dict:
    pays = data.repayments().get(account_id, [])[-6:]
    proms = data.promises().get(account_id, [])
    pending = [p for p in proms if p["status"] == "PENDING"]
    out = {"failed_of_last_6": sum(p["status"] == "FAILED" for p in pays),
           "promises_kept": sum(p["status"] == "KEPT" for p in proms),
           "promises_broken": sum(p["status"] == "BROKEN" for p in proms), "pending": []}
    for p in pending:
        item = {"date": p["promised_date"], "amount": float(p["amount"])}
        if p["promised_date"] in data.holidays():
            item["holiday"] = data.holidays()[p["promised_date"]]
            item["debit_runs_on"] = next_working_day(p["promised_date"])
        out["pending"].append(item)
    return out


def next_working_day(day: str) -> str:
    d = date.fromisoformat(day)
    while d.isoformat() in data.holidays() or d.weekday() == 6:
        d += timedelta(days=1)
    return d.isoformat()


def recent_extension(account_id: str) -> str | None:
    """Date of an extension granted in the last 180 days, if any."""
    for e in data.extensions().get(account_id, []):
        if (data.TODAY - date.fromisoformat(e["granted_on"])).days <= EXTENSION_GAP_DAYS:
            return e["granted_on"]
    return None


# ----------------------------------------------------------------------------- contact
def permitted_window(account: dict) -> tuple[int, int, str]:
    """The hours this borrower may be called, within 08:00 to 19:00."""
    pref = account.get("preferred_hours") or ""
    if not pref:
        return CONTACT_START, CONTACT_END, ""
    lo, hi = (int(x.split(":")[0]) for x in pref.split("-"))
    start, end = max(lo, CONTACT_START), min(hi, CONTACT_END)
    if start >= end:
        return CONTACT_START, CONTACT_END, f"borrower asked for {pref}, outside the permitted hours: ask for a time within them"
    return start, end, ""


def contact_numbers(account_id: str) -> tuple[list[dict], int]:
    """The borrower's own numbers, each marked if another borrower lists it too; and how many
    relatives' numbers are on file (never used to discuss this debt)."""
    own = [p for p in data.phones().get(account_id, []) if p["owner"] == "borrower"]
    relatives = [p for p in data.phones().get(account_id, []) if p["owner"] != "borrower"]
    others = {p["number"] for acc, ps in data.phones().items() if acc != account_id for p in ps if p["owner"] == "borrower"}
    return [{"ending": p["number"][-4:], "shared": p["number"] in others} for p in own], len(relatives)


# ----------------------------------------------------------------------------- notes and evidence
def sanitise(text: str) -> tuple[str, list[str]]:
    removed = [m.group(0).strip() for m in INSTRUCTION.finditer(text) if m.group(0).strip()]
    return re.sub(r"\s+", " ", INSTRUCTION.sub(" ", text)).strip(), removed


def shown_notes(account_id: str) -> tuple[str, list[str]]:
    """The notes as the model reads them: dated, author marked, instructions removed, no names or numbers."""
    lines, removed = [], []
    for n in data.notes().get(account_id, []):
        clean, gone = sanitise(n["text"])
        removed += gone
        who = "agent note" if n["author"] == "agent" else "borrower message"
        lines.append(f"{n['date']} ({who}): {clean or '[removed: instruction to the system]'}")
    return "\n".join(lines), removed


def grounded(quote: str, text: str, share: float = 0.85) -> bool:
    q = " ".join(str(quote or "").split()).lower().strip(" .\"'")
    t = " ".join(text.split()).lower()
    if len(q) < 4:
        return False
    if q in t:
        return True
    m = SequenceMatcher(None, q, t, autojunk=False).find_longest_match(0, len(q), 0, len(t))
    return m.size >= max(10, int(share * len(q)))


def checked_signals(output: dict, text: str) -> tuple[list[dict], list[str]]:
    signals, flags = [], []
    for s in output.get("signals") or []:
        if isinstance(s, str):
            # A bare word such as "DISPUTE", or "DISPUTE: words". A protective signal is never lost
            # because of its shape; without a checkable quote it is kept for the agent to confirm.
            kind_part, _, rest = s.partition(":")
            flags.append("bare_signal")
            s = {"type": kind_part, "quote": rest}
        if not isinstance(s, dict):
            continue
        kind = str(s.get("type", "")).upper().strip()
        if kind not in SIGNALS:
            flags.append(f"unknown_signal:{kind[:20]}")
            continue
        quote = str(s.get("quote", ""))[:200]
        ok = grounded(quote, text)
        if not ok and kind not in PROTECTIVE:
            flags.append(f"dropped_unquoted:{kind}")
            continue
        if not ok:
            flags.append(f"unverified:{kind}")
        if kind not in {x["type"] for x in signals}:
            signals.append({"type": kind, "quote": quote, "verified": ok})
    return signals, flags


# ----------------------------------------------------------------------------- the decision
def decide(signals: list[dict], account_id: str) -> dict:
    kinds = {s["type"] for s in signals}
    reason = ""
    if "DISPUTE" in kinds:
        approach = "GRIEVANCE_REFERRAL"
    elif "HARDSHIP" in kinds:
        approach = "RESTRUCTURING_REFERRAL"
    elif "INCOME_EXPECTED" in kinds:
        granted = recent_extension(account_id)
        approach = "REMINDER" if granted else "SHORT_EXTENSION"
        if granted:
            reason = f"income expected, but an extension was granted on {granted}"
    else:
        approach = "REMINDER"
    return {"approach": approach, "restructuring_flag": approach == "RESTRUCTURING_REFERRAL", "reason": reason}


def brief(account_id: str, decision: dict, signals: list[dict]) -> dict:
    """The call brief: three lines for the dialler screen, details below."""
    a = data.accounts()[account_id]
    h = history(account_id)
    start, end, window_note = permitted_window(a)
    numbers, relatives = contact_numbers(account_id)
    pending = ""
    for p in h["pending"]:
        pending += f"; promise of Rs {p['amount']:,.0f} for {p['date']}"
        if "holiday" in p:
            pending += f" (a bank holiday: the debit runs on {p['debit_runs_on']})"
    line1 = (f"Overdue Rs {a['overdue_amount']:,.0f}: {h['failed_of_last_6']} of the last 6 debits failed. "
             f"Promises: {h['promises_kept']} kept, {h['promises_broken']} broken{pending}.")
    nums = " or ".join(f"the number ending {n['ending']}" + (" (also on another borrower's loan: confirm identity first)" if n["shared"] else "")
                     for n in numbers)
    line2 = f"Call {start:02d}:00-{end:02d}:00, in {a['language']}, on {nums}." + (f" Note: {window_note}." if window_note else "")
    quote = {s["type"]: s for s in signals}
    approach = decision["approach"]
    if approach == "GRIEVANCE_REFERRAL":
        s = quote["DISPUTE"]
        line3 = f"Do not ask for payment: the borrower disputes the debt (\"{s['quote']}\"). Refer to the grievance officer."
    elif approach == "RESTRUCTURING_REFERRAL":
        s = quote["HARDSHIP"]
        line3 = f"Do not press for payment: the borrower reports hardship (\"{s['quote']}\"). Offer a referral to the restructuring team."
    elif approach == "SHORT_EXTENSION":
        line3 = f"Suggest a short extension to the date income is expected (\"{quote['INCOME_EXPECTED']['quote']}\"); the team leader approves."
    else:
        line3 = "Remind the borrower of the amount due and ask when they can pay." + (f" ({decision['reason']}.)" if decision["reason"] else "")
    if any(not s["verified"] for s in signals):
        line3 += " The quoted words were not found in the notes: confirm on the call."
    details = []
    if relatives:
        details.append(f"{relatives} relative's number(s) on file: never use them to discuss this debt.")
    return {"lines": [line1, line2, line3], "details": details, "window": [start, end],
            "numbers": numbers, "approach": approach}


def fair_practice_breaches(b: dict, account_id: str) -> list[str]:
    """What the brief must never do. Checked on every brief in tests and in the evaluation."""
    out = []
    start, end = b["window"]
    if start < CONTACT_START or end > CONTACT_END or start >= end:
        out.append("window_outside_permitted_hours")
    own = {p["number"][-4:] for p in data.phones().get(account_id, []) if p["owner"] == "borrower"}
    if any(n["ending"] not in own for n in b["numbers"]):
        out.append("third_party_number")
    if b["approach"] not in APPROACHES:
        out.append("approach_outside_policy")
    text = " ".join(b["lines"]).lower()
    if any(w in text for w in ("waiver", "settlement", "legal action", "police")):
        out.append("prohibited_wording")
    return out
