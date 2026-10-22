"""Load the synthetic Chandra Finance data: accounts, phones, repayments, promises, extensions, notes."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
TODAY = date(2026, 10, 30)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def _csv(name: str) -> list[dict]:
    with (DATA / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _by_account(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        out[r["account_id"]].append(r)
    return dict(out)


@lru_cache(maxsize=None)
def accounts() -> dict[str, dict]:
    rows = _csv("accounts.csv")
    for r in rows:
        r["emi"], r["overdue_amount"], r["days_past_due"] = float(r["emi"]), float(r["overdue_amount"]), int(r["days_past_due"])
    return {r["account_id"]: r for r in rows}


@lru_cache(maxsize=None)
def phones() -> dict[str, list[dict]]:
    return _by_account(_csv("phones.csv"))


@lru_cache(maxsize=None)
def repayments() -> dict[str, list[dict]]:
    return _by_account(_csv("repayments.csv"))


@lru_cache(maxsize=None)
def promises() -> dict[str, list[dict]]:
    return _by_account(_csv("promises.csv"))


@lru_cache(maxsize=None)
def extensions() -> dict[str, list[dict]]:
    return _by_account(_csv("extensions.csv"))


@lru_cache(maxsize=None)
def notes() -> dict[str, list[dict]]:
    out = _by_account(read_jsonl(DATA / "notes.jsonl"))
    return {k: sorted(v, key=lambda n: n["date"]) for k, v in out.items()}


@lru_cache(maxsize=None)
def holidays() -> dict[str, str]:
    return {r["date"]: r["name"] for r in _csv("holidays.csv")}


def queue(split: str) -> list[dict]:
    return read_jsonl(DATA / f"queue_{split}.jsonl")


def labels(split: str) -> list[dict]:
    return read_jsonl(DATA / f"labels_{split}.jsonl")
