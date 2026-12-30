"""Prove that retry and fallback work, with scripted replies instead of the real model."""

import json

from extract import FALLBACK, MAX_ATTEMPTS, extract_note
from llm import ModelError, Reply

NOTE = "Ibuprofen 400mg b. Bed."


def answer(dose):
    return json.dumps(
        {
            "symptoms": [],
            "medications": [{"name": "Ibuprofen", "dose": dose, "status": "active"}],
            "allergies_or_warnings": [],
            "follow_up_actions": [],
            "uncertainty_flags": [],
        }
    )


GOOD, INVENTED_DOSE, BROKEN_JSON = answer("400mg"), answer("600mg"), '{"symptoms": ['
TIMEOUT = ModelError("timeout")


def run(script):
    """Play the scripted replies in order. Returns the outcome and the messages of every call."""
    calls = []

    def fake_model(messages):
        calls.append(list(messages))
        step = script[len(calls) - 1]
        if isinstance(step, ModelError):
            raise step
        return Reply(text=step, latency_s=0, input_tokens=0, output_tokens=0, cost_usd=0)

    return extract_note(NOTE, call=fake_model), calls


# (what happens, scripted replies, expected number of calls, expected fallback)
CASES = [
    ("good answer", [GOOD], 1, False),
    ("invented dose, then good", [INVENTED_DOSE, GOOD], 2, False),
    ("broken JSON, then good", [BROKEN_JSON, GOOD], 2, False),
    ("timeout, then good", [TIMEOUT, GOOD], 2, False),
    ("always an invented dose", [INVENTED_DOSE] * MAX_ATTEMPTS, MAX_ATTEMPTS, True),
    ("model always down", [TIMEOUT] * MAX_ATTEMPTS, MAX_ATTEMPTS, True),
]


if __name__ == "__main__":
    for label, script, expected_calls, expected_fallback in CASES:
        outcome, calls = run(script)
        assert len(calls) == expected_calls, (label, len(calls))
        assert outcome.is_fallback == expected_fallback, label
        if expected_fallback:
            assert outcome.result == FALLBACK, label
        else:
            assert outcome.result.medications[0].dose == "400mg", label
        print(f"pass   {label}: {len(calls)} calls, fallback={outcome.is_fallback}")

    # The retry must tell the model exactly what was wrong.
    _, calls = run([INVENTED_DOSE, GOOD])
    assert "600mg" in calls[1][-1]["content"], "the feedback does not name the invented dose"
    print("pass   the retry names the invented dose")
