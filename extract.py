"""Extract strict JSON from one clinical note."""

import json
import sys
from pathlib import Path

from llm import call_model
from prompt import SYSTEM_PROMPT
from schema import NoteExtraction

NOTES_FILE = Path(__file__).parent / "data" / "clinical_notes.json"


def main() -> None:
    note_id = sys.argv[1] if len(sys.argv) > 1 else "note_01"
    notes = {note["id"]: note["text"] for note in json.loads(NOTES_FILE.read_text())}

    reply = call_model(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": notes[note_id]},
        ]
    )
    result = NoteExtraction.model_validate_json(reply.text)

    print(result.model_dump_json(indent=2))
    print(
        f"{note_id}: {reply.latency_s:.1f}s, {reply.input_tokens} in / "
        f"{reply.output_tokens} out tokens, ${reply.cost_usd:.5f}"
    )

    # First check: every medication dose must appear in the note.
    for med in result.medications:
        assert med.dose is None or med.dose in notes[note_id], f"invented dose: {med.dose}"
    print("check passed: every dose is in the note")


if __name__ == "__main__":
    main()
