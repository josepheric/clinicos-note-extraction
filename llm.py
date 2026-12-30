"""One function that calls the model. Swapping the provider means changing only this file."""

import os
import time
from dataclasses import dataclass

import httpx

from schema import NoteExtraction

URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "google/gemini-3.5-flash"
# Global endpoint: fine for synthetic notes, not for patient data. See "Production" in the README.
PROVIDER = {
    "only": ["google-vertex/global"],
    "allow_fallbacks": False,  # fail instead of silently using another host
    "data_collection": "deny",
    "zdr": True,
}


class ModelError(Exception):
    """The provider gave no usable answer (timeout, HTTP error, empty response)."""


@dataclass
class Reply:
    text: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    cost_usd: float


def call_model(messages: list[dict]) -> Reply:
    body = {
        "model": MODEL,
        "provider": PROVIDER,
        "messages": messages,
        "reasoning": {"effort": "low"},
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "note_extraction",
                "strict": True,
                "schema": NoteExtraction.model_json_schema(),
            },
        },
    }
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set. See Setup in the README.")
    headers = {"Authorization": f"Bearer {key}"}

    start = time.perf_counter()
    try:
        response = httpx.post(URL, json=body, headers=headers, timeout=60)
        if response.status_code in (401, 402, 403, 404):
            # Wrong key, no credit or blocked by settings: a retry cannot help, so stop everything.
            raise SystemExit(
                f"OpenRouter refused the request ({response.status_code}): {response.text[:200]}\n"
                "Check the key in .env, its credit and your OpenRouter privacy settings."
            )
        response.raise_for_status()
        data = response.json()
        usage = data["usage"]
        return Reply(
            text=data["choices"][0]["message"]["content"] or "",
            latency_s=time.perf_counter() - start,
            input_tokens=usage["prompt_tokens"],
            output_tokens=usage["completion_tokens"],  # includes hidden reasoning tokens
            cost_usd=usage["cost"],  # what OpenRouter charged for this call
        )
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as error:
        raise ModelError(f"model call failed: {error!r}") from error
