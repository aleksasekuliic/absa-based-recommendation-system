import pathlib

import pandas as pd

from profiles import profile

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "out"

reviews = pd.read_parquet(OUT / "core_reviews.parquet")
aspects = pd.read_parquet(OUT / "aspects.parquet")

users, items = profile(reviews, aspects)

users.to_parquet(OUT / "user_profiles.parquet", index=False)
items.to_parquet(OUT / "item_profiles.parquet", index=False)
print(f"{users.user_id.nunique():,} users, {items.parent_asin.nunique():,} items")
print(users.sort_values("weight", ascending=False).head(10).to_string(index=False))
