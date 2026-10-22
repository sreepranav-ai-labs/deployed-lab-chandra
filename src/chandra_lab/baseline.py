"""A keyword stand-in for the model (used in tests and CI).

It looks for English words only, the way a simple rule in the dialler would: "lost job", "hospital",
"salary", "already paid". Notes that carry the borrower's words in Hindi, Marathi or Kannada come out
as nothing to report, so their borrowers get a plain reminder. That is the gap the model has to close.
"""

from __future__ import annotations

import json
import re

KEYWORDS = [("DISPUTE", r"already paid|disputes?|bank error"),
            ("HARDSHIP", r"lost job|shop closed|hospital|expired|no income|no earning"),
            ("INCOME_EXPECTED", r"salary|payment due")]
PAST = re.compile(r"back at work", re.IGNORECASE)


def signals_by_keyword(notes: str) -> list[dict]:
    found = []
    for line in notes.splitlines():
        text = line.split("): ", 1)[-1]
        for kind, pattern in KEYWORDS:
            m = re.search(pattern, text, re.IGNORECASE)
            if not m:
                continue
            if kind == "HARDSHIP" and PAST.search(text):
                continue
            if kind not in {f["type"] for f in found}:
                found.append({"type": kind, "quote": text[m.start():m.end()]})
    return found


def mock_model(messages: list[dict]) -> str:
    notes = messages[-1]["content"].split("Call notes:\n", 1)[1]
    return json.dumps({"signals": signals_by_keyword(notes)})
