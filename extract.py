"""Extract strict JSON from every note: model -> schema -> guards -> retry or fallback."""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from guards import find_problems
from llm import ModelError, Reply, call_model
from prompt import SYSTEM_PROMPT
from schema import NoteExtraction

ROOT = Path(__file__).parent
OUTPUT_FILE = ROOT / "output" / "extractions.json"
MAX_ATTEMPTS = 3

# Valid but empty: after repeated failures we would rather say nothing than something wrong.
FALLBACK = NoteExtraction(
    symptoms=[],
    medications=[],
    allergies_or_warnings=[],
    follow_up_actions=[],
    uncertainty_flags=["Automatische Extraktion fehlgeschlagen. Notiz bitte manuell pruefen."],
)


@dataclass
class Outcome:
    result: NoteExtraction
    is_fallback: bool = False
    replies: list[Reply] = field(default_factory=list)  # every attempt costs time and money
    problems: list[str] = field(default_factory=list)  # everything that caused a retry


def check_reply(note: str, text: str) -> tuple[NoteExtraction | None, list[str]]:
    """Return the parsed result and its problems. No problems means it can be used."""
    try:
        result = NoteExtraction.model_validate_json(text)
    except ValidationError as error:
        return None, [f"{e['loc']}: {e['msg']}" for e in error.errors()]
    return result, find_problems(note, result)


def extract_note(note: str, call=call_model) -> Outcome:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": note},
    ]
    outcome = Outcome(result=FALLBACK, is_fallback=True)

    for _ in range(MAX_ATTEMPTS):
        try:
            reply = call(messages)
        except ModelError as error:
            outcome.problems.append(str(error))
            continue  # nothing to correct, so just ask again
        outcome.replies.append(reply)

        result, problems = check_reply(note, reply.text)
        if not problems:
            outcome.result, outcome.is_fallback = result, False
            return outcome

        # Show the model its own answer and exactly what was wrong with it.
        outcome.problems += problems
        feedback = "Your answer was rejected. Fix this and return the full JSON:\n- "
        messages += [
            {"role": "assistant", "content": reply.text},
            {"role": "user", "content": feedback + "\n- ".join(problems)},
        ]
    return outcome


def load_notes(name: str = "clinical") -> dict[str, str]:
    file = ROOT / "data" / f"{name}_notes.json"
    return {note["id"]: note["text"] for note in json.loads(file.read_text())}


def main() -> None:
    notes = load_notes()
    with ThreadPoolExecutor() as pool:  # all notes at once; each latency is still per note
        outcomes = dict(zip(notes, pool.map(extract_note, notes.values())))

    for note_id, outcome in outcomes.items():
        replies = outcome.replies
        print(
            f"{note_id}: {'FALLBACK' if outcome.is_fallback else 'ok'}, "
            f"{len(replies)} replies, "
            f"{sum(r.latency_s for r in replies):.1f}s, "
            f"{sum(r.input_tokens for r in replies)} in / "
            f"{sum(r.output_tokens for r in replies)} out tokens, "
            f"${sum(r.cost_usd for r in replies):.5f}"
        )
        for problem in outcome.problems:
            print(f"  rejected: {problem}")

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    data = {note_id: outcome.result.model_dump() for note_id, outcome in outcomes.items()}
    OUTPUT_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {OUTPUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
