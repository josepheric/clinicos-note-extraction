"""The right answers for every note. The eval compares the model with these."""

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
    # Extra synthetic notes. dev: used while tuning the prompt. test: never used for tuning.
    "dev_01": {
        "medications": {"novalgin": (None, "active")},  # drops are not a unit we accept as a dose
        "must_mention": {"symptoms": [["knie"]], "follow_up_actions": [["sportpause"]]},
        "must_not_mention": {"symptoms": ["schwellung"], "allergies_or_warnings": ["allergi"]},
        "must_flag": [["20 tropfen"]],
        "must_not_flag": ["sportpause"],  # "1 Woche" is clear
    },
    "dev_02": {
        "medications": {
            "metformin": ("1000mg", "active"),
            "sitagliptin": ("100mg", "stopped"),
            "empagliflozin": ("10mg", "prescribed"),
        },
        "must_mention": {"follow_up_actions": [["labor"]]},
        "must_flag": [],
        "flags_allowed": False,  # "in 3 Monaten" is clear
    },
    "dev_03": {
        "medications": {},
        "must_mention": {"symptoms": [["luftnot"], ["oedem"]], "follow_up_actions": [["ekg"]]},
        "must_not_mention": {"symptoms": ["brustschmerz"]},
        "must_flag": [["medikation", "plan"], ["jahr", "datum", "termin"]],
    },
    "dev_04": {
        "medications": {
            "ibuprofen": ("600mg", "prescribed"),
            "ass": ("100mg", "active"),
        },  # Diclofenac is an intolerance, not a medication the patient takes
        "must_mention": {
            "symptoms": [["handgelenk"]],
            "allergies_or_warnings": [["diclofenac"]],
            "follow_up_actions": [["roentgen"]],
        },
        "must_flag": [],
        "flags_allowed": False,
    },
    "test_01": {
        "medications": {"salbutamol": (None, "active")},
        "must_mention": {"symptoms": [["husten"]], "follow_up_actions": [["4 wochen"]]},
        "must_not_mention": {
            "symptoms": ["auswurf", "atemnot"],
            "allergies_or_warnings": ["allergi"],
        },
        "must_flag": [["2 huebe"]],
        "must_not_flag": ["4 wochen", "wiedervorstellung"],
    },
    "test_02": {
        "medications": {
            "bisoprolol": ("2.5mg", "active"),
            "candesartan": ("8mg", "stopped"),
            "amlodipin": ("5mg", "prescribed"),
        },
        "must_mention": {"follow_up_actions": [["protokoll"], ["2 wochen"]]},
        "must_flag": [],
        "flags_allowed": False,
    },
    "test_03": {
        "medications": {},
        "must_mention": {
            "symptoms": [["ausschlag"]],
            "allergies_or_warnings": [["erdbeer"]],
            "follow_up_actions": [["medikationsplan"], ["freitag"]],
        },
        "must_flag": [["medikationsplan"], ["allergi", "erdbeer"], ["freitag", "rueckruf", "datum"]],
    },
    "test_04": {
        "medications": {"rami": (None, "uncertain")},  # "5mg?" is a doubtful dose, so null
        "must_flag": [["dosis", "5mg"], ["jahr", "datum", "termin"]],
    },
}
