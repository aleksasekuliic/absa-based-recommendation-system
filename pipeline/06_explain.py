import pathlib

import pandas as pd

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "out"
K = 10 # number of recommendations per user
REASONS = 2  # aspects named per explanation; more than two reads like a list, not a reason

scores = pd.read_parquet(OUT / "scores.parquet")
users = pd.read_parquet(OUT / "user_profiles.parquet")
items = pd.read_parquet(OUT / "item_profiles.parquet")
titles = pd.read_parquet(OUT / "items.parquet", columns=["parent_asin", "title"])

top = (scores.stack().rename("score").reset_index()
       .sort_values("score", ascending=False)
       .groupby("user_id").head(K))
top["rank"] = top.groupby("user_id").score.rank("first", ascending=False).astype(int)

matched = (top.merge(users[["user_id", "aspect", "mentions", "weight"]], on="user_id")
              .merge(items.rename(columns={"mentions": "item_mentions",
                                           "sentiment": "item_sentiment"}),
                     on=["parent_asin", "aspect"]))
matched["strength"] = matched.weight * matched.item_sentiment
matched = (matched[matched.item_sentiment > 0]
           .sort_values("strength", ascending=False)
           .groupby(["user_id", "parent_asin"]).head(REASONS))


def sentence(row):
    aspect = row.aspect.replace("_", " ")
    return (f"you value {aspect} (mentioned in {row.mentions} of your reviews) "
            f"and this scores {row.item_sentiment:+.2f} on it across "
            f"{row.item_mentions} review{'s' if row.item_mentions > 1 else ''}")


matched["clause"] = matched.apply(sentence, axis=1)
explanations = (matched.groupby(["user_id", "parent_asin"]).clause
                .apply(lambda c: "Recommended because " + " and ".join(c) + ".")
                .rename("explanation").reset_index())

recs = (top.merge(explanations, how="left", on=["user_id", "parent_asin"])
           .merge(titles, how="left", on="parent_asin")
           .sort_values(["user_id", "rank"]))
recs.to_parquet(OUT / "recommendations.parquet", index=False)

covered = recs.explanation.notna().mean()
print(f"{len(recs):,} recommendations for {recs.user_id.nunique():,} users, "
      f"{covered:.1%} with an explanation")
print(recs[recs.explanation.notna()].head(3)[["title", "explanation"]].to_string(index=False))