import json
import pathlib
import re

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import hf_hub_download

TARGET_USERS = 900
ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = "McAuley-Lab/Amazon-Reviews-2023"
FIELDS = ("user_id", "parent_asin", "rating", "title", "text", "timestamp")

META = (
    "parent_asin", "main_category", "title", "store", "categories", "price",
    "details", "features", "average_rating", "rating_number", "images",
)

NESTED = {"categories", "details", "features", "images"}

DROP = re.compile(
    r"cable|adapter|accessor|charger|batter|protector|mount|connector|converter|"
    r"cord|case|bag|sleeve|stand|strap|warrant|repair|replacement|cleaning|supplies",
    re.I,
)

load_dotenv(ROOT / ".env")

def kcore(edges, min_user, min_item):
    while True:
        prev_len = len(edges)
        for col, k in (("user_id", min_user), ("parent_asin", min_item)):
            counts = edges[col].value_counts()
            edges = edges[edges[col].isin(counts[counts >= k].index)].copy()
            edges[col] = edges[col].cat.remove_unused_categories()
        if len(edges) == prev_len:
            return edges

def show(label, edges):
    print(f"{label:<8}{len(edges):>10,} reviews  {edges['user_id'].nunique():>6,} users" 
          f"  {edges['parent_asin'].nunique():>7,} items")

path = hf_hub_download(REPO, "benchmark/5core/rating_only/Electronics.csv", repo_type="dataset")
edges = pd.read_csv(path, usecols=["user_id", "parent_asin"], dtype="category")
edges = edges.drop_duplicates()
show("raw", edges)

edges = kcore(edges, 5, 10)
show("k-core", edges)

items_path = ROOT / "data" / "out" / "items.parquet"

if not items_path.exists():
    meta_file = hf_hub_download(REPO, "raw/meta_categories/meta_Electronics.jsonl", repo_type="dataset")
    keep_asins = set(edges["parent_asin"].cat.categories)
    collected = []
    with open(meta_file, "rb") as f:
        for n, line in enumerate(f, 1):
            obj = json.loads(line)
            if obj["parent_asin"] in keep_asins:
                collected.append({
                    field: json.dumps(obj.get(field)) if field in NESTED else obj.get(field)
                    for field in META
                })
            if n % 500_000 == 0:
                print(f"{n:,} meta scanned, {len(collected):,} of {len(keep_asins):,} matched")
    pd.DataFrame(collected).astype({"price": "string"}).to_parquet(items_path, index=False)

items = pd.read_parquet(items_path)
items["leaf"] = items["categories"].map(lambda c: (json.loads(c) or [""])[-1])
valid_products = set(
    items.loc[~items["leaf"].str.contains(DROP) & items["leaf"].ne(""), "parent_asin"]
)

edges = edges[edges["parent_asin"].isin(valid_products)].copy()
edges["parent_asin"] = edges["parent_asin"].cat.remove_unused_categories()
edges = kcore(edges, 5, 10)
show("products", edges)

users = {edges["user_id"].value_counts().idxmax()}
while len(users) < TARGET_USERS:
    associated_items = set(edges.loc[edges["user_id"].isin(users), "parent_asin"])
    overlaps = edges.loc[edges["parent_asin"].isin(associated_items), "user_id"].value_counts()
    overlaps = overlaps[overlaps > 0]
    new_users = [u for u in overlaps.index if u not in users]
    if not new_users:
        break
    adding = new_users[: min(len(users), TARGET_USERS - len(users))]
    users.update(adding)
    print(f"  grown to {len(users):,} users")

core = kcore(edges[edges["user_id"].isin(users)], 5, 12)
show("core", core)

core.to_parquet(ROOT / "data" / "out" / "core_edges.parquet", index=False)

reviews_path = ROOT / "data" / "out" / "core_reviews.parquet"

if reviews_path.exists():
    raise SystemExit(f"{reviews_path.name} already exists")

wanted = set(zip(core["user_id"].astype(str), core["parent_asin"].astype(str)))
found_rows = []

jsonl_file = hf_hub_download(REPO, "raw/review_categories/Electronics.jsonl", repo_type="dataset")

with open(jsonl_file, "rb") as f:
    for n, line in enumerate(f, 1):
        r = json.loads(line)
        if (r["user_id"], r["parent_asin"]) in wanted:
            wanted.discard((r["user_id"], r["parent_asin"]))
            found_rows.append({field: r[field] for field in FIELDS})
            if not wanted:
                break
        if n % 1_000_000 == 0:
            print(f"{n:,} scanned, {len(found_rows):,} found, {len(wanted):,} left")

pd.DataFrame(found_rows).to_parquet(reviews_path, index=False)
print(f"{len(found_rows):,} of {len(core):,} reviews saved")