import pandas as pd


def profile(reviews, aspects):
    per_review = (aspects.groupby(["user_id", "parent_asin", "aspect"], as_index=False)
                  .sentiment.mean())

    reviews_per_user = reviews.groupby("user_id").size()

    users = per_review.groupby(["user_id", "aspect"]).agg(
        mentions=("sentiment", "size"), sentiment=("sentiment", "mean")).reset_index()
    users["weight"] = users.mentions / users.user_id.map(reviews_per_user)

    items = per_review.groupby(["parent_asin", "aspect"]).agg(
        mentions=("sentiment", "size"), sentiment=("sentiment", "mean")).reset_index()

    assert users.weight.le(1.0).all(), "weight exceeds 1.0: mentions/reviews mismatch"
    assert users.sentiment.between(-1, 1).all(), "sentiment outside [-1, 1]"
    return users, items