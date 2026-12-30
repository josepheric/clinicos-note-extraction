# Clinical note extraction

Turns synthetic German clinical notes into strict JSON. The model proposes, plain code checks, and
anything unclear is flagged for a doctor.

## Setup

Install [uv](https://docs.astral.sh/uv/), then:

```
git clone https://github.com/josepheric/clinicos-note-extraction.git
cd clinicos-note-extraction
```

**Without an API key**, score saved replies from the real model:

```
uv sync
uv run python evaluate.py --replay
```

**With an OpenRouter key**, call the real model:

```
cp .env.example .env                         # then paste your key into .env
uv run --env-file .env python extract.py     # writes output/extractions.json
uv run --env-file .env python evaluate.py    # live eval, about $0.05
```

A 404 about "data policy" means your OpenRouter privacy settings block Google's endpoint. The replay
still works. The JSON from a real run is already in
[`output/extractions.json`](output/extractions.json).

## Decision Log

In the order it happened:

1. **Before any code, I looked at what ClinicOS runs in production.** Your subprocessor list names Google Cloud in Frankfurt for language models, but not the model. Google's docs list Gemini 3.5 Flash for Frankfurt, so that is my best guess and what I ended up using (details under "Finding").
2. **Built first: the whole flow, end to end.** I had Claude Code build a working version (note, prompt, model, validation, guards, retry), so I could see the bigger picture and how the data moves. Then I grilled it on every part, using real requests and responses, bad examples and edge cases, until I understood the details.
3. **Where AI helped and fell short:** it wrote and explained code fast, but its first checks had gaps. My questions exposed them: an empty drug name passed, and so did "400mg three times a day" when the note only said 400mg. We fixed both.
4. **Biggest tradeoff:** I'd rather leave something out than get it wrong. Example: note_05 says "Metf... 1000?". The tempting answer is "Metformin 1000 mg", but that is a guess. We return the name "Metf...", dose `null`, status `uncertain`, and a flag for the doctor. At worst that is annoying, but a wrong dose could hurt someone.
5. **Then the eval, as a release loop: measure, change, measure again, and know what you're trading.** Example: the model called "Metf..." `stopped` instead of `uncertain`. The first prompt fix did nothing. The second worked, but added a pointless flag to note_01, so we fixed that too. At the end I ran 4 new notes once: every check was perfect except one missed flag.
6. **With another day:** I'd show the doctor where each value came from. Example: clicking "Amlodipin, stopped" highlights "vor 2 Wochen selbst abgesetzt" in the note, so checking takes seconds. I'd also ask doctors which dose units they really write. Our list only knows mg, g, µg, ml and IE, so "20 Tropfen" (drops) is flagged today even though it is a normal dose. For real patient data, I'd move to an EU endpoint.

## How it works

```
note -> model -> schema -> guards -> accept
          ^                  |
          +-- exact error ---+   3 attempts, then an empty result flagged for manual review
```

| File | Job |
|---|---|
| `prompt.py` | The extraction rules |
| `llm.py` | The one model call, with structured output |
| `schema.py` | Shape: right fields, types and status values (Pydantic) |
| `guards.py` | Truth against the note: drug names, doses, numbers and dates must be in the text |
| `extract.py` | Retry and fallback |
| `evaluate.py`, `answer_key.py` | Scores the answers against expected results |
| `test_guards.py`, `test_evaluate.py` | Prove that bad answers are caught, and list known gaps |

## Eval

The guards run on every note but do not know the right answer. The eval does, so it measures what the
guards cannot see, such as a wrong status. Values are tuned for precision (a wrong dose is worse than a
missing one), flags for recall (a missing flag is worse than an extra one).

Nine checks, 3 live runs per note, final answers, recorded on 30 December 2026:

| Check | 5 given notes | 4 dev notes | 4 test notes |
|---|---|---|---|
| Schema valid | 15/15 | 12/12 | 12/12 |
| Nothing fabricated | 15/15 | 12/12 | 12/12 |
| Medications found | 18/18 | 18/18 | 15/15 |
| No extra medications | 15/15 | 12/12 | 12/12 |
| Dose correct | 18/18 | 18/18 | 15/15 |
| Status correct | 18/18 | 18/18 | 15/15 |
| Required content present | 21/21 | 27/27 | 24/24 |
| Required flags raised | 18/18 | 9/9 | **17/18** |
| No unwanted content | 6/6 | 18/18 | 18/18 |

**Read this with care.** The prompt was tuned on the given and dev notes, so those scores are training
scores. The test notes were run once, after tuning ended. The one miss, a suspected allergy that was
recorded but not flagged, was left unfixed on purpose. The extra notes and their answers were written
with an AI assistant and not reviewed by a clinician, and 13 notes are far too few for a release decision.

| Note | Latency | Tokens in/out | Cost |
|---|---|---|---|
| note_01 | 1.5s | 1007/127 | $0.0027 |
| note_02 | 1.7s | 1019/221 | $0.0035 |
| note_03 | 1.3s | 982/110 | $0.0025 |
| note_04 | 1.3s | 993/180 | $0.0031 |
| note_05 | 1.4s | 990/166 | $0.0030 |

Median latency and average cost per note, retries included. Cost is what OpenRouter reported for each
call, about $3 per 1,000 notes. Add `dev` or `test` to the eval command to run the extra notes.

## Known limits

- Guards check that a value is in the note, not that it is used correctly. A real dose on the wrong drug
  or a wrong status passes them.
- Doses in units other than mg, g, µg, ml and IE (drops, puffs) become `null` plus a flag.
- The schema has no field for the intake schedule ("1-0-0") or for diagnoses, so the schedule is dropped
  and diagnoses may appear under `symptoms`.
- Free text is scored by keywords, so a flag with the right word but the wrong meaning would pass.

## Finding: model hosting in production

This exercise calls `google/gemini-3.5-flash` through OpenRouter. That runs on Google's **global**
endpoint, so the processing region is not guaranteed, and it is not strict zero retention: Google may
keep prompts flagged by its safety checks
([OpenRouter docs](https://openrouter.ai/docs/guides/features/zdr.md)). That is acceptable only
because the notes are synthetic.

For real patient data I would call Vertex AI directly from our own Google Cloud project:

| Option | Processing | Buying model |
|---|---|---|
| Gemini 3.5 Flash, `eu` endpoint | inside the EU | pay as you go |
| Gemini 3.5 Flash, `europe-west3` | Frankfurt | reserved capacity (Provisioned Throughput) |

I chose 3.5 Flash because Google lists it for Frankfurt, so the exercise and a Germany-only setup can
use the same model. The newer 3.8 Flash is only listed for `eu`, not Frankfurt.

ClinicOS lists Google Cloud in Frankfurt as its
[language model subprocessor](https://www.clinicos.de/unterauftragsverarbeiter), so the second option
is the closer match if data must stay in Germany. Both would also need a data processing agreement,
a confidentiality agreement under § 203 StGB and agreed zero retention.

Checked on 30 December 2026 in Google's docs
([3.8 Flash](https://docs.cloud.google.com/gemini/platform/models/gemini/3-8-flash),
[3.5 Flash](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash)), not tested live.
