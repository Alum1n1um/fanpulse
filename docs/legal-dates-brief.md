# Briefing: date extraction from legal/invoice documents with TypeSafe

Handoff document for a fresh session. Written 2026-09-20 by Claude, from a
design discussion on 2026-09-17. **Nothing has been built.** This records what
was decided, what was deliberately ruled out, and what still has to be answered
before any code is worth writing.

---

## 1. The idea

A lawyer friend of Tim's has a recurring task: read documents (invoices and
similar), find the dates that matter, and count days from them to work out
deadlines. His stated constraint was that it "must be 100%".

The proposal is to use **TypeSafe's Jev** — a model that returns typed
judgments with calibrated probabilities instead of generated text — to identify
*which date is which*, while code does everything else.

## 2. The architecture that was agreed

The division of labour is the whole design, and it is not negotiable without
losing the safety properties:

```
1. code finds every date-like span      regex + dateparser. deterministic,
                                        high recall, zero hallucination
2. Jev selects which is which           a Choice over spans that ALREADY EXIST
                                        in the document
3. code does all arithmetic             timedelta. exact. never the model
4. confidence sorts the review queue    uncertain extractions float to the top
5. a human signs off                    always
```

**Why step 2 is safe:** a `Choice` can only return an option that was supplied
to it. If code enumerates the candidate spans, the model is structurally
incapable of inventing a date that is not in the document. This is a real
guarantee, not prompt engineering.

**Why step 3 matters:** the "100%" requirement applies to the day-counting, and
day-counting is satisfied completely — because it was never the model's job.

Relevant TypeSafe cookbooks:
- `https://docs.typesafe.ai/cookbooks/date_extraction_cookbook.md`
- `https://docs.typesafe.ai/cookbooks/pre_parsed_value_extraction_cookbook.md`

## 3. The honest constraints (agreed, do not quietly drop these)

**Confidence will not deliver 100%, and treating it as if it does is the
central danger.** Calibration is a property measured across *groups* of
predictions. It does not guarantee any individual answer is correct — TypeSafe's
own docs state this. A date at 0.97 confidence can still be wrong.

The risky case is therefore **not** low confidence — that routes to a human and
is working as designed. It is **high confidence and wrong**, because that is the
case that skips review. Before anyone relies on this, that rate must be measured
on real documents.

**Legal deadline computation is not date arithmetic.** Business vs calendar
days, jurisdiction-specific court holidays, whether the clock starts at the
document date / postmark / receipt, weekend roll-forward, tolling, service
rules. This is the genuinely hard part, it is entirely deterministic rules, and
TypeSafe contributes nothing to it. If the value is in the deadline logic, this
is a rules engine with a small extraction component, not an AI product.

**OCR is the main technical risk and it is upstream of the model.** Jev is
text-only. Scanned PDFs mean OCR errors on digits (`1`/`7`, `0`/`8`, `3`/`8`)
produce a date that is *still perfectly plausible* — so the model returns high
confidence on a value that was different on paper. No confidence tuning catches
this. **Establish OCR quality before anything else.**

**It may not need AI at all.** Five vendors with five stable invoice templates:
a template parser beats this on accuracy, cost and auditability. TypeSafe earns
its place when documents are **heterogeneous**, or when dates are expressed in
language rather than fields — *"within 30 days of receipt"*, *"net 60"*, *"the
first business day following completion"*. Those relative expressions are the
sweet spot, and regex cannot do them at all.

**Professional liability changes the bar.** A missed limitation period is
malpractice, not a bug report.

## 4. The framing that makes it shippable

Do **not** sell "trust the extraction". Sell **"verify in ten seconds instead of
reading forty pages"**.

The key feature is **traceability**, not confidence: every extracted date
carries its verbatim source span with page and character offset, and the UI
jumps straight to the highlighted text. The lawyer confirms twelve highlighted
spans in half a minute instead of scanning the whole document. Verification
becomes *fast*, never *optional*.

