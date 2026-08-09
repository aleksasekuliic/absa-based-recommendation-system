import json
import pathlib

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import hf_hub_download

TARGET_USERS = 900
ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ("user_id", "parent_asin", "rating", "title", "text", "timestamp")

load_dotenv(ROOT / ".env")

def kcore(edges, min_user, min_item):
    while True:
        before = len(edges)
        for column, k in (("user_id", min_user), ("parent_asin", min_item)):
            counts = edges[column].value_counts()
            edges = edges[edges[column].isin(counts[counts >= k].index)].copy()
            edges[column] = edges[column].cat.remove_unused_categories()
        if len(edges) == before:
            return edges

def show(label, edges):
    print(
        f"{label:<8}{len(edges):>10,} reviews  {edges['user_id'].nunique():>6,} users"
        f"  {edges['parent_asin'].nunique():>7,} items"
    )

path = hf_hub_download(
    "McAuley-Lab/Amazon-Reviews-2023",
    "benchmark/5core/rating_only/Electronics.csv",
    repo_type="dataset",
)

edges = pd.read_csv(path, usecols=["user_id", "parent_asin"], dtype="category")
edges = edges.drop_duplicates()
show("raw", edges)

edges = kcore(edges, 5, 10)
show("k-core", edges)

# Grow a connected subgraph outward from the busiest user, densest first
users = {edges["user_id"].value_counts().idxmax()}
while len(users) < TARGET_USERS:
    items = set(edges.loc[edges["user_id"].isin(users), "parent_asin"])
    for user in edges.loc[edges["parent_asin"].isin(items), "user_id"].value_counts().index:
        users.add(user)
        if len(users) >= TARGET_USERS:
            break

core = kcore(edges[edges["user_id"].isin(users)], 5, 12)
show("core", core)

core.to_parquet(ROOT / "data" / "out" / "core_edges.parquet", index=False)

reviews_path = ROOT / "data" / "out" / "core_reviews.parquet"

if reviews_path.exists():
    raise SystemExit(f"{reviews_path.name} already exists")

wanted = set(zip(core["user_id"].astype(str), core["parent_asin"].astype(str)))
rows = []

jsonl = hf_hub_download(
    "McAuley-Lab/Amazon-Reviews-2023",
    "raw/review_categories/Electronics.jsonl",
    repo_type="dataset",
)

with open(jsonl, "rb") as fh:
    for n, line in enumerate(fh, 1):
        row = json.loads(line)
        if (row["user_id"], row["parent_asin"]) in wanted:
            wanted.discard((row["user_id"], row["parent_asin"]))
            rows.append({field: row[field] for field in FIELDS})
            if not wanted:
                break
        if n % 1_000_000 == 0:
            print(f"{n:,} scanned, {len(rows):,} found, {len(wanted):,} left")

pd.DataFrame(rows).to_parquet(reviews_path, index=False)
print(f"{len(rows):,} of {len(core):,} reviews saved")