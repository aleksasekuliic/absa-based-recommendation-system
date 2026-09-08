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

1. **Far too big.** Take one category; k-core filter to users with ≥5 reviews and items with ≥10 reviews, iterating until stable, then keep a connected subgraph. **Actual core: 11,809 reviews** (`data/out/core_reviews.parquet`), against 214,743 items with metadata. Standard practice, expected by the committee.
2. **No aspect labels.** Amazon gives stars + text only. Producing the aspect labels is the real work of the thesis.

**SemEval-2014 Task 4** (laptops + restaurants) is the canonical labeled ABSA benchmark. There is no model being trained here — extraction is a prompted Sonnet 5 call — so SemEval is used to **report extractor accuracy against a published benchmark**, not for training. Run the extractor over the laptops split, report P/R/F1, then run it over Amazon.

## Known hard parts

| Problem | Handling |
|---|---|
| No aspect ground truth on Amazon | Report F1 on the SemEval laptops split; **additionally build a 200-review Amazon gold set** (Opus 5 labels, hand-verified) as a domain test set. Do not skip — this is the question that will be asked. |
| Aspects differ per category ("compression" for fridges, "GPU" for laptops) | Per-category aspect taxonomy, curated or clustered from extracted terms. One aspect set does not fit all products. |
| Cold start (new user, no reviews) | Onboarding flow: user explicitly ranks aspects. Also goes in the limitations section. |
| Sparsity — most users review 1–2 items | k-core filtering handles it; state it as a limitation. |
| "Is it actually better?" | **The whole evaluation.** Leave-one-out split; report Recall@K / NDCG@K against baselines: popularity, rating-based user-user CF, matrix factorization (BPR/ALS), and the aspect-based version. If numbers are comparable *and* explanations are produced that baselines cannot, that is the win — say so explicitly. |

## Provider: Anthropic

**This project uses the Anthropic API** (migrated from OpenAI on 2026-09-03). The key is `CLAUDE_API_KEY` in `.env` — not the SDK's default `ANTHROPIC_API_KEY`, so pass it explicitly to the client. **Invoke the `claude-api` skill** before writing or changing any API-calling code; do not write request shapes from memory, the API has drifted.

Three things that differ from the OpenAI code this replaced, all of which cost money to get wrong:

- **Caching is not automatic.** It needs an explicit `cache_control: {"type": "ephemeral", "ttl": "1h"}` breakpoint on the taxonomy block. The 1h TTL matters for batches — the 5-minute default expires mid-run and re-writes the prefix repeatedly.
- **Thinking is on by default** on Sonnet 5 and Opus 5, and reasoning bills as output. Extraction is mechanical, so set `thinking: {"type": "disabled"}` explicitly. Leaving it on multiplies the bill.
- **Structured output is `output_config={"format": {"type": "json_schema", ...}}`** — not `response_format`. The aspect `enum` in the schema is what stops the model inventing aspect names.

## Budget: $15 hard ceiling

**Total API spend on this project must not exceed $15.** Do not run an extraction job without first computing its cost, and always dry-run on 100 reviews before the full batch. *(Raised from $5 on 2026-09-03: that figure was set against OpenAI mini-tier pricing, and Sonnet 5 on the full corpus does not fit inside it.)*

### Allocation

| Item | Model | Cost |
|---|---|---|
| Bulk aspect extraction, 11,809 reviews | Sonnet 5 (batch) | ~$7.20 |
| Gold-standard labels, 200 reviews (extractor accuracy eval) | Opus 5 (batch) | ~$0.30 |
| Explanation showcase, ~60 examples for the demo | Opus 5 | ~$0.60 |
| Dry runs, dev iteration, retries buffer | — | ~$1.50 |
| Hosting, DB, compute | Neon/Supabase + Vercel free tiers | $0 |
| **Total** | | **~$9.60** |

Everything downstream — profiles, cosine similarity, top-N, Recall@K / NDCG@K, all baselines — is plain numpy. Zero marginal cost.

### Measured, not estimated

From the 100-review dry run on 2026-09-03 — **use these numbers, not guesses**, when pricing any future run:

- **4.0 aspects per review.** This, not review count, is what prices a run.
- **~1,558 output tokens per 20-review chunk**, against ~4,100 uncached input.
- **Output is ~64% of the bill.** Any cost optimisation that does not reduce output tokens is rounding error.
- Cached prefix is 2,219 tokens and caches correctly — comfortably above the model minimum.

The first cost estimate for this run was 20% low because it assumed 2–3 aspects per review. That is the entire argument for dry-running before a batch.

### The four settings that make this fit

1. **Batch API** — flat 50% off, 24h window (usually under 1h). Extraction is not latency-sensitive; never pay list price for it.
2. **20 reviews per request** — amortizes the aspect-taxonomy prompt across 20 items instead of paying it 20 times.
3. **Prompt caching** — cache reads bill at 10% of input. Put the taxonomy + few-shot block first, keep it byte-identical, mark it with `cache_control`. Verify via `usage.cache_read_input_tokens` — if it is 0 on the second request, something in the prefix is varying.
4. **Thinking disabled** — see the provider section. Confirm `output_tokens_details.thinking_tokens` is 0 in the dry run.

Also emit compact JSON — output tokens dominate. `{"i":3,"a":[{"n":"picture_quality","s":0.9}]}` is the current shape; a tuple form (`["picture_quality",0.9]`) would cut ~15% more if a future run needs it.

### Order of operations — non-negotiable

