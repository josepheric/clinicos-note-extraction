"""The right answers for the 5 notes, written by a person. The eval compares the model with these."""

# medications: name -> (dose, status)
# must_mention / must_flag: each item is a group of keywords, and at least one of them must appear.
# Keywords, not full sentences, because the model words its free text differently every time.
ANSWER_KEY = {
    "note_01": {
        "medications": {"ibuprofen": ("400mg", "active")},
        "must_mention": {"symptoms": [["husten"]], "follow_up_actions": [["trinken"], ["38.5"]]},
        "must_not_mention": {"symptoms": ["fieber"]},  # the note says "kein Fieber"
        "must_flag": [],
        "flags_allowed": False,  # nothing is unclear, so every flag here is noise
    },
    "note_02": {
        "medications": {
            "ramipril": ("5mg", "active"),
            "amlodipin": ("5mg", "stopped"),
            "hct": ("12.5mg", "uncertain"),  # only "besprochen", not prescribed
        },
        "must_flag": [["umstellung", "hct"]],
    },
    "note_03": {
        "medications": {},
        "must_mention": {"follow_up_actions": [["dienstag"]]},
        "must_flag": [["brief"], ["dienstag", "termin"]],
    },
    "note_04": {
        "medications": {"fosfomycin": ("3g", "prescribed")},
        "must_mention": {
            "allergies_or_warnings": [["penicillin"], ["v.a.", "verdacht", "nicht gesichert"]],
            "follow_up_actions": [["persistenz"]],
        },
        "must_flag": [["allergie"]],
    },
    "note_05": {
        # A pause before a CT is temporary, and the name is unreadable, so not "stopped".
        "medications": {"metf": (None, "uncertain")},
        "must_flag": [["dosis", "dosierung", "1000"], ["jahr", "datum", "termin"]],
    },
}