Confidence then has exactly one job: **sort the review queue** so attention goes
where the ambiguity is.

The version promising 100% cannot be built with current technology and its
failure mode is someone's malpractice claim.

## 5. Questions that were put to the friend

Tim has now received a detailed response — **read it before using this list**;
it may already answer most of these. Retained because it shows what the design
turns on.

**Documents**
1. What exactly — invoices, contracts, court filings, correspondence? Volume per week?
2. **Digital PDFs or scans?** (decides viability — ask first)
3. Same few formats, or every one different?

**Dates**
4. Which dates matter — invoice date, due date, service period, receipt date?
5. **Are any expressed as language rather than a field** ("within 30 days of
   receipt", "net 60")? *This is the make-or-break question.* If every date is a
   clean labelled field, he needs a template parser, not AI.
6. Ambiguous formats? `03/04/2025` means different things in different countries.

**The counting**
7. Counting toward what — payment deadline, limitation period, filing window?
8. Calendar or business days? Whose holiday calendar?
9. Does the clock start at the document date or at receipt?

**The pain**
10. How long does one document take now, and what does he do when unsure?
11. Has he been burned — and was it a *missed* date or a *misread* one? Different
    problems, different solutions.

## 6. Transferable TypeSafe facts (learned by building something else)

From `fanpulse`, a working Jev project in this repo — see `docs/DESIGN.md`.
These are measured, not assumed:

- **Python SDK**: `pip install typesafe-sdk` (needs ≥3.10). `TypeSafeClient` /
  `AsyncTypeSafeClient`, `client.system_one(state=..., questions={...})`.
  `Choice(criteria={...}, instructions=...)`, `Score(criteria=[...])`, `Noul()`.
- **Batching**: every question in a request sees the same state and is evaluated
  in parallel. Batching ~100 items per request is dramatically cheaper and
  faster than one call each.
- **Rate limit**: the binding constraint is **250k tokens/sec**, not 1,200
  req/min. A ~22k-token request means ~11 requests/sec. Concurrency ~10 with a
  patient `RetryPolicy`; 20 loses batches to 429s.
- **Cost**: $42 per billion input tokens; **output tokens are free**. In
  practice 4.4M input tokens cost $0.186. Cost is very unlikely to be the
  constraint here.
- **Token budget**: ~32k shared between state and questions.
- **Answer shape**: `answer.choice`, `answer.probabilities` (full distribution),
  `answer.confidence`. Noul returns `answer.noul` and has no separate confidence.
- **Keep the API key server-side.** `.env`, gitignored.

## 7. What a first session should probably do

Not a plan — a suggestion, to be replaced by whatever the friend's response
actually says.

1. **Read the friend's response first.** It may invalidate parts of this document.
2. **Establish document reality**: digital or scanned, how heterogeneous, and
   whether relative-date language appears. If scanned, spike OCR quality before
   anything else — half an hour, and it decides whether the rest is worth doing.
3. **Get 5–20 real redacted documents.** Without them this stays an exercise.
4. **Build the candidate extractor first** (regex + dateparser, pure code, fully
   testable, no model). Measure recall — if code misses candidate spans, the
   model cannot select them.
5. **Then one Jev request per document**, asking which candidate is which, plus
   a Noul for whether a deadline is even stated, plus a Choice for whether the
   deadline is explicit or has to be derived.
6. **Measure the high-confidence-and-wrong rate** on those real documents. That
   number decides whether any of this is usable.

## 8. Working preferences worth knowing

- Tim works on enterprise search/RAG professionally. He does not want RAG-shaped
  side projects, but this is extraction, not retrieval — he raised it himself.
- He dislikes overengineering and says so directly. Prefer small concrete builds.
- He asked for honesty about feasibility and got it; that was the right call and
  it is what he wants again here. He explicitly asked to be told if this was not
  worth implementing.
- He likes TDD (`superpowers:test-driven-development`) and asked for it on the
  previous project.