**k-core filter first, extract second.** A random sample of Amazon Electronics is mostly one-review users; extracting it yields a mesh of isolated nodes and no evaluation. Filter to the dense core, take a connected subgraph, then spend the API budget only on those reviews.

At ~11,800 interactions the dataset is comfortably at **MovieLens-100k** scale (943 users / 1,682 items), which half the recommender-systems literature still evaluates on. Defensible. Randomly-sampled reviews with no user overlap are not.

### Explanations are templated, not generated

In-app explanations are **string interpolation over precomputed aspect weights** — free, and they read well. Use the LLM only for the ~60 showcase examples and for an on-demand "explain in more detail" action during the defense. Generating an explanation per recommendation card is the single fastest way to blow the budget.

## Model rates (reference)

Per million tokens, list price. Batch halves both columns; cache reads bill at 10% of input, cache writes at 125%. The last column uses the **measured** density above (4.0 aspects/review), batched.

| Model | Input | Output | Cost per 1k reviews |
|---|---|---|---|
| Opus 5 | $5.00 | $25.00 | $1.52 |
| **Sonnet 5** | **$2.00** | **$10.00** | **$0.61** |
| Haiku 4.5 | $1.00 | $5.00 | $0.30 |

**Why Sonnet 5 for the bulk:** ABSA extraction is a well-specified mechanical task; the flagship tier's advantage (long-horizon reasoning, ambiguity) is not consumed by it. Opus 5 would cost ~$18 on this corpus — over the whole ceiling on its own.

**Why not Haiku:** it saves ~$3.6 and risks the core measurement. Below the Sonnet tier, models start dropping implicit aspects and mis-signing negations ("not bad" → negative). The dry run showed Sonnet catching exactly those implicit cases.

**Why Opus for gold labels:** quality is load-bearing there and volume is tiny. Using two models is also a real experimental design — bulk on Sonnet 5, gold labels on Opus 5, inter-annotator agreement between the two.

## Scope decision: A-with-the-look-of-B

- **A. Offline-first** — Python pipeline (extraction → profiles → recommender → evaluation metrics), precomputed results served by the Next.js app. Strong evaluation chapter; UI is a demo.
- **B. Live system** — real accounts, live reviews, mesh recomputes. Better demo, much weaker evaluation (no real users to measure).

**Chosen: A, with a UI that looks like B.** Seed the app with real Amazon users as the mesh; the examiner logs in *as* one of them and sees recommendations with explanations. Real data, real metrics, a demo that feels live.

# How to write code here

**Occam's razor: the correct solution is the simplest one.** If two solutions produce the same result, the shorter one is not merely acceptable, it is the right answer. Complexity has to earn its place by solving a problem that actually exists.

**Write for a human reader.** This code is a thesis artifact — it will be read by an examiner and by you in six months, and it will be read far more often than it is run. Optimise for the reader, not for the compiler and not for line count.

- Name things what they are. `aspects_per_user` over `apu`, `chunk` over `c`.
- A short comment explaining *why* beats a clever line that needs explaining. Comment the reasoning, never the syntax.
- Flat over nested. A loop with an early `continue` reads better than three levels of `if`.
- Boring and obvious beats clever. Clever is what someone decodes at 3am the night before a defense.

**Prefer ready over complete.** A working script today is worth more than a well-architected one next week. Ship the thing that runs, then improve it if it turns out to need improving.

- No abstraction until there are two real callers. No config for a value that has never changed. No interface with one implementation.
- No scaffolding "for later" — later can scaffold for itself.
- Deletion over addition. The best fix usually removes lines.
- YAGNI applies to tests too: leave one runnable check behind for real logic, not a suite per function.

**Where simplicity does not apply:** anything that silently corrupts the measurement. The aspect schema `enum`, the review-index mapping in `rows()`, the k-core filter, and the evaluation metrics are load-bearing — a wrong number there is undetectable and invalidates the thesis. Be explicit and defensive in those places, and simple everywhere else.

**Do not truncate or silently drop data** to make code simpler. If reviews do not fit, say so and discuss the options — a quiet `[:4000]` that loses the end of long reviews is a methodology hole the committee will find.

# Skills are mandatory

This project ships skills in `.claude/skills/`. Using them is not optional — when a task matches a skill's description, invoke it with the Skill tool **before** writing code or editing files. Do not reimplement from memory what a skill covers.

| Skill | Invoke it whenever… |
| --- | --- |
| `claude-api` | Touching any Anthropic API call — models, pricing, batching, caching, structured outputs. The project is on Anthropic now, so this skill applies. |
| `frontend-design` | Building new UI or reshaping existing UI — layout, typography, color, visual direction. |
| `ponytail` | Any non-trivial implementation task, to keep the solution minimal (YAGNI, stdlib/platform first, fewest lines). |
| `improve-codebase-architecture` | The user explicitly asks for an architecture review or refactor pass (user-invoked only). |

Rules:
- Check the skill list first on every task; if one matches, load it before acting.
- More than one may apply — e.g. a new UI feature uses `frontend-design` for the look and `ponytail` for the implementation.
- Also use the globally installed skills the same way (e.g. `dataviz` before any chart, `run` to launch the app).
- If you skip a matching skill, say so explicitly and why.

# UI rule: sharp edges

**No pill shapes anywhere.** Buttons, inputs, tags, badges and cards all have
square corners — no `rounded-full`, and no large corner radii standing in for it.
The spade mark is the only curved thing on the page; keeping everything else
sharp is what makes it read as the signature.
