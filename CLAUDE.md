@AGENTS.md

# Project: Aspect-Based Sentiment Recommender (Diploma thesis)

**Систем препоруке техничких производа на основу аспектно оријентисане сентимент анализе рецензије корисника** — a recommender for technical products (fridges, microwaves, TVs, computers, phones) built on aspect-based sentiment analysis (ABSA) of user reviews.

This is a **final exam / diploma deliverable**. Evaluation rigor matters as much as the working system — the committee grades the methodology chapter, not the UI polish.

## Core thesis idea

Users are nodes in a mesh. Similarity between users is computed **not from ratings** but from *which product aspects they care about and how they judge them*.

ABSA extracts `(aspect, sentiment)` pairs from every review:

> "Great picture, but the remote is garbage and the app store is slow"
> → `picture_quality: +0.9`, `remote: -0.8`, `software: -0.7`

Aggregated per user, this yields:

- **Preference weights** — which aspects the user bothers to mention at all (someone writing about software speed in 8/10 reviews is a software-first buyer; someone who only mentions size and price is not).
- **Sentiment profile** — how harshly/leniently they judge each aspect.

User–user similarity = cosine over aspect-weight vectors. Two users can both rate a TV 4★ for opposite reasons; rating-based CF treats them as identical, this system does not. **That contrast is the headline result of the thesis and must be measured explicitly.**

### Why this is defensible as original work

The payoff is the **explanation**, which rating-based recommenders physically cannot produce:

> "Recommended because you consistently value **software responsiveness** (mentioned positively in 7 of your reviews). This model scores +0.82 on that aspect across 340 reviews. Users with a profile similar to yours said: […]"

Plus the product specs and the reviews of aspect-similar users. ABSA must be what *builds* the mesh — if it is decoration on top of ordinary collaborative filtering, the thesis does not hold together.

## Dataset

**Amazon Reviews 2023** — McAuley Lab, UCSD. HuggingFace: `McAuley-Lab/Amazon-Reviews-2023`.

- ~571M reviews, 33 categories. Use **Electronics**, **Appliances**, **Home_and_Kitchen**, **Cell_Phones_and_Accessories** — covers fridges → microwaves → computers → TVs.
- Item metadata has a `details` field with technical specs → feeds the "show them the specs" requirement, free.
- Long-form review text (ABSA needs sentences, not 5-word reviews).
- Stable user IDs across reviews → required to build per-user aspect profiles at all.

Caveats to plan for:

1. **Far too big.** Take one category; k-core filter to users with ≥5 reviews and items with ≥10 reviews, iterating until stable. Then sample a **connected subgraph of ~700–900 users totalling ~5,000 reviews** — that is what the budget buys (see below). Standard practice, expected by the committee.
2. **No aspect labels.** Amazon gives stars + text only. Producing the aspect labels is the real work of the thesis.

**SemEval-2014 Task 4** (laptops + restaurants) is the canonical labeled ABSA benchmark. There is no model being trained here — extraction is a prompted GPT-5.4 mini call — so SemEval is used to **report extractor accuracy against a published benchmark**, not for training. Run the extractor over the laptops split, report P/R/F1, then run it over Amazon.

## Known hard parts

| Problem | Handling |
|---|---|
| No aspect ground truth on Amazon | Report F1 on the SemEval laptops split; **additionally build a 200-review Amazon gold set** (GPT-5.6 Sol labels, hand-verified) as a domain test set. Do not skip — this is the question that will be asked. |
| Aspects differ per category ("compression" for fridges, "GPU" for laptops) | Per-category aspect taxonomy, curated or clustered from extracted terms. One aspect set does not fit all products. |
| Cold start (new user, no reviews) | Onboarding flow: user explicitly ranks aspects. Also goes in the limitations section. |
| Sparsity — most users review 1–2 items | k-core filtering handles it; state it as a limitation. |
| "Is it actually better?" | **The whole evaluation.** Leave-one-out split; report Recall@K / NDCG@K against baselines: popularity, rating-based user-user CF, matrix factorization (BPR/ALS), and the aspect-based version. If numbers are comparable *and* explanations are produced that baselines cannot, that is the win — say so explicitly. |

## Provider: OpenAI

**This project uses the OpenAI API.** Do not write Anthropic/Claude SDK code for it. The `claude-api` skill explicitly excludes work on other providers — skip it here.

## Budget: $5 hard ceiling

**Total API spend on this project must not exceed $5.** Do not run an extraction job without first computing its cost, and always dry-run on 100 reviews before the full batch.

### Allocation

| Item | Model | Cost |
|---|---|---|
| Bulk aspect extraction, ~15,000 reviews | GPT-5.4 mini (batch) | ~$2.70 |
| Gold-standard labels, 200 reviews (extractor accuracy eval) | GPT-5.6 Sol (batch) | ~$0.25 |
| Explanation showcase, ~60 examples for the demo | GPT-5.6 Sol | ~$0.60 |
| Dev iteration + retries buffer | — | ~$1.40 |
| Hosting, DB, compute | Neon/Supabase + Vercel free tiers | $0 |
| **Total** | | **~$4.95** |

