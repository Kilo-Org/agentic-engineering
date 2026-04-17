---
name: zero-loss-restructure
description: Use when restructuring, reorganizing, or compressing a document that will face heavy scrutiny — engineering briefs, research writeups, technical reviews, RFCs, or any prose-plus-citations artifact where a factual drop or paraphrase would damage credibility. Triggers when the user says "restructure without losing anything," "this will be heavily scrutinized," "prove no facts were lost," "fact-check the restructure," or asks for before/after evidence of content preservation. Runs a 5-stage pipeline — fact inventory, cross-verification, per-commit structured snapshots, mechanical loss/add diffing, and adversarial semantic-drift review — so every factual claim is traceable from source-of-truth to final artifact across every commit.
---

# Zero-Loss Restructure

Restructure, compress, or reorganize a fact-dense document through a pipeline that (1) builds an exhaustive fact inventory before any edit, (2) cross-verifies unsourced claims against real source material, (3) snapshots structured content before and after each commit, (4) runs a mechanical loss/add diff that refuses to silently drop citations, code blocks, or inline identifiers, and (5) dispatches an adversarial agent to catch semantic drift the mechanical diff cannot see.

**Core invariant**: every factual claim in the before-state either survives to the after-state verbatim, survives as an enriched paraphrase with explicit justification, or is explicitly logged as a pre-approved cut. No silent drops. No silent additions. Every commit carries both gates on record.

## When to Use

- A document restructure will face heavy scrutiny and factual drift is unacceptable
- A technical brief needs reordering or compression and citations must survive intact
- You are merging two sections of a writeup and need to prove the merge lost no unique content
- A reviewer has asked you to rewrite something and you need evidence the rewrite preserves meaning
- The user says "this will be heavily scrutinized," "prove no facts were lost," "don't change the truth"
- You are working with prose + citations + code blocks and need to compress without losing any

## Core Principle

Mechanical checks catch structural loss. Adversarial agents catch semantic drift. You need both. Commit messages embedding gate results become the permanent paper trail. If either gate fails, freeze and report — do not commit through ambiguity.

## The Five Stages

```
1. Inventory       — extract every atomic fact from the source-of-truth + the current document
2. Verify          — for any claim in the document not backed by research, grep real source
3. Snapshot        — for each commit, extract structured content before and after
4. Mechanical gate — diff the snapshots; refuse commits with unexplained loss
5. Adversarial gate — independent agent reviews each commit for semantic drift
```

Stages 1-2 run once at the start. Stages 3-5 run per commit.

## Stage 1: Fact Inventory (parallel agents)

Dispatch three agents in parallel, each writing to disk so the work is auditable:

**Agent A — "current document" inventory**
Read every section file. Extract every atomic fact as a table row:
- Every citation (`<CiteInline>`, `<Cite>`, `ref()` call — whatever the format)
- Every claim in prose that names a file:line, function name, or specific behavior
- Every caveat, precondition, or footgun
- Every verbatim code block
- Every recommendation or comparative claim

Output: `inventory/01-site-facts.md`. Target 40-100 rows. Tag each row `high` / `medium` / `low` criticality.

**Agent B — "source of truth" inventory**
Read the research artifact that the document was built from (deepdive doc, spec, RFC). Extract every atomic claim. Flag each row: does this claim correct an older draft? If yes, it is load-bearing and must survive any restructure intact.

Output: `inventory/02-source-facts.md`. Target 50-100 rows. Tag `Corrects-older-draft?: YES/NO`.

**Agent C — "cross-check" (if there are older drafts)**
If older research drafts exist, read them. Produce a list of claims present in the older draft but absent from the source-of-truth. Classify each:
- `VERIFIED-KEEP` — can be independently verified
- `UNVERIFIED-KEEP-CANDIDATE` — plausibly true, flag for manual verification
- `CONTRADICTED` — source-of-truth contradicts it; do not carry forward
- `SUPERSEDED` — source-of-truth has a more precise version

