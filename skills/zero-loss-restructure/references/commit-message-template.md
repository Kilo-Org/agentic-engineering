# Commit message templates

Every content-touching commit in a zero-loss restructure carries its scrutiny gate results in the body. This is the permanent paper trail — reviewers reading `git log` see the verification, not just the change.

## Template 1 — Pure refactor (0/0 expected)

Use when the commit splits, renames, or reorders without changing substantive content.

```
<commit id>: <short action, e.g. "split Lede.tsx into Summary.tsx + RootCause.tsx">

<1-2 sentence rationale>

Fix #N (if applicable): <explain what structural bug the refactor fixes,
e.g. "the old file wrapped both Summary and Root-cause inside a single
<section id='summary'>, which was a semantic bug">

Zero content changes. All prose, citations, code blocks, diagrams, and
inline code identifiers preserved verbatim.

Scrutiny pipeline results:

1. Mechanical (baseline-<scope>.json vs p<N>-after-<scope>.json):
   - citations:  0 loss / 0 add
   - citeRefs:   0 loss / 0 add
   - codeBlocks: 0 loss / 0 add
   - inlineCode: 0 loss / 0 add
   - flowNodes:  0 loss / 0 add
   - prose:      N -> N sentences, 0 missing

2. Full-ALL mechanical:
   - all categories: 0 loss / 0 add
   - prose: N -> N sentences

3. Adversarial review (inventory/NN-p<N>-adversarial.md):
   - Verdict: APPROVE
   - Blockers: 0
   - Concerns: 0
```

## Template 2 — Content consolidation (intentional loss with reconciliation)

Use when the commit merges duplicate content into its canonical home and deletes the duplicate source.

```
P<N>: <action, e.g. "merge Lifecycle unique facts into RootCause/FixOptions and delete">

<1-paragraph rationale — why consolidate, what's the reader benefit>

Pre-step: inventory/NN-overlap.md classifies every atomic <source> fact
as DUPLICATE, PARTIAL, UNIQUE, or LOSS-WITHOUT-HARM.

Merge manifest (N migrations, per audit):
  L<id>  <fact short-name>        -> <target location>
  L<id>  <fact short-name>        -> <target location>
  ...

Also restored / added: <any fact that was buried and is now surfaced>

Scrutiny pipeline results:

1. Mechanical (p<N>-before-ALL.json vs p<N>-after-ALL.json):
   - Reports LOSS in K structured categories because <source> was
     intentionally deleted. Every loss is reconciled to an audit row
     in inventory/NN-p<N>-reconciliation.md.
   - Unexplained losses: 0
   - Citation losses (N): <breakdown by audit ID>
   - FlowNode losses (N): <breakdown by audit ID>
   - Code-block losses: 0
   - Inline-code losses: 0 (K adds: <list>)
   - Prose sentences: X -> Y (Z sentence-level shifts classified in
     the reconciliation; all either rewritten-with-enrichment or
     LOSS-WITHOUT-HARM scaffolding)

2. Render check (Playwright, all details expanded):
   - <key DOM checks, e.g. section count, new facts rendering,
     absence of stale references>

3. Adversarial review (inventory/NN-p<N>-adversarial.md):
   - Verdict: APPROVE
   - Blockers: 0
   - Concerns: N (annotations only: <1-line each>)
   - Top finding: <one sentence>
```

## Template 3 — New content addition with provenance

Use when the commit adds content that was previously absent from the document.

```
P<N>: add '<thing>' paragraph to <section>

Adds a new explanatory paragraph inside <section> that names <identifier>
and explains <what>. Source: inventory/NN-<source>, re-verified against
<repo> before insertion.

Provenance chain:

1. inventory/NN-<cross-check>.md flagged this as an
   UNVERIFIED-KEEP-CANDIDATE (claim from older draft, not in authoritative
   doc).

2. inventory/NN-verification.md verified the citation against
   <repo-path>:
   - File exists at the claimed path.
   - Line range X-Y is the exact span of <identifier>.
   - Line N is the guard / delete / assignment / etc.
   - Correct framing: <reframe if the original claim was misleading>.

3. The new paragraph uses the verifier's recommended wording. <Key
   semantic guardrails preserved.>

Placement: <why here and not elsewhere>.

Scrutiny pipeline results:

1. Mechanical:
   - Loss: 0 across all 5 structured categories, 0 prose sentences
   - Add: <N citations>, <M inline code tokens> — all traced to
     inventory/NN-verification.md
   - Prose: X -> Y sentences (+N, matching the inserted paragraph).

2. Render check (Playwright):
   - <key DOM checks>

3. Adversarial review (inventory/NN-p<N>-adversarial.md):
   - Verdict: APPROVE
   - Blockers: 0
   - Concerns: 0 (minor non-blocking notes: <brief>)
   - Top finding: <one sentence>
```

## Template 4 — Correctness fix

Use when Stage 2 verification revealed real errors in the document. This commit precedes any restructure work.

```
Correct N citation errors verified against <repo> source

A multi-agent inventory + verification pass (see
inventory/NN-citation-verification.md and inventory/NN-additional-
verification.md) found N on-site factual errors and cross-checked every
other cited location against the real repos at <paths>.

N errors fixed:

1. <file:line before> -> <file:line after> in <doc path>.
   <brief explanation of the mistake and the correct form>.
   Verified at inventory/NN item <N>.

2. ...

No other edits. The remaining <X> cited locations verified clean; every
authoritative-doc-backed claim passed spot-check with zero drift. Build +
render confirmed unchanged in structure; only the flagged phrases differ.

This commit is the correctness baseline. Subsequent commits restructure
prose without altering facts, using these inventories as the contract.
```

## Template 5 — Tooling + baseline

Use once, before the first restructure commit.

```
Add scrutiny tooling and baseline content snapshots

Adds two small scripts that support the zero-loss restructure protocol:

- scripts/extract-content.mjs — parses a section file and emits a
  deterministic JSON record of every citation, every verbatim code block,
  every inline code token, every flow diagram node, and a
  whitespace-normalized prose blob.
- scripts/diff-content.mjs — compares two extractor snapshots; reports
  LOSS and ADD per category and flags dropped prose sentences. Exits
  non-zero if any structured category has LOSS.

inventory/snapshots/baseline-*.json is the pre-restructure ground truth.
Per-section counts:
  <section>  — N citations, N citeRefs, N code, N inline, N flow
  ...
  ALL        — N citations, N citeRefs, N code, N inline, N flow,
                X prose chars

These are the contract that subsequent phases must honor. Every
subsequent commit runs both scripts and an adversarial agent comparison
before landing.
```
