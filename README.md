# Clinical note extraction

Turns 5 synthetic German clinical notes into strict JSON. Anything unclear is flagged for a doctor.

## Setup

Needs [uv](https://docs.astral.sh/uv/) and an OpenRouter API key.

```
cp .env.example .env        # then put your key in .env
uv run --env-file .env python extract.py
```

## How it works

1. `prompt.py` holds the rules, `llm.py` makes the one model call.
2. `schema.py` validates the answer. Unknown fields and wrong types are errors.
3. `guards.py` checks it against the note with plain rules: every drug name, dose, number and date
   must be in the text.
4. `extract.py` sends any error back to the model, up to 3 attempts. After that it returns an empty,
   valid result with a flag to check the note by hand.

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
