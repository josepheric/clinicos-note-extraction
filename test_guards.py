"""What the guards accept and reject. The last block lists known gaps, so nobody is surprised."""

from guards import find_problems
from schema import Medication, NoteExtraction

ACCEPT, REJECT = True, False

# (note, name, dose, status, expected)
MEDICATIONS = [
    ("Ibuprofen 400mg", " ibuprofen\n", "400 mg", "active", ACCEPT),
    ("HCT 12.5mg", "HCT", "12,5mg", "active", ACCEPT),
    ("Saeurehemmer 20mg", "Säurehemmer", "20mg", "active", ACCEPT),
    ("L-Thyroxin 50 \u00b5g", "L-Thyroxin", "50 \u03bcg", "active", ACCEPT),  # two different µ
    ("Vitamin B12 1000µg", "Vitamin B12", "1000µg", "active", ACCEPT),
    ("Metf... 1000?", "Metf...", None, "uncertain", ACCEPT),
    ("Metf... 1000?", "Metf...", None, "stopped", REJECT),
    ("Metf... 1000?", "Metformin", None, "uncertain", REJECT),
    ("Metf... 1000?", "Metf...", "1000", "uncertain", REJECT),
    ("Metf... 1000?", "Metf...", "1000 mg", "uncertain", REJECT),
    ("Ibuprofen 400mg", "", None, "uncertain", REJECT),
    ("Ibuprofen 400mg", "Ibu", "400mg", "active", REJECT),
    ("Ibuprofen 400mg", "Ibuprofen", "400mg dreimal taeglich", "active", REJECT),
    ("HCT 12.5mg", "HCT", "2.5mg", "active", REJECT),
    ("Ramipril 5mg + HCT 12.5mg", "Ramipril 5mg + HCT", "12.5mg", "active", REJECT),
    ("Ramipril 5mg + HCT 12.5mg", "HCT", "5mg + HCT 12.5mg", "active", REJECT),
    # Known gaps: wrong, but accepted. These need the eval and the doctor.
    ("Ramipril 5mg + HCT 12.5mg", "HCT", "5mg", "active", ACCEPT),  # dose of another drug
    ("Amlodipin 5mg abgesetzt", "Amlodipin", "5mg", "active", ACCEPT),  # wrong status
    ("Kein Fieber", "Fieber", None, "uncertain", ACCEPT),  # not a drug
]

# (note, sentence written by the model, expected)
SENTENCES = [
    ("CT am 14.05.", "CT am 14.05.", ACCEPT),
    ("Fieber > 38.5", "Fieber > 38,5", ACCEPT),
    ("CT am 14.05.", "CT am 14.05.2027", REJECT),
    ("CT am 14.05.", "CT am 14.05. um 10 Uhr", REJECT),
    ("RR 148/92", "RR 92/148", REJECT),
    # Known gaps
    ("Kontrolle bei Bedarf", "Kontrolle in zwei Wochen", ACCEPT),  # number written as a word
    ("seit 3 Tagen", "seit 3 Wochen", ACCEPT),  # right number, wrong unit
]


def accepted(note, medications=(), sentences=()):
    result = NoteExtraction(
        symptoms=[],
        medications=list(medications),
        allergies_or_warnings=[],
        follow_up_actions=list(sentences),
        uncertainty_flags=["Bitte pruefen."],
    )
    return not find_problems(note, result)


if __name__ == "__main__":
    for note, name, dose, status, expected in MEDICATIONS:
        medication = Medication(name=name, dose=dose, status=status)
        assert accepted(note, medications=[medication]) == expected, (note, name, dose, status)
    for note, sentence, expected in SENTENCES:
        assert accepted(note, sentences=[sentence]) == expected, (note, sentence)
    print(f"All {len(MEDICATIONS) + len(SENTENCES)} guard cases behave as expected.")
