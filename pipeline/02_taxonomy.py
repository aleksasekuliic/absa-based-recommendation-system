import collections
import pathlib
import re
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]

reviews = pd.read_parquet(ROOT / "data" / "out" / "core_reviews.parquet")
print(f"{len(reviews):,} reviews, {reviews['text'].str.len().sum() / 1e6:.1f}M characters")

STOP = ENGLISH_STOP_WORDS - {
    "system", "computer", "front", "back", "side", "top", "bottom",
    "full", "thin", "thick", "part", "detail", "call", "fill", "interest",
}

unigrams, bigrams = collections.Counter(), collections.Counter()
for text in reviews["text"].str.lower():
    words = [w for w in re.findall(r"[a-z]+", text) if len(w) > 2 and w not in STOP]
    unigrams.update(set(words))
    bigrams.update(set(zip(words, words[1:])))

top = pd.DataFrame(
    [(term, count) for term, count in unigrams.most_common(200)]
    + [(" ".join(term), count) for term, count in bigrams.most_common(200)],
    columns=("term", "reviews"),
)

top.to_csv(ROOT / "data" / "out" / "aspect_terms.csv", index=False)
print(pd.DataFrame(bigrams.most_common(60), columns=["bigram", "reviews"]).to_string(index=False))