import ast
import json
import pathlib

import pandas as pd

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "out"
APP = pathlib.Path(__file__).resolve().parents[1] / "app" / "data"
PASSWORD = "ace-demo"  # one shared demo password; there are no real accounts to protect

reviews = pd.read_parquet(OUT / "core_reviews.parquet")
profiles = pd.read_parquet(OUT / "user_profiles.parquet")
item_profiles = pd.read_parquet(OUT / "item_profiles.parquet")
scores = pd.read_parquet(OUT / "scores.parquet")

handle = {user: f"reviewer{i}@ace.demo" for i, user in enumerate(sorted(reviews.user_id.unique()))}

items = pd.read_parquet(
    OUT / "items.parquet",
    columns=["parent_asin", "title", "store", "price", "details", "average_rating", "rating_number", "images"],
)
items = items[items.parent_asin.isin(scores.columns)].drop_duplicates("parent_asin").set_index("parent_asin")


def first_image(blob: str) -> str | None:
    try:
        shots = ast.literal_eval(blob)
    except (ValueError, SyntaxError):
        return None
    for shot in shots:
        for size in ("hi_res", "large", "thumb"):
            if shot.get(size):
                return shot[size]
    return None


def specs(blob: str) -> dict[str, str]:
    try:
        detail = ast.literal_eval(blob)
    except (ValueError, SyntaxError):
        return {}
    return {k: str(v) for k, v in detail.items() if isinstance(v, (str, int, float))}


def aspects_of(frame: pd.DataFrame, key: str, columns: list[str]) -> dict[str, list[dict]]:
    ordered = frame.sort_values(columns[-1], ascending=False)
    return {name: group[["aspect", *columns]].to_dict("records") for name, group in ordered.groupby(key)}


user_aspects = aspects_of(profiles, "user_id", ["mentions", "sentiment", "weight"])
item_aspects = aspects_of(item_profiles, "parent_asin", ["mentions", "sentiment"])

users = {
    handle[user]: {
        "id": user,
        "handle": handle[user],
        "reviews": int(count),
        "aspects": user_aspects.get(user, []),
    }
    for user, count in reviews.groupby("user_id").size().items()
}

order = list(scores.columns)
catalog = []
for asin in order:
    meta = items.loc[asin] if asin in items.index else None
    catalog.append({
        "asin": asin,
        "title": None if meta is None else meta.title,
        "store": None if meta is None else meta.store,
        "price": None if meta is None else meta.price,
        "rating": None if meta is None else meta.average_rating,
        "ratingCount": None if meta is None else meta.rating_number,
        "image": None if meta is None else first_image(meta.images),
        "specs": {} if meta is None else specs(meta.details),
        "aspects": item_aspects.get(asin, []),
    })

matrix = {
    user: [None if pd.isna(v) else round(float(v), 4) for v in row]
    for user, row in zip(scores.index, scores.to_numpy())
}

own_reviews = {
    user: group.sort_values("timestamp", ascending=False)[
        ["parent_asin", "rating", "title", "text", "timestamp"]
    ].to_dict("records")
    for user, group in reviews.groupby("user_id")
}

APP.mkdir(parents=True, exist_ok=True)
for name, payload in [
    ("users", users),
    ("catalog", catalog),
    ("scores", matrix),
    ("reviews", own_reviews),
]:
    path = APP / f"{name}.json"
    path.write_text(
        json.dumps(payload, ensure_ascii=False, default=lambda v: None if pd.isna(v) else str(v)),
        encoding="utf-8",
    )
    print(f"{path.name:<18} {len(payload):>6} entries  {path.stat().st_size / 1e6:.1f} MB")

print(f"password for every account: {PASSWORD}")
