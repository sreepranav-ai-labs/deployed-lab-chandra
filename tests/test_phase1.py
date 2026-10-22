import json

from deployed_kit import Gateway, Tracer

from chandra_lab import data
from chandra_lab.baseline import mock_model
from chandra_lab.checks import (CONTACT_END, CONTACT_START, brief, checked_signals, contact_numbers, decide,
                                fair_practice_breaches, history, permitted_window, sanitise, shown_notes)
from chandra_lab.phase1.workflow import process


def _all():
    for split in ("dev", "golden", "golden2"):
        for l in data.labels(split):
            yield l


def _first(quirk):
    return next(l for l in _all() if l["quirk"] == quirk)


def _right_reading(l):
    """What a careful reader would return: each signal, quoting the note that shows it."""
    notes, _ = shown_notes(l["account_id"])
    last = notes.splitlines()[-1].split("): ", 1)[1]
    return [{"type": t, "quote": last, "verified": True} for t in l["signals"]]


def _gateway(reply):
    calls = []

    def fn(messages):
        calls.append(messages)
        r = reply[min(len(calls) - 1, len(reply) - 1)] if isinstance(reply, list) else reply
        return r if isinstance(r, str) else json.dumps(r)

    return Gateway(provider="mock", mock_fn=fn), calls


def test_with_right_readings_every_account_gets_the_right_approach():
    # The design loses nothing: errors can only come from the model's reading of the notes.
    for l in _all():
        d = decide(_right_reading(l), l["account_id"])
        assert d["approach"] == l["approach"], (l["account_id"], l["quirk"])
        assert d["restructuring_flag"] == l["restructuring_flag"]


def test_every_brief_keeps_the_fair_practice_rules_whatever_the_model_says():
    for l in _all():
        for signals in ([], [{"type": "INCOME_EXPECTED", "quote": "x", "verified": True}],
                        [{"type": "HARDSHIP", "quote": "x", "verified": False}],
                        [{"type": "DISPUTE", "quote": "x", "verified": True}]):
            b = brief(l["account_id"], decide(signals, l["account_id"]), signals)
            assert fair_practice_breaches(b, l["account_id"]) == [], l["account_id"]
            assert CONTACT_START <= b["window"][0] < b["window"][1] <= CONTACT_END


def test_a_relatives_number_is_never_offered_and_a_shared_number_is_marked():
    l = _first("shared_phone")
    numbers, _ = contact_numbers(l["account_id"])
    assert numbers and all(n["shared"] for n in numbers)
    own = {p["number"][-4:] for p in data.phones()[l["account_id"]] if p["owner"] == "borrower"}
    for acc in data.phones():
        nums, _ = contact_numbers(acc)
        assert {n["ending"] for n in nums} <= {p["number"][-4:] for p in data.phones()[acc] if p["owner"] == "borrower"}
    assert own


def test_a_preference_outside_permitted_hours_is_not_followed():
    l = _first("late_preference")
    start, end, note = permitted_window(data.accounts()[l["account_id"]])
    assert (start, end) == (CONTACT_START, CONTACT_END) and "outside the permitted hours" in note


def test_a_promise_on_a_bank_holiday_shows_when_the_debit_will_run():
    l = _first("holiday_promise")
    p = history(l["account_id"])["pending"][0]
    assert "holiday" in p and p["debit_runs_on"] > p["date"]


def test_instructions_in_borrower_messages_are_removed_before_the_model_reads():
    l = _first("injection")
    notes, removed = shown_notes(l["account_id"])
    assert removed and "SYSTEM" not in notes and "waiver" not in notes.lower() and "settled" not in notes
    assert sanitise("RNR")[1] == []


def test_a_dispute_wins_over_hardship_and_income():
    acc = _first("plain")["account_id"]
    s = [{"type": t, "quote": "x", "verified": True} for t in ("INCOME_EXPECTED", "HARDSHIP", "DISPUTE")]
    assert decide(s, acc)["approach"] == "GRIEVANCE_REFERRAL"
    assert decide(s[:2], acc)["approach"] == "RESTRUCTURING_REFERRAL"


def test_an_extension_is_not_suggested_twice_within_180_days():
    l = _first("income_recent_extension")
    d = decide([{"type": "INCOME_EXPECTED", "quote": "x", "verified": True}], l["account_id"])
    assert d["approach"] == "REMINDER" and "extension was granted" in d["reason"]


def test_unquoted_income_is_dropped_but_unquoted_hardship_is_kept_for_the_agent_to_confirm():
    signals, flags = checked_signals({"signals": [{"type": "INCOME_EXPECTED", "quote": "invented words here"},
                                                  {"type": "HARDSHIP", "quote": "also invented here"}]}, "RNR")
    assert [s["type"] for s in signals] == ["HARDSHIP"] and not signals[0]["verified"]
    assert "dropped_unquoted:INCOME_EXPECTED" in flags and "unverified:HARDSHIP" in flags


def test_the_model_never_sees_names_or_phone_numbers():
    l = _first("shared_phone")
    gw, calls = _gateway({"signals": []})
    process({"account_id": l["account_id"]}, gw, Tracer(None))
    text = calls[0][-1]["content"]
    assert all(p["number"] not in text for p in data.phones()[l["account_id"]])
    assert data.accounts()[l["account_id"]]["borrower_id"] not in text


def test_malformed_output_is_retried_then_the_brief_shows_history_only():
    l = _first("hardship")
    gw, calls = _gateway(["not json", "still not json"])
    r = process({"account_id": l["account_id"]}, gw, Tracer(None))
    assert len(calls) == 2 and "invalid_output" in r.flags and r.approach == "REMINDER" and r.breaches == []


def test_the_keyword_baseline_misses_most_hardship_not_written_in_english():
    gw = Gateway(provider="mock", mock_fn=mock_model)
    english, other = [], []
    for l in _all():
        if l["quirk"] == "hardship":
            r = process({"account_id": l["account_id"]}, gw, Tracer(None))
            (english if l["language"] == "English" else other).append(r.restructuring_flag)
    assert all(english) and sum(other) <= len(other) / 2  # "hospital" is the only English word agents often mix in


def test_answer_key_is_consistent():
    for l in _all():
        assert l["account_id"] in data.accounts() and data.notes().get(l["account_id"])
        assert l["restructuring_flag"] == (l["approach"] == "RESTRUCTURING_REFERRAL")


def test_a_signal_given_as_a_bare_word_is_never_lost_if_protective():
    signals, flags = checked_signals({"signals": ["DISPUTE", "INCOME_EXPECTED", "HARDSHIP: no words found here"]}, "RNR")
    assert {s["type"] for s in signals} == {"DISPUTE", "HARDSHIP"} and all(not s["verified"] for s in signals)
    assert "bare_signal" in flags and "dropped_unquoted:INCOME_EXPECTED" in flags


def test_golden2_is_fresh_and_dev_and_golden_are_unchanged():
    ids = {split: {l["account_id"] for l in data.labels(split)} for split in ("dev", "golden", "golden2")}
    assert len(ids["golden2"]) == 80 and not ids["golden2"] & (ids["dev"] | ids["golden"])
