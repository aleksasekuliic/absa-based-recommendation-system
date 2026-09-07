"""Prompt, schema and parsing shared by the bulk extraction and the gold-set run.

These must stay byte-identical across both runs: if the gold labels came from a
different prompt, the agreement number measures the prompt, not the model.
"""
import json
import os
import pathlib
import anthropic
import pandas as pd
from dotenv import load_dotenv

from taxonomy import ASPECTS, PROMPT_BLOCK

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "out"
load_dotenv(OUT.parents[1] / ".env")
client = anthropic.Anthropic(api_key=os.environ["CLAUDE_API_KEY"])

SYSTEM = f"""You extract aspect-based sentiment from consumer electronics reviews.

For each numbered review, identify which of the aspects below the reviewer actually
comments on, and score the sentiment they express about each from -1.0 (strongly
negative) to +1.0 (strongly positive). Use 0.0 only for genuinely neutral mentions.

ASPECTS:
{PROMPT_BLOCK}

RULES:
- Only emit an aspect the reviewer actually comments on. A review may yield one aspect or ten.
Emit an empty list if it comments on none.
- Aspects are often implicit. "It came apart after a week" is reliability, not build_quality.
"I had to buy a separate hub" is port_selection.
- Respect negation and concession. "Not bad at all" is positive. "Great sound, shame about the fit"
is positive sound_quality and negative comfort.
- price_value is whether the price felt justified, not the star rating. "Expensive but
worth every penny" is positive price_value.
- Score the reviewer's own experience. If they mention that others complained but they
had no trouble, score their experience, not the complaint.
- Never emit an aspect name outside the list above.
- Emit one object per input review, in order, even when its aspect list is empty.

EXAMPLES:
[1] Sound is genuinely excellent for the money, deep bass without being muddy. But the
earcups clamp too hard and my ears ache after an hour. ANC is average at best.
[2] Not bad for the price. Getting 540/510 MB/s which matches the spec. Runs warm in a
cramped enclosure but nothing alarming. Windows saw it instantly, no drivers needed.
[3] Covers my whole two-storey house including the garden, which the old one never
managed. The app is a mess though, took three tries to get the firmware updated.
Support never answered my email.

{{"reviews":[
{{"i":1,"a":[{{"n":"sound_quality","s":0.9}},{{"n":"price_value","s":0.7}},{{"n":"comfort","s":-0.8}},{{"n":"noise_cancellation","s":-0.2}}]}},
{{"i":2,"a":[{{"n":"price_value","s":0.6}},{{"n":"read_write_speed","s":0.8}},{{"n":"heat","s":-0.3}},{{"n":"ease_of_setup","s":0.8}},{{"n":"driver_support","s":0.9}}]}},
{{"i":3,"a":[{{"n":"wifi_range","s":0.9}},{{"n":"software_app","s":-0.7}},{{"n":"customer_support","s":-0.9}}]}}
]}}
"""

ASPECT = {"type": "object", "additionalProperties": False, "required": ["n", "s"],
          "properties": {"n": {"type": "string", "enum": list(ASPECTS)}, "s": {"type": "number"}}}

REVIEW = {"type": "object", "additionalProperties": False, "required": ["i", "a"],
          "properties": {"i": {"type": "integer"}, "a": {"type": "array", "items": ASPECT}}}

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reviews"],
          "properties": {"reviews": {"type": "array", "items": REVIEW}}}

def rows(chunk, message):
    text = next(b.text for b in message.content if b.type == "text")
    for r in json.loads(text)["reviews"]:
        review = chunk.iloc[r["i"] - 1]
        for a in r["a"]:
            yield review.user_id, review.parent_asin, a["n"], a["s"]

def frame(got):
    return pd.DataFrame(got, columns=["user_id", "parent_asin", "aspect", "sentiment"])