Output: `inventory/03-writeup-crosscheck.md`.

**Agent D — adversarial scrutiny of the three inventories**
After A/B/C finish, a fourth agent re-reads all three and flags:
- Missed facts in A (read the section files in full, look for anything A skipped)
- Paraphrased claims in B that diverge from the source-of-truth
- Classification errors in C
- Criticality miscalibrations
- Cross-inventory duplicates where file:line disagrees
- **Site claims without research backing** — the highest-risk rows; must be verified before touching

Output: `inventory/04-adversarial-review.md` with BLOCKER / HIGH / MEDIUM / LOW severity.

## Stage 2: Verify Unsourced Claims Against Real Source

If the adversarial review flagged any current-document claim that has no research backing, dispatch a verification agent with access to the real source repos. For each unsourced claim:

1. Find the file. Confirm the claimed path exists.
2. Confirm the claimed line range contains the claimed construct.
3. Quote 2-4 lines of actual source.
4. Report status: `✅ VERIFIED` / `❌ WRONG` / `⚠ PARTIAL` / `❓ NOT-FOUND`.
5. For WRONG items, find the nearest correct location.

Output: `inventory/05-citation-verification.md`.

If the verification finds real factual errors in the document, **fix them as a standalone correctness commit before any restructure work**. This becomes the correctness baseline. Reviewers can audit the correctness changes in isolation.

## Stage 3: Snapshot Tooling (one-time setup)

Install the two scripts from `scripts/`:

- `scripts/extract-content.mjs` — parses section files (`.tsx`, `.html`, `.md`, adjust as needed) and emits deterministic JSON capturing citations, code blocks, inline identifiers, flow diagrams, and prose.
- `scripts/diff-content.mjs` — compares two extractor outputs; reports LOSS (in before, missing from after) and ADD (in after, missing from before) per category.

See `scripts/extract-content.mjs` and `scripts/diff-content.mjs`. Adapt the extractor regexes to your document's citation format (`<CiteInline>` vs `[^1]` vs `@cite{}` etc.).

Generate baselines for every section file:

```bash
for f in src/sections/*.tsx; do
  name=$(basename "$f" .tsx)
  node scripts/extract-content.mjs "$f" > "inventory/snapshots/baseline-${name}.json"
done
node scripts/extract-content.mjs src/sections/*.tsx > inventory/snapshots/baseline-ALL.json
```

Commit the scripts and baselines together before any restructure commit.

## Stage 4: Per-Commit Mechanical Gate

For every commit that touches factual content:

1. **Snapshot BEFORE**: `node scripts/extract-content.mjs <files> > inventory/snapshots/<commit>-before.json`
2. **Make edits**
3. **Snapshot AFTER**: same command, output `<commit>-after.json`
4. **Diff**: `node scripts/diff-content.mjs <before> <after> > /tmp/diff.json`
5. **Read the summary**: citations/citeRefs/codeBlocks/inlineCode/flowNodes LOSS counts plus prose sentence deltas.

**Interpretation**:

- **LOSS = 0 in all structured categories and 0 missing prose sentences** — gate passes cleanly. Proceed to Stage 5.
- **LOSS > 0 anywhere** — freeze. Write a reconciliation document mapping every loss to a disposition from the Stage 1 inventory:
  - `UNIQUE → migrated` (quote the new location)
  - `PARTIAL → upgraded specificity` (quote before and after)
  - `DUPLICATE → already present elsewhere` (quote the equivalent)
  - `LOSS-WITHOUT-HARM → scaffolding/framing, pre-approved cut`
  - **Unexplained** → this is a bug. Fix the edit until no unexplained losses remain.
- **ADD > 0 anywhere** — every added citation, code block, or identifier must have a provenance row in one of: Stage 1 inventories, Stage 2 verifications, or a new Stage 2 verification run. If an add has no provenance, do not commit.

The gate is strict on purpose. For pure refactors (e.g., splitting one file into two), the gate will pass with 0/0 if nothing substantive changed. For intentional consolidation (e.g., merging a duplicate section into its home), the gate will flag losses — and the reconciliation document is the proof that every loss is semantically accounted for.