Everything downstream — profiles, cosine similarity, top-N, Recall@K / NDCG@K, all baselines — is plain numpy. Zero marginal cost.

### The four settings that make this fit

Naive extraction on GPT-5.4 mini costs ~$1.50 per 1,000 reviews. Optimized it is **~$0.18 per 1,000**. The gap is:

1. **Batch API** — flat 50% off, 24h completion window. Extraction is not latency-sensitive; never pay list price for it.
2. **20 reviews per request** — amortizes the aspect-taxonomy prompt across 20 items instead of paying it 20 times.
3. **Prompt caching** — cached input bills at ~10%. On OpenAI this is **automatic**, with no `cache_control` parameter: put the taxonomy + few-shot block first, keep it byte-identical across requests, and clear the ~1,024-token minimum prefix. Verify via `cached_tokens` in the usage response — if it is 0, something in the prefix is varying.
4. **Minimum `reasoning_effort`** — GPT-5.x bills reasoning tokens as output. Aspect extraction is mechanical; reasoning buys nothing and can triple the bill. Confirm the exact parameter name for GPT-5.4 mini in current OpenAI docs before the full run.

Also use `response_format` with a `strict: true` json_schema — an unparseable response is a chunk paid for twice. Emit compact JSON (`{"i":3,"a":[["picture",0.9],["remote",-0.8]]}`), not verbose objects; output tokens dominate the cost.

### Order of operations — non-negotiable

**k-core filter first, extract second.** A random sample of Amazon Electronics is mostly one-review users; extracting it yields a mesh of isolated nodes and no evaluation. Filter to the dense core, take a connected subgraph, then spend the API budget only on those reviews.

At ~2,000 users / ~15,000 interactions the dataset is comfortably at **MovieLens-100k** scale (943 users / 1,682 items), which half the recommender-systems literature still evaluates on. Defensible. Randomly-sampled reviews with no user overlap are not.

### Explanations are templated, not generated

In-app explanations are **string interpolation over precomputed aspect weights** — free, and they read well. Use the LLM only for the ~60 showcase examples and for an on-demand "explain in more detail" action during the defense. Generating an explanation per recommendation card is the single fastest way to blow the budget.

## Model rates (reference)

Per million tokens. Batch API halves both columns; cached input bills at ~10%. **Verify against [openai.com/api/pricing](https://openai.com/api/pricing) before committing a run** — these came from a third-party aggregator (synced 2026-07-22), not OpenAI directly.

| Model | Input | Output | Cost per 1k reviews (optimized) |
|---|---|---|---|
| GPT-5.6 Sol | $5.00 | $30.00 | $1.18 |
| GPT-5.6 Terra | $2.50 | $15.00 | $0.59 |
| **GPT-5.4 mini** | **$0.75** | **$4.50** | **$0.18** |
| GPT-5 mini | $0.25 | $2.00 | $0.072 |
| GPT-5.4 nano | $0.20 | $1.25 | $0.049 |

**Why GPT-5.4 mini for the bulk:** ABSA extraction is a well-specified mechanical task; the flagship tier's advantage (long-horizon reasoning, ambiguity) is not consumed by it. Spend the difference on corpus size — that directly improves mesh density and the credibility of the evaluation.

**Why not go cheaper:** below the mini tier, models start dropping implicit aspects and mis-signing negations ("not bad" → negative). Dropping to nano saves ~$2 and risks the core measurement.

**Why Sol for gold labels:** quality is load-bearing there and volume is tiny. Using two models is also a real experimental design — bulk on GPT-5.4 mini, gold labels on GPT-5.6 Sol, inter-annotator agreement between the two.

## Scope decision: A-with-the-look-of-B

- **A. Offline-first** — Python pipeline (extraction → profiles → recommender → evaluation metrics), precomputed results served by the Next.js app. Strong evaluation chapter; UI is a demo.
- **B. Live system** — real accounts, live reviews, mesh recomputes. Better demo, much weaker evaluation (no real users to measure).

**Chosen: A, with a UI that looks like B.** Seed the app with real Amazon users as the mesh; the examiner logs in *as* one of them and sees recommendations with explanations. Real data, real metrics, a demo that feels live.

# Skills are mandatory

This project ships skills in `.claude/skills/`. Using them is not optional — when a task matches a skill's description, invoke it with the Skill tool **before** writing code or editing files. Do not reimplement from memory what a skill covers.

| Skill | Invoke it whenever… |
| --- | --- |
| `frontend-design` | Building new UI or reshaping existing UI — layout, typography, color, visual direction. |
| `ponytail` | Any non-trivial implementation task, to keep the solution minimal (YAGNI, stdlib/platform first, fewest lines). |
| `improve-codebase-architecture` | The user explicitly asks for an architecture review or refactor pass (user-invoked only). |

Rules:
- Check the skill list first on every task; if one matches, load it before acting.
- More than one may apply — e.g. a new UI feature uses `frontend-design` for the look and `ponytail` for the implementation.
- Also use the globally installed skills the same way (e.g. `dataviz` before any chart, `run` to launch the app). **Do not invoke `claude-api`** — this project is on OpenAI, and that skill excludes non-Anthropic providers by design.
- If you skip a matching skill, say so explicitly and why.
