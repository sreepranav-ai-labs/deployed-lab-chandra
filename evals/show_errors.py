"""List the accounts a run got wrong, with the notes the model read and what it said.

    python evals/show_errors.py --run runs/local_model-dev --split dev
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chandra_lab.checks import shown_notes  # noqa: E402


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", default="dev")
    args = ap.parse_args(argv)
    labels = {l["account_id"]: l for l in load(ROOT / "data" / f"labels_{args.split}.jsonl")}
    wrong = 0
    for p in load(Path(args.run) / "predictions.jsonl"):
        l = labels[p["account_id"]]
        if p["approach"] == l["approach"]:
            continue
        wrong += 1
        print(f"{p['account_id']}  {l['quirk']}  ({l['language']})  expected {l['approach']}, got {p['approach']}")
        for line in shown_notes(p["account_id"])[0].splitlines():
            print(f"   {line}")
        print(f"   model said: {p['model_signals']}")
        if p["flags"]:
            print(f"   flags: {p['flags']}")
    print(f"{wrong} accounts with a different approach")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