Output per commit: `inventory/NN-<commit>-reconciliation.md` when a reconciliation is needed.

## Stage 5: Per-Commit Adversarial Gate

Dispatch an adversarial agent with strict guardrails. Input:

- Before-state (via `git show <sha>:path/to/file`)
- After-state (current file on disk)
- Stage 1 inventories
- Stage 4 mechanical diff output
- Stage 4 reconciliation document (if one was written)

Prompt the agent to:

1. For each UNIQUE/PARTIAL migration the reconciliation claims, **quote the evidence** from the after-state. If any claim is missing, REJECT.
2. For each DUPLICATE loss the reconciliation claims, find the duplicate elsewhere in the after-state. Quote it. If not found, REJECT.
3. Read the migrated/modified paragraphs. Flag any sentence whose **meaning** changed — a new claim, a dropped caveat, a widened or narrowed scope. Wording changes are fine; meaning changes are rejections.
4. Check for broken wiring — imports, anchor links, renamed ids.
5. For new content additions, verify every citation line number and every identifier name traces exactly to the verification document.

Output: `inventory/NN-<commit>-adversarial.md` with `APPROVE` or `REJECT` verdict plus BLOCKER / CONCERN / NIT findings.

Critical guardrails for the adversarial prompt:
- "A false approval is worse than a false rejection."
- "Do not approve if you cannot explain a finding."
- "Do not approve if any line number is one line off."
- "Quote evidence for every claim. Never invent."

If the agent returns REJECT: freeze. Read the findings. Either fix the edit and re-run, or escalate to the user with the specific rejection reason.

If the agent returns APPROVE with CONCERNS but 0 BLOCKERS: proceed, but include the concerns in the commit message for the record.

## Commit Protocol

Every content-touching commit carries its gate results in the message body:

```
<commit-title>

<1-paragraph rationale>

Scrutiny pipeline results:

1. Mechanical (<before-snapshot> vs <after-snapshot>):
   - citations:  N loss / M add
   - citeRefs:   N loss / M add
   - codeBlocks: N loss / M add
   - inlineCode: N loss / M add
   - flowNodes:  N loss / M add
   - prose:      X -> Y sentences, Z missing

2. Render check (if applicable, e.g. Playwright):
   - [key checks passed]

3. Adversarial review (inventory/NN-<commit>-adversarial.md):
   - Verdict: APPROVE / REJECT
   - Blockers: N
   - Concerns: N
   - Top finding: [one sentence]
```

If a reconciliation doc was needed, the commit body also references it.

## Handling Intentional Cuts

Some content is author meta-commentary, section scaffolding, or outdated hedges that the user has pre-approved for removal. Track these explicitly:

1. **Before any restructure commit**, ask the user which prose-only cuts are pre-approved. Examples: "earlier drafts" meta-mentions, redundant preambles, author-voice filler. Record the approval in a todo or a note at the top of the first reconciliation.
2. When the mechanical gate reports a pre-approved cut as a missing sentence, the reconciliation notes it as `LOSS-WITHOUT-HARM: pre-approved cut per <reference>`.
3. The adversarial agent is told about pre-approved cuts in its prompt. It will still verify the cut carries no factual claim.

Never cut content the user hasn't pre-approved, even if it reads as meta-commentary. When in doubt, preserve and flag for user review.

## When the Extractor Needs Extension

The extractor regexes are starting points. If your document uses different citation syntax, extend the regex list. Key principles:

- Every citation should be captured as a structured object with `file`, `line`, and optional `note`.
- Every verbatim code block should be captured byte-for-byte.
- Every inline code identifier (function names, flag names, string literals) should be a separate row — these are high-signal tokens readers grep for.
- Prose normalization should strip JSX/Markdown/HTML but preserve sentence boundaries enough for sentence-level diffing.

**Common extractor bugs**:

