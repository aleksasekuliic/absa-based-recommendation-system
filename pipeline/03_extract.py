import sys
import time

import pandas as pd

from extract import OUT, SCHEMA, SYSTEM, client, frame, rows

MODEL = "claude-sonnet-5"
PER_REQUEST = 20

reviews = pd.read_parquet(OUT / "core_reviews.parquet").reset_index(drop=True)
chunks = [reviews.iloc[i: i + PER_REQUEST] for i in range(0, len(reviews), PER_REQUEST)]

LONG = 4000
LONG_PER_REQUEST = 3
long_reviews = reviews[reviews.text.str.len() > LONG]
long_chunks = [long_reviews.iloc[i: i + LONG_PER_REQUEST]
               for i in range(0, len(long_reviews), LONG_PER_REQUEST)]

def request(n, chunk, max_tokens=4000, limit=LONG):
    return {"custom_id": f"chunk-{n}", "params": {
        "model": MODEL,
        "max_tokens": max_tokens,
        "thinking": {"type": "disabled"},
        "system": [{"type": "text", "text": SYSTEM,
                    "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
        "messages": [{"role": "user", "content": "\n".join(
            f"[{i}] {t[:limit]}" for i, t in enumerate(chunk["text"], 1))}],
        "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}},
    }}

requests = [request(n, c) for n, c in enumerate(chunks)]
long_requests = [request(n, c, max_tokens=8000, limit=None)
                 for n, c in enumerate(long_chunks)]

mode = sys.argv[1] if len(sys.argv) > 1 else "dry"

if mode == "dry":
    got = []
    for n, req in enumerate(requests[:5]):
        msg = client.messages.create(**req["params"])
        got += list(rows(chunks[n], msg))
        print(req["custom_id"], msg.usage)
    print(frame(got).head(25).to_string())
    print(f"{len(got)} aspects / 100 reviews")

elif mode == "submit":
    print(client.messages.batches.create(requests=requests).id)

elif mode == "fetch":
    while client.messages.batches.retrieve(sys.argv[2]).processing_status != "ended":
        time.sleep(60)
    got = []
    for res in client.messages.batches.results(sys.argv[2]):
        if res.result.type == "succeeded":
            got += list(rows(chunks[int(res.custom_id.split("-")[1])], res.result.message))
        else:
            print("failed:", res.custom_id, res.result.type)
    frame(got).to_parquet(OUT / "aspects.parquet", index=False)
    print(f"{len(got):,} aspects -> aspects.parquet")

elif mode == "long-submit":
    print(f"{len(long_reviews)} untruncated reviews in {len(long_requests)} requests")
    print(client.messages.batches.create(requests=long_requests).id)

elif mode == "long-fetch":
    while client.messages.batches.retrieve(sys.argv[2]).processing_status != "ended":
        time.sleep(60)
    got = []
    for res in client.messages.batches.results(sys.argv[2]):
        if res.result.type == "succeeded":
            got += list(rows(long_chunks[int(res.custom_id.split("-")[1])], res.result.message))
        else:
            print("failed:", res.custom_id, res.result.type)
    fresh = frame(got)
    old = pd.read_parquet(OUT / "aspects.parquet")
    pairs = set(map(tuple, fresh[["user_id", "parent_asin"]].drop_duplicates().values))
    keep = ~old.set_index(["user_id", "parent_asin"]).index.isin(pairs)
    merged = pd.concat([old[keep], fresh], ignore_index=True)
    merged.to_parquet(OUT / "aspects.parquet", index=False)
    print(f"{len(old) - keep.sum():,} truncated aspects replaced by {len(fresh):,} -> {len(merged):,} total")