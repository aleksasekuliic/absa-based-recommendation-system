"""Extractor accuracy on SemEval-2014 Task 4, laptops - aspect term polarity (subtask 2).

This is the only evaluation in the project against human-annotated labels, so it is
what the published-benchmark claim rests on. 638 gold aspect terms from the official
test split; the model scores each term in its sentence exactly the way the production
extractor scores an aspect, and the score is mapped to the task's three classes.

What this does NOT measure: aspect term extraction (subtask 1). Our extractor emits
categories from a fixed taxonomy, not text spans, so the two are not comparable - the
detection number comes from the Amazon gold set instead.

    python 09_semeval.py cost
    python 09_semeval.py submit
    python 09_semeval.py fetch <batch_id>
"""
import json
import pathlib
import sys
import time

import pandas as pd

from extract import OUT, client

RAW = OUT.parents[0] / "raw"
MODEL = "claude-sonnet-5"  # the model that labelled the corpus; this measures that run
PER_REQUEST = 20
NEUTRAL = 0.15  # |score| below this is neutral - the one free parameter, stated openly

# The scoring rules are the production ones, worded identically. Only the target
# changes: a given term in one sentence, instead of aspects chosen from a taxonomy.
SYSTEM = """You score the sentiment a reviewer expresses about a specific aspect term
in a laptop review sentence, from -1.0 (strongly negative) to +1.0 (strongly positive).
Use 0.0 for genuinely neutral mentions.

RULES:
- Respect negation and concession. "Not bad at all" is positive. "Great sound, shame about
the fit" is positive about sound and negative about fit.
- Price is whether the price felt justified, not the star rating. "Expensive but worth
every penny" is positive.
- Score the reviewer's own experience. If they mention that others complained but they
had no trouble, score their experience, not the complaint.
- Score only the sentiment about the given term, not the sentence overall.

Return one object per numbered item, in order."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"],
          "properties": {"items": {"type": "array", "items": {
              "type": "object", "additionalProperties": False, "required": ["i", "s"],
              "properties": {"i": {"type": "integer"}, "s": {"type": "number"}}}}}}

def load():
    """The .seg format is three lines per record: sentence with $T$ for the term,
    then the term, then the polarity as 1 / 0 / -1."""
    lines = (RAW / "Laptops_Test_Gold.xml.seg").read_text(encoding="utf-8").splitlines()
    return pd.DataFrame([{"sentence": lines[i].replace("$T$", lines[i + 1]),
                          "term": lines[i + 1],
                          "gold": int(lines[i + 2])}
                         for i in range(0, len(lines), 3)])

gold = load()
chunks = [gold.iloc[i: i + PER_REQUEST] for i in range(0, len(gold), PER_REQUEST)]

requests = [{"custom_id": f"sem-{n}", "params": {
    "model": MODEL,
    "max_tokens": 2000,
    "thinking": {"type": "disabled"},  # as in the production run
    "system": [{"type": "text", "text": SYSTEM,
                "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
    "messages": [{"role": "user", "content": "\n".join(
        f'[{i}] term: "{r.term}" | sentence: {r.sentence}'
        for i, r in enumerate(chunk.itertuples(), 1))}],
    "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}},
}} for n, chunk in enumerate(chunks)]

def label(score):
    return 1 if score > NEUTRAL else -1 if score < -NEUTRAL else 0

mode = sys.argv[1]

if mode == "cost":
    IN_RATE, OUT_RATE = 2.0 / 2e6, 10.0 / 2e6  # Sonnet 5, batch halves both
    counted = sum(client.messages.count_tokens(
        model=MODEL, system=r["params"]["system"], messages=r["params"]["messages"]
    ).input_tokens for r in requests)
    out = len(gold) * 15  # ~15 output tokens per item
    print(f"{len(gold)} terms in {len(requests)} requests, {counted:,} input tokens")
    print(f"about ${counted * IN_RATE + out * OUT_RATE:.3f}")

elif mode == "submit":
    print(client.messages.batches.create(requests=requests).id)

elif mode == "fetch":
    while client.messages.batches.retrieve(sys.argv[2]).processing_status != "ended":
        time.sleep(30)
    scored = gold.assign(score=pd.NA)
    for res in client.messages.batches.results(sys.argv[2]):
        if res.result.type != "succeeded":
            print("failed:", res.custom_id, res.result.type)
            continue
        n = int(res.custom_id.split("-")[1])
        text = next(b.text for b in res.result.message.content if b.type == "text")
        for item in json.loads(text)["items"]:
            scored.loc[chunks[n].index[item["i"] - 1], "score"] = item["s"]

    # The raw score is kept so the neutral threshold can be varied afterwards
    # without re-running the batch.
    scored = scored.dropna(subset=["score"]).assign(predicted=lambda d: d.score.map(label))
    scored.to_parquet(OUT / "semeval.parquet", index=False)

    accuracy = (scored.predicted == scored.gold).mean()
    print(f"\nSemEval-2014 laptops, aspect term polarity: "
          f"accuracy {accuracy:.3f} on {len(scored)} terms")
    # Macro-F1 is the other number papers report, and it is the honest one here
    # because the classes are unbalanced (341 positive against 128 negative).
    f1s = []
    for cls in (1, 0, -1):
        tp = ((scored.predicted == cls) & (scored.gold == cls)).sum()
        p = tp / max((scored.predicted == cls).sum(), 1)
        r = tp / max((scored.gold == cls).sum(), 1)
        f1s.append(2 * p * r / max(p + r, 1e-9))
        print(f"  class {cls:>2}: P {p:.3f}  R {r:.3f}  F1 {f1s[-1]:.3f}")
    print(f"macro-F1 {sum(f1s) / 3:.3f}")
