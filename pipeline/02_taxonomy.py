import collections
import pathlib
import re
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]

reviews = pd.read_parquet(ROOT / "data" / "out" / "core_reviews.parquet")
print(f"{len(reviews):,} reviews, {reviews['text'].str.len().sum() / 1e6:.1f}M characters")

STOP = ENGLISH_STOP_WORDS - {
    "system", "computer", "front", "back", "side", "top", "bottom",
    "full", "thin", "thick", "part", "detail", "call", "fill", "interest",
}

vectorizer = CountVectorizer(
    stop_words=list(STOP),
    ngram_range=(1, 2),
    token_pattern=r"(?u)\b[a-z]{3,}\b",
    binary=True,
    min_df=5,
    max_df=0.8,
)

X = vectorizer.fit_transform(reviews["text"])
terms = vectorizer.get_feature_names_out()
counts = X.sum(axis=0).A1

df = pd.DataFrame({"term": terms, "reviews": counts})

unigrams = df[~df["term"].str.contains(" ")].nlargest(200, "reviews")
bigrams = df[df["term"].str.contains(" ")].nlargest(200, "reviews")

top = pd.concat([unigrams, bigrams])

top.to_csv(ROOT / "data" / "out" / "aspect_terms.csv", index=False)

print(bigrams.head(60).to_string(index=False))