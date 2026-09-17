# fanpulse — design

## What it does

Classifies every comment in a live football match thread and plots what the
crowd was feeling against what was happening on the pitch.

The headline: **N comments × 7 categories, in T seconds, for $X.**

## Why Jev rather than an LLM

Three properties, all of which the pipeline depends on:

- **The answer space is closed.** A Choice returns one of the seven categories
  we supplied and nothing else. No parsing, no schema validation, no retry
  loop for malformed output.
- **Questions in a request run in parallel.** One request carries 100 comments
  as shared state and 100 questions about them. Latency is roughly that of a
  single question.
- **The probabilities are the signal.** `probabilities["panic"]` is a
  continuous 0–1 reading per comment, so the panic curve falls out of the
  classification without a second question.

## Shape of the pipeline

```
fetch     reddit thread   ->  data/raw/<id>.json    slow, rate-limited, cached
classify  cached json     ->  data/out/<id>.json    fast — this is what we time
report    classified json ->  timeline + headline
```

Fetch and classify are separate commands with a file between them, for two
reasons. Reddit is the slow part and is not what the demo is about. And
caching means question wording can be re-tried for a fraction of a cent
without touching Reddit again.

## The request

One batch of comments becomes one request:

```python
state = {
  "context":  "Live comments posted by football fans ...",
  "comments": [{"id": 0, "text": "..."}, ...]       # 100 of them
}
questions = {
  "c0": Choice(instructions="What is the dominant reaction expressed in "
                            "`comments[0].text`?", criteria=CATEGORIES),
  ...                                                 # one per comment
}
```

Question ids are positional (`c0`, `c1`, ...) and map back to comments by
index. `records_from` drops a comment whose answer is missing rather than
shifting the rest — a silent off-by-one here would corrupt the whole timeline.

### Categories

`euphoria`, `panic`, `ref_blame`, `tactical`, `abuse`, `joke`, `other`.

`other` exists so off-topic chatter is not forced into a category it does not
belong in. Without a no-match outcome the model has to mislabel.

### Batch size

100 comments per request, configurable. State and questions share a token
budget of roughly 32k. Comment bodies are truncated to 400 characters so a
handful of essays cannot crowd out the rest of the batch.

## The timeline

Comment timestamps are mapped to match minutes against kickoff, then grouped
into fixed windows. Each bucket exposes two readings:

- **`share(category)`** — fraction of comments given that label. Blunt.
- **`mean_probability(category)`** — average probability across the window.
  Smoother, because it keeps the model's uncertainty instead of collapsing
  every comment to its top label.

Both are kept because they disagree in the interesting places.

### Self-validating alignment

Kickoff is configured, not derived, so it can be wrong. The data checks it:
there will be a large comment spike at each goal. If the spike lands where the
goals were, the alignment is right. If it is five minutes out, so is kickoff.

## Data access

Reddit's unauthenticated JSON API is closed (403 on every variant, including
`old.reddit.com` and browser user-agents). The app-only `client_credentials`
grant is also refused for this app — the app was created as a **web app**, and
the current registration flow no longer offers the **script** type.

What works is the **authorization-code** flow: the user authorises once, and
the resulting refresh token is exchanged for access tokens indefinitely.
`REDDIT_REFRESH_TOKEN` in `.env` is that token.

Comment trees are walked via `/api/morechildren`, 100 ids per call, ~100
comments/sec. A 20k-comment thread takes about four minutes.

**`limit_children` must be the string `"false"`.** Passing a Python `False`
urlencodes to `"False"`, which Reddit does not read as false; the fetch then
crawls and never finishes.

## Known gaps

- No visual yet. The terminal report is deliberately rough; the real chart
  should be designed once the curves are known to be right.
- Only one match. Nothing validates that the categories generalise.
- `mean_probability` vs `share` has not been compared on real data.
- No comparison against SofaScore's momentum bar, which is the eventual point.

## First run — results

Real Madrid vs Manchester City, 4 May 2022 (`uid7i7`).

| | |
|---|---|
| Comments fetched | 20,114 of 20,885 (the rest are deleted) |
| Fetch time | 226s, 213 calls |
| Comments classified | 19,659 |
| Classification time | **21.2s** |
| Input tokens | 4,425,274 |
| Cost | **$0.186** |
| Throughput | 929 comments/sec |

### What the curve found

Wall-clock minutes since kickoff (half-time not subtracted, so football's
90th minute is near wall-clock 107):

- **wall 30–35** — ref_blame 0.46. A first-half refereeing flashpoint.
- **wall 89–90** — ref_blame and abuse spike with no goal: *"What a shit call"*,
  *"Referee doesnt know how to referee."*
- **wall 107–108** — euphoria 0.61, volume peaks at 500/minute. Rodrygo:
  *"SICK GOAL RODRYGO"*, *"RODRYGOOOOOOOOOOOOO"*.
- **wall 121–123** — the win: *"THEY FUCKING DID IT HOLY SHIT"*.

The alignment self-validated: euphoria peaks one minute after the goals,
which is how long people take to type.

### Composition of the thread

| joke | tactical | euphoria | ref_blame | other | abuse | panic |
|---|---|---|---|---|---|---|
| 23.5% | 18.4% | 15.9% | 13.8% | 12.8% | 12.6% | **3.0%** |

**Panic barely exists.** The working assumption was that panic and euphoria
would be the two opposing curves; in fact fans joke and blame the referee far
more than they despair. `panic` is probably too narrow a category as written —
the dread it was meant to capture may be landing in `tactical` or `abuse`.

### Rate limiting

The binding limit is **250k tokens/sec**, not 1,200 requests/min. A batch of
100 comments is ~22k tokens, so the ceiling is roughly 11 batches/sec. At
concurrency 20 a full run lost 47 batches to 429s; concurrency 10 with a
patient retry policy completes clean.
