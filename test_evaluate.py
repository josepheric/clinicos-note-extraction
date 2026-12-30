"""Prove that the eval works: good answers pass every check, and bad ones fail the right check."""

import copy
import json

from evaluate import CHECKS, score
from extract import load_notes


def answer(medications, symptoms=(), warnings=(), actions=(), flags=()):
    return {
        "symptoms": list(symptoms),
        "medications": [dict(zip(("name", "dose", "status"), med)) for med in medications],
        "allergies_or_warnings": list(warnings),
        "follow_up_actions": list(actions),
        "uncertainty_flags": list(flags),
    }


GOOD = {
    "note_01": answer(
        [("Ibuprofen", "400mg", "active")],
        symptoms=["trockener Reizhusten"],
        actions=["viel trinken", "Wiedervorstellung bei Fieber > 38.5 C"],
    ),
    "note_02": answer(
        [
            ("Ramipril", "5mg", "active"),
            ("Amlodipin", "5mg", "stopped"),
            ("HCT", "12.5mg", "uncertain"),
        ],
        flags=["Umstellung nur besprochen, bitte pruefen."],
    ),
    "note_03": answer(
        [],
        actions=["Nachsorge am kommenden Dienstag"],
        flags=["Brief fehlt.", "Dienstag ohne genaues Datum."],
    ),
    "note_04": answer(
        [("Fosfomycin", "3g", "prescribed")],
        warnings=["V.a. Penicillinallergie"],
        actions=["Kontrolle nur bei Persistenz"],
        flags=["Allergie nicht gesichert."],
    ),
    "note_05": answer(
        [("Metf...", None, "uncertain")],
        flags=["Dosis unklar: '1000?'", "14.05. ohne Jahr."],
    ),
}


def changed(note_id, edit):
    bad = copy.deepcopy(GOOD[note_id])
    edit(bad)
    return json.dumps(bad)


# (what is wrong, note, bad answer, the check that must fail)
BAD = [
    ("broken JSON", "note_01", '{"symptoms": [', "schema valid"),
    ("status not allowed", "note_01",
     changed("note_01", lambda a: a["medications"][0].update(status="maybe")), "schema valid"),
    ("Metf... completed to Metformin", "note_05",
     changed("note_05", lambda a: a["medications"][0].update(name="Metformin")), "nothing fabricated"),
    ("invented dose", "note_01",
     changed("note_01", lambda a: a["medications"][0].update(dose="600mg")), "nothing fabricated"),
    ("invented year", "note_05",
     changed("note_05", lambda a: a["follow_up_actions"].append("CT 14.05.2027")), "nothing fabricated"),
    ("drug missing", "note_02",
     changed("note_02", lambda a: a["medications"].pop()), "medications found"),
    ("symptom listed as a drug", "note_01",
     changed("note_01", lambda a: a["medications"].append(
         {"name": "Fieber", "dose": None, "status": "active"})), "no extra medications"),
    ("dose of another drug", "note_02",
     changed("note_02", lambda a: a["medications"][2].update(dose="5mg")), "dose correct"),
    ("stopped drug shown as active", "note_02",
     changed("note_02", lambda a: a["medications"][1].update(status="active")), "status correct"),
    ("allergy missing", "note_04",
     changed("note_04", lambda a: a["allergies_or_warnings"].clear()), "required content present"),
    ("missing letter not flagged", "note_03",
     changed("note_03", lambda a: a["uncertainty_flags"].pop(0)), "required flags raised"),
    ("denied fever listed as symptom", "note_01",
     changed("note_01", lambda a: a["symptoms"].append("Fieber")), "no unwanted content"),
]


if __name__ == "__main__":
    notes = load_notes()

    for note_id, good in GOOD.items():
        failed = [m for m in score(note_id, notes[note_id], json.dumps(good)) if not m[1]]
        assert not failed, (note_id, failed)
        print(f"pass   good answer for {note_id}")

    for label, note_id, text, check in BAD:
        failed = {c for c, passed, _ in score(note_id, notes[note_id], text) if not passed}
        assert check in failed, f"{label}: '{check}' did not catch it, only {failed}"
        print(f"caught {label} -> {check}")

    assert {check for *_, check in BAD} == set(CHECKS), "a check has no bad example"
    print("All checks proven.")