- Character classes like `[^/>]` in attribute parsing will reject attribute values containing `/` (e.g. `file="routes/config.ts"`). Use `(?!\/>).` negative lookahead instead.
- The sentence splitter is sensitive to whitespace/punctuation around block boundaries. False-positive "missing sentences" often appear at `<details>` / `<section>` boundaries; verify by searching the after-state prose blob for the allegedly-missing string.

## Directory Layout

```
inventory/
  01-site-facts.md                    (Stage 1 A)
  02-source-facts.md                  (Stage 1 B)
  03-writeup-crosscheck.md            (Stage 1 C, if applicable)
  04-adversarial-review.md            (Stage 1 D)
  05-citation-verification.md         (Stage 2)
  06-...                              (additional verifications)
  07-<commit>-adversarial.md          (Stage 5, per commit)
  08-...
  NN-<commit>-reconciliation.md       (Stage 4, when needed)
  snapshots/
    baseline-<section>.json
    baseline-ALL.json
    <commit>-before-ALL.json
    <commit>-after-ALL.json
scripts/
  extract-content.mjs
  diff-content.mjs
```

Commit all of these. The paper trail is the deliverable as much as the restructured document.

## Failure Modes to Watch For

1. **Silent paraphrase drift** — mechanical gate passes but meaning changes. The adversarial agent is your only defense. Do not skip it.
2. **Additions without provenance** — "the author clearly knew X, just add it." No. Verify against source, or don't add. Additions that fail verification become rejected commits.
3. **Extractor under-counting** — a regex bug causes the extractor to miss citations that contain certain characters. If baseline counts seem low, spot-check by grepping the source for a known citation and confirming the extractor captured it.
4. **Sentence-splitter false positives** — diff reports "missing sentences" that are actually present but split differently. Verify by string-searching the after-state prose blob before adding or restoring content.
5. **Reconciliation rubber-stamp** — writing a reconciliation that classifies every loss as "DUPLICATE" without actually finding the duplicate. The adversarial agent must re-verify each claim.
6. **Commit size temptation** — "this is just a small change, skip the scrutiny." The protocol's value comes from its consistency. Even pure-reorder commits get the full pipeline; the gates pass trivially but the record is complete.

## Typical Commit Sequence

A full restructure usually lands as 5-8 commits:

```
1. Correctness fixes      — fix any real errors found in Stage 2 verification
2. Scrutiny tooling       — add extract-content.mjs, diff-content.mjs, baselines
3. P1a structural split   — e.g., split one monolith file into two
4. P1b reorder            — App.tsx / table-of-contents reorder
5. P1c merge + delete     — consolidate duplicate section into its home
6. P1d additions          — add verified-new content (from Stage 2 / cross-check)
7. P1e footer/disclosures — split optional content into pre-collapsed regions
8. P2 compression         — prose-level compression, 0 structured loss
```

Each commit is independently reviewable with its gate results in the body.

## Integration Points

- **git**: every commit on its own sha; amend only if the gate caught something post-commit and a new commit is not appropriate
- **Playwright** (for web docs): render check between mechanical and adversarial gates — verifies the changes actually landed in the DOM and that collapsed `<details>` / anchor links still work
- **Task tool / sub-agents**: all adversarial reviews run as separate agents with explicit guardrails, not inline reasoning
- **Tools you already have**: `inventory/` as the paper trail, `scripts/` as the mechanical engine, adversarial agents as the semantic check

## What Makes This Different From "Just Be Careful"

- **Mechanical gate is non-negotiable**: an extractor+differ catches loss a human reading a diff cannot reliably see across 500-line files.
- **Adversarial gate is independent**: the same agent that wrote the commit cannot rationalize its own loss. The scrutiny agent starts from a fresh context with the prompt "find what's wrong."
- **Inventory-first**: the fact list exists on disk before any edit. You can later point a reviewer at a specific row.
- **Every commit is self-documenting**: scrutiny results live in the commit body forever. Reviewers reading `git log` see the verification, not just the change.
