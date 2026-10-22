"""Phase 1: prepare the call brief for one overdue account (Chapters 7, 11 and 15).

The model makes one narrow judgement: what has the borrower told us that the next call must respect?
It reads the call notes (instructions removed, no names or numbers) and returns hardship, income
expected or a dispute, each with the words that show it. Code checks every quote, computes the history,
the permitted window and the numbers to call, chooses the suggested approach, and writes the brief.

The agent decides the approach on the call; the team leader approves any extension; nothing is sent
to the borrower by this system.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from deployed_kit import Gateway, Tracer

from ..checks import brief, checked_signals, decide, fair_practice_breaches, shown_notes
from .prompts import SYSTEM, USER


@dataclass
class Result:
    account_id: str
    approach: str
    restructuring_flag: bool
    signals: list = field(default_factory=list)
    model_signals: list = field(default_factory=list)
    brief: dict = field(default_factory=dict)
    breaches: list = field(default_factory=list)
    removed_instructions: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    status: str = "FOR_AGENT"
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    cost: float = 0.0


def as_dict(r: Result) -> dict:
    return asdict(r)


def read_notes(notes: str, gateway: Gateway) -> tuple[dict, list[str], dict]:
    flags, output, completions = [], None, []
    for attempt in range(2):
        retry = "" if attempt == 0 else "\n\nYour last reply was not valid JSON. Reply with the JSON object only."
        c = gateway.complete([{"role": "system", "content": SYSTEM},
                              {"role": "user", "content": USER.format(notes=notes) + retry}], json_mode=True)
        completions.append(c)
        try:
            candidate = c.json()
            if isinstance(candidate.get("signals", []), list):
                output = candidate
                break
        except (ValueError, json.JSONDecodeError):
            pass
        flags.append("malformed_output")
    if output is None:
        flags.append("invalid_output")
        output = {"signals": []}
    usage = dict(tokens_in=sum(c.tokens_in for c in completions), tokens_out=sum(c.tokens_out for c in completions),
                 latency_ms=sum(c.latency_ms for c in completions), cost=sum(c.cost for c in completions))
    return output, flags, usage


def process(item: dict, gateway: Gateway, tracer: Tracer) -> Result:
    account_id = item["account_id"]
    trace = tracer.new_trace()
    notes, removed = shown_notes(account_id)
    with tracer.span(trace, "read_notes", account_id=account_id) as span:
        output, flags, usage = read_notes(notes, gateway)
        signals, more = checked_signals(output, notes)
        span["signals"] = [s["type"] for s in signals]
    with tracer.span(trace, "decide", account_id=account_id) as span:
        decision = decide(signals, account_id)
        b = brief(account_id, decision, signals)
        breaches = fair_practice_breaches(b, account_id)
        span["approach"], span["breaches"] = decision["approach"], breaches
    if "invalid_output" in flags:
        flags.append("notes_not_read: brief shows history and contact rules only")
    return Result(account_id, decision["approach"], decision["restructuring_flag"], signals, output.get("signals") or [],
                  b, breaches, removed, flags + more, **usage)
