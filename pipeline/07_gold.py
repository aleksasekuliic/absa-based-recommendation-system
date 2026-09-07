import sys
import time

import pandas as pd

from extract import OUT, SCHEMA, SYSTEM, client, frame, rows

MODEL = "claude-opus-5"
PER_REQUEST = 10
SAMPLE = 200
SEED = 20260906

reviews = pd.read_parquet(OUT / "core_reviews.parquet")
gold_reviews = reviews.sample(SAMPLE, random_state=SEED)
chunks = [gold_reviews.iloc[i: i + PER_REQUEST] for i in range(0, SAMPLE, PER_REQUEST)]

requests = [{"custom_id": f"gold-{n}", "params": {
    "model": MODEL,
    "max_tokens": 16000,
    "system": [{"type": "text", "text": SYSTEM,
                "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
    "messages": [{"role": "user", "content": "\n".join(
        f"[{i}] {t}" for i, t in enumerate(chunk["text"], 1))}],
    "output_config": {"effort": "medium",
                      "format": {"type": "json_schema", "schema": SCHEMA}},
}} for n, chunk in enumerate(chunks)]

mode = sys.argv[1]

if mode == "cost":
    IN_RATE, OUT_RATE = 5.0 / 2e6, 25.0 / 2e6  # batch halves both list rates
    counted = sum(client.messages.count_tokens(
        model=MODEL, system=r["params"]["system"], messages=r["params"]["messages"]
    ).input_tokens for r in requests)
    guess_out = len(requests) * 4000
    print(f"{len(requests)} requests, {counted:,} input tokens")
    print(f"input ${counted * IN_RATE:.2f} + output <= ${guess_out * OUT_RATE:.2f} "
          f"= under ${counted * IN_RATE + guess_out * OUT_RATE:.2f}")

elif mode == "submit":
    print(client.messages.batches.create(requests=requests).id)

elif mode == "fetch":
    while client.messages.batches.retrieve(sys.argv[2]).processing_status != "ended":
        time.sleep(30)
    got = []
    for res in client.messages.batches.results(sys.argv[2]):
        if res.result.type == "succeeded":
            got += list(rows(chunks[int(res.custom_id.split("-")[1])], res.result.message))
        else:
            print("failed:", res.custom_id, res.result.type)
    frame(got).to_parquet(OUT / "gold.parquet", index=False)
    print(f"{len(got):,} gold aspects over {SAMPLE} reviews -> gold.parquet")

elif mode == "score":
    KEY = ["user_id", "parent_asin", "aspect"]
    gold = pd.read_parquet(OUT / "gold.parquet")
    sonnet = pd.read_parquet(OUT / "aspects.parquet").merge(
        gold_reviews[["user_id", "parent_asin"]], on=["user_id", "parent_asin"])

    both = gold.merge(sonnet, on=KEY, suffixes=("_gold", "_sonnet"))
    precision = len(both) / len(sonnet)
    recall = len(both) / len(gold)
    f1 = 2 * precision * recall / (precision + recall)
    print(f"aspect detection vs Opus 5 gold:  P {precision:.3f}  R {recall:.3f}  F1 {f1:.3f}")
    print(f"  {len(gold)} gold aspects, {len(sonnet)} Sonnet aspects, {len(both)} agreed")

    same_sign = ((both.sentiment_gold > 0) == (both.sentiment_sonnet > 0)).mean()
    print(f"sentiment: sign agreement {same_sign:.3f}, "
          f"correlation {both.sentiment_gold.corr(both.sentiment_sonnet):.3f}, "
          f"mean abs diff {(both.sentiment_gold - both.sentiment_sonnet).abs().mean():.3f}")

    disagreements = (gold.merge(sonnet, on=KEY, how="outer", indicator=True,
                                suffixes=("_gold", "_sonnet"))
                     .merge(gold_reviews[["user_id", "parent_asin", "text"]],
                            on=["user_id", "parent_asin"], how="left"))
    disagreements.to_csv(OUT / "gold_review.csv", index=False)
    print(f"{(disagreements._merge != 'both').sum()} disagreements -> gold_review.csv")