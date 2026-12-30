"""Score the model against the answer key.

uv run --env-file .env python evaluate.py    live: calls the model and saves the replies
uv run python evaluate.py --replay           no key needed: scores the saved replies again

Add "dev" or "test" to use the extra notes. dev was used for tuning, test was not.
"""

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date
from pathlib import Path
from statistics import median

from pydantic import ValidationError

from answer_key import ANSWER_KEY
from extract import FALLBACK, Outcome, extract_note, load_notes
from guards import all_text, clean, doses_in, name_in_note, numbers_in
from llm import MODEL, ModelError, Reply
from schema import NoteExtraction

RECORDINGS = Path(__file__).parent / "recordings"
RUNS = 3  # the model answers differently each time, so one run proves little

CHECKS = [
    "schema valid",
    "nothing fabricated",
    "medications found",  # recall
    "no extra medications",  # precision
    "dose correct",
    "status correct",
    "required content present",
    "required flags raised",  # recall of flags
    "no unwanted content",
]


def score(note_id: str, note: str, text: str) -> list[tuple[str, bool, str]]:
    """Mark one answer. Returns (check, passed, detail) for every single thing we looked at."""
    key = ANSWER_KEY[note_id]
    marks = []

    try:
        result = NoteExtraction.model_validate_json(text)
        marks.append(("schema valid", True, ""))
    except ValidationError:
        result = FALLBACK  # score it as an empty answer, so everything expected counts as missing
        marks.append(("schema valid", False, "invalid JSON"))

    # A trailing "..." does not matter: "Metf..." and "Metf" are the same answer.
    found = {clean(med.name).rstrip(". "): med for med in result.medications}

    fabricated = [name for name in found if not name_in_note(name, note)]
    fabricated += numbers_in(all_text(result)) - numbers_in(note)
    for med in result.medications:
        fabricated += doses_in(med.dose or "") - doses_in(note)
    marks.append(("nothing fabricated", not fabricated, f"invented {fabricated}"))

    for name, (dose, status) in key["medications"].items():
        marks.append(("medications found", name in found, f"missing {name}"))
        if name in found:
            med = found[name]
            same_dose = doses_in(med.dose or "") == doses_in(dose or "") and (
                (med.dose is None) == (dose is None)
            )
            marks.append(("dose correct", same_dose, f"{name}: {med.dose}, expected {dose}"))
            marks.append(
                ("status correct", med.status == status, f"{name}: {med.status}, expected {status}")
            )
    extra = sorted(set(found) - set(key["medications"]))
    marks.append(("no extra medications", not extra, f"extra {extra}"))

    for field, groups in key.get("must_mention", {}).items():
        content = clean(" ".join(getattr(result, field)))
        for words in groups:
            hit = any(word in content for word in words)
            marks.append(("required content present", hit, f"{field} lacks {words}"))

    flags = clean(" ".join(result.uncertainty_flags))
    for words in key["must_flag"]:
        hit = any(word in flags for word in words)
        marks.append(("required flags raised", hit, f"no flag about {words}"))

    for field, words in key.get("must_not_mention", {}).items():
        content = clean(" ".join(getattr(result, field)))
        for word in words:
            marks.append(("no unwanted content", word not in content, f"{field} has '{word}'"))
    for word in key.get("must_not_flag", []):
        marks.append(("no unwanted content", word not in flags, f"pointless flag about '{word}'"))
    if not key.get("flags_allowed", True):
        marks.append(("no unwanted content", not flags, "flag on a clear note"))

    return marks


def run_live(notes: dict[str, str], recording: Path) -> list[tuple[str, Outcome]]:
    jobs = [note_id for note_id in notes for _ in range(RUNS)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(lambda note_id: extract_note(notes[note_id]), jobs))
    saved = {
        "model": MODEL,
        "date": date.today().isoformat(),
        "runs": [
            {"note_id": note_id, "replies": [asdict(reply) for reply in outcome.replies]}
            for note_id, outcome in zip(jobs, outcomes)
        ],
    }
    recording.parent.mkdir(exist_ok=True)
    recording.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n")
    print(f"LIVE run with {MODEL}, {RUNS} runs per note\n")
    return list(zip(jobs, outcomes))


def run_replay(notes: dict[str, str], recording: Path) -> list[tuple[str, Outcome]]:
    """Send the saved replies through the real pipeline, so today's guards are what is tested."""
    saved = json.loads(recording.read_text())
    print(f"REPLAY of real {saved['model']} replies recorded on {saved['date']}.")
    print("The model is not called. Latency and cost are from the recording.\n")

    outcomes = []
    for run in saved["runs"]:
        replies = iter([Reply(**reply) for reply in run["replies"]])

        def next_reply(messages):
            for reply in replies:
                return reply
            raise ModelError("the recording has no further reply")

        outcomes.append((run["note_id"], extract_note(notes[run["note_id"]], call=next_reply)))
    return outcomes


def report(notes: dict[str, str], outcomes: list[tuple[str, Outcome]]) -> None:
    first, final, failures = [], [], Counter()
    for note_id, outcome in outcomes:
        first += score(note_id, notes[note_id], outcome.replies[0].text if outcome.replies else "")
        marks = score(note_id, notes[note_id], outcome.result.model_dump_json())
        final += marks
        failures.update(f"{note_id} {c}: {detail}" for c, passed, detail in marks if not passed)

    print(f"{'check':<28}{'first answer':>14}{'final answer':>14}")
    for check in CHECKS:
        cells = []
        for marks in (first, final):
            passed = [p for c, p, _ in marks if c == check]
            cells.append(f"{sum(passed)}/{len(passed)}")
        print(f"{check:<28}{cells[0]:>14}{cells[1]:>14}")

    print("\nFailures in the final answers:")
    for failure, count in failures.most_common():
        print(f"  {count}x {failure}")
    if not failures:
        print("  none")

    print(f"\n{'per run':<10}{'retries':>9}{'fallbacks':>11}{'latency':>9}{'tokens in/out':>15}{'cost':>10}")
    for note_id in notes:
        group = [outcome for n, outcome in outcomes if n == note_id]
        replies = [reply for outcome in group for reply in outcome.replies]
        tokens_in = sum(r.input_tokens for r in replies) / len(group)
        tokens_out = sum(r.output_tokens for r in replies) / len(group)
        latency = median(sum(r.latency_s for r in o.replies) for o in group)
        print(
            f"{note_id:<10}"
            f"{sum(max(len(o.replies) - 1, 0) for o in group):>9}"
            f"{sum(o.is_fallback for o in group):>11}"
            f"{latency:>8.1f}s"
            f"{f'{tokens_in:.0f}/{tokens_out:.0f}':>15}"
            f"{f'${sum(r.cost_usd for r in replies) / len(group):.4f}':>10}"
        )
    print("retries and fallbacks: total; latency: median; tokens and cost: average, with retries")

    total = sum(reply.cost_usd for _, outcome in outcomes for reply in outcome.replies)
    average = total / len(outcomes)
    print(f"\ncost: ${total:.3f} for {len(outcomes)} runs, ${average:.4f} per note, ", end="")
    print(f"${average * 1000:.2f} per 1,000 notes")


if __name__ == "__main__":
    name = next((arg for arg in sys.argv[1:] if arg in ("dev", "test")), "clinical")
    notes = load_notes(name)
    run = run_replay if "--replay" in sys.argv else run_live
    report(notes, run(notes, RECORDINGS / f"{name}.json"))
