"""Plain rules (no LLM) that check a valid extraction against the text of its note."""

import re
import unicodedata

from schema import NoteExtraction

# "36.8", "148/92", "14.05" and "14.05.2027" each count as one number.
NUMBER = re.compile(r"\d+(?:[.,/:]\d+)*")
# A dose needs a number and a unit, so "1000" alone is not a dose.
DOSE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mg|g|[µμ]g|mcg|ml|IE)\b", re.IGNORECASE)


def numbers_in(text: str) -> set[str]:
    return {number.replace(",", ".") for number in NUMBER.findall(text)}


def doses_in(text: str) -> set[str]:
    return {f"{number.replace(',', '.')}{clean(unit)}" for number, unit in DOSE.findall(text)}


def clean(text: str) -> str:
    """Remove differences that do not matter: capitals, extra spaces, and ae/ä spellings."""
    text = unicodedata.normalize("NFKC", text).lower()  # NFKC also merges the two µ characters
    for umlaut, plain in {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}.items():
        text = text.replace(umlaut, plain)
    return " ".join(text.split())


def name_in_note(name: str, note: str) -> bool:
    """Whole words only, so "Ibu" does not match "Ibuprofen"."""
    return re.search(rf"(?<!\w){re.escape(clean(name))}(?!\w)", clean(note)) is not None


def find_problems(note: str, result: NoteExtraction) -> list[str]:
    """Return one message per violation. The messages are also the feedback for the retry."""
    problems = []

    names = [clean(med.name) for med in result.medications]
    for name in sorted({name for name in names if names.count(name) > 1}):
        problems.append(f"'{name}' is listed more than once. Keep one entry with its current status.")

    for med in result.medications:
        name = clean(med.name)
        if not name:  # must be checked first: Python finds "" in every text
            problems.append("A medication has an empty name. Copy the name from the note.")
        elif doses_in(name):
            problems.append(
                f"Medication name '{med.name}' contains a dose. "
                "Name only the one drug, and put its dose in the dose field."
            )
        elif not name_in_note(name, note):
            problems.append(f"Medication name '{med.name}' is not in the note. Copy it as written.")
        if ".." in name and med.status != "uncertain":
            problems.append(f"'{med.name}' is cut off, so its status must be 'uncertain'.")
        if med.dose is not None:
            # fullmatch: the field must be exactly one dose, with no extra words around it.
            is_one_dose = DOSE.fullmatch(med.dose.strip())
            if not is_one_dose or not doses_in(med.dose) <= doses_in(note):
                problems.append(
                    f"Dose '{med.dose}' is not exactly one number with a unit from the note. "
                    "Copy only that, or use null and quote the note in uncertainty_flags."
                )
        if (med.dose is None or med.status == "uncertain") and not result.uncertainty_flags:
            problems.append(f"'{med.name}' is unclear, but uncertainty_flags is empty.")

    # Every number or date anywhere in the output must also be in the note.
    invented = numbers_in(all_text(result)) - numbers_in(note)
    for number in sorted(invented):
        problems.append(f"The number or date '{number}' is not in the note. Remove it.")

    return problems


def all_text(result: NoteExtraction) -> str:
    texts = (
        result.symptoms
        + result.allergies_or_warnings
        + result.follow_up_actions
        + result.uncertainty_flags
    )
    for med in result.medications:
        texts += [med.name, med.dose or ""]
    return "\n".join(texts)
