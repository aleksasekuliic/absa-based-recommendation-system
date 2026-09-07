import pathlib

import numpy as np
import pandas as pd

from profiles import profile

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "out"
K = 10

reviews = pd.read_parquet(OUT / "core_reviews.parquet")
aspects = pd.read_parquet(OUT / "aspects.parquet")

last = reviews.sort_values("timestamp").groupby("user_id").tail(1)
test = last.set_index("user_id").parent_asin
train = reviews.drop(last.index)
train_aspects = aspects.merge(train[["user_id", "parent_asin"]], how="inner")

users, _ = profile(train, train_aspects)

W = users.pivot(index="user_id", columns="aspect", values="weight").fillna(0.0)

idf = np.log(len(W) / (W > 0).sum())
W = W * idf

norm = np.linalg.norm(W, axis=1, keepdims=True)
X = W.to_numpy() / np.where(norm == 0, 1, norm)
sim = X @ X.T
np.fill_diagonal(sim, 0.0)  # a user is not their own neighbour

seen = (train.assign(one=1.0)
        .pivot_table(index="user_id", columns="parent_asin", values="one", aggfunc="max")
        .reindex(W.index).fillna(0.0))

scores = pd.DataFrame(sim @ seen.to_numpy(), index=W.index, columns=seen.columns)
scores = scores.mask(seen > 0)

popularity = seen.sum().sort_values(ascending=False)

ratings = (train.pivot_table(index="user_id", columns="parent_asin", values="rating", aggfunc="mean")
           .reindex(W.index).reindex(columns=seen.columns).fillna(0.0))
R = ratings.to_numpy()
rnorm = np.linalg.norm(R, axis=1, keepdims=True)
Rn = R / np.where(rnorm == 0, 1, rnorm)
rating_sim = Rn @ Rn.T
np.fill_diagonal(rating_sim, 0.0)
rating_scores = pd.DataFrame(rating_sim @ R, index=W.index, columns=seen.columns).mask(seen > 0)

RANK = 32
U, S, Vt = np.linalg.svd(seen.to_numpy(), full_matrices=False)
mf_scores = pd.DataFrame((U[:, :RANK] * S[:RANK]) @ Vt[:RANK],
                         index=W.index, columns=seen.columns).mask(seen > 0)

pairs = np.triu_indices_from(sim, k=1)
contrast = np.corrcoef(sim[pairs], rating_sim[pairs])[0, 1]

def evaluate(rank_items, name):
    hits, gains = [], []
    for user in W.index:
        top = list(rank_items(user)[:K])
        target = test[user]
        hit = target in top
        hits.append(hit)
        gains.append(1 / np.log2(top.index(target) + 2) if hit else 0.0)
    print(f"{name:<12} Recall@{K} {np.mean(hits):.4f}   NDCG@{K} {np.mean(gains):.4f}")

def by_popularity(user):
    return popularity[seen.loc[user] == 0].index

def by_aspect(user):
    return scores.loc[user].sort_values(ascending=False).index

def by_rating_cf(user):
    return rating_scores.loc[user].sort_values(ascending=False).index

def by_mf(user):
    return mf_scores.loc[user].sort_values(ascending=False).index

print(f"{len(W)} users, {seen.shape[1]} train items, {test.nunique()} held-out items")
evaluate(by_popularity, "popularity")
evaluate(by_rating_cf, "rating-cf")
evaluate(by_mf, f"svd-{RANK}")
evaluate(by_aspect, "aspect-cosine")
print()
print(f"aspect-sim vs rating-sim correlation over user pairs: {contrast:+.4f}")
scores.to_parquet(OUT / "scores.parquet")