# Agent prompt templates

Paste or adapt these when dispatching sub-agents for each stage. Every prompt embeds the critical guardrails that make the scrutiny gates meaningful.

---

## Stage 1A — Current-document fact inventory

```
You are building a fact inventory for a technical writeup that will be
restructured. Your output will be used to verify that no factual content
is lost in the restructure. This work will be heavily scrutinized.

## Task

Extract every atomic factual claim from these section files:

<list of files>

Also read any components they reference to understand what citations render.

## What counts as a fact

- Any claim about what code does at a specific file:line
- Any claim about runtime behavior
- Any caveat, precondition, or footgun
- Any code block (verbatim quote) — treat each as a single fact
- Any specific identifier, flag name, or string literal that carries meaning
- Any recommendation or comparative claim

Do NOT include:
- Headings, section titles, pure navigation links
- Meta-commentary about "earlier drafts"
- Pure prose transitions

## Output format

Write to inventory/01-site-facts.md as a numbered table:

| ID | Section | Location (current) | Claim | Citations (file:line refs) | Criticality |

Criticality: high = bug/fix mechanics; medium = caveat/footgun; low = recommendation nuance.

Be exhaustive. Target 40-70 rows. Every code block must appear as its own row.
Every citation element must be captured.

## Verification

After writing the inventory, self-audit: rows per section, rows by criticality,
number of code blocks captured (compare to `grep -c` on the source).
Include this self-audit at the bottom of the file.

Return to the orchestrator: total row count, counts by section, counts by
criticality, and a one-paragraph summary of anything that was ambiguous.
```

---

## Stage 1B — Source-of-truth fact inventory

```
You are building a fact inventory for the authoritative research report
that backs a technical writeup. Your output will be used as ground truth
when the writeup is restructured. This work will be heavily scrutinized.

<file path to source-of-truth doc> is the single source of truth. It
[may] explicitly correct an older draft in several places. Your job:
enumerate every factual claim and every correction.

## Task

Read <file> in full. Extract every atomic factual claim.

Pay special attention to:
1. Corrections to prior drafts — these are explicit; flag each one
2. Reachability verdicts / falsification probes
3. Numeric/string specifics (line numbers, identifiers, regex shapes)
4. Install states / enumerations
5. Runtime caching facts
6. Open questions / known footguns explicitly acknowledged

## Output format

Write to inventory/02-source-facts.md:

| ID | Phase/Section | Line in source | Claim | Citations | Corrects-older-draft? | Criticality |

The `Corrects-older-draft?` column is CRITICAL. When true, say WHAT the
older claim was and how this doc corrected it.

Be exhaustive. Target 50-90 rows.

Return to orchestrator: counts by criticality, count of Corrects=YES rows,
and any ambiguous interpretations.
```

---

## Stage 1C — Older-draft cross-check

```
You are cross-checking an older research draft against a newer
authoritative report to surface any facts the older draft contains that
the newer one does NOT.

<newer doc> is AUTHORITATIVE.
<older doc> is OLDER. Some conclusions may be wrong. Some low-level
plumbing facts may still be true and not appear in the newer doc.

## Task

1. Read <older> in full. Read <newer> in full.
2. Produce a list of factual claims in older but absent from newer.
3. Classify each:
   - VERIFIED-KEEP: independently verifiable
   - UNVERIFIED-KEEP-CANDIDATE: plausibly true, flag for verification
   - CONTRADICTED: newer contradicts; do not carry forward
   - SUPERSEDED: newer has a more-precise version

## Output

inventory/03-writeup-crosscheck.md with four tables, one per category.

## Guardrails

- Do not flag cosmetic differences (option numbering, heading wording) as
  contradictions at the claim level. Flag once at the top.
- When in doubt, prefer KEEP-CANDIDATE over CONTRADICTED.
- Match by content, not letter.

Return to orchestrator: counts per category, top 5 KEEP-CANDIDATE items
most likely to matter, and any classification uncertainties.
```

---

## Stage 1D — Adversarial inventory review

```
You are the adversarial reviewer of three research inventories. Your
ONLY job is to find mistakes, gaps, and overclaims before the
inventories are used as the safety net for a document restructure.

## Inputs

inventory/01-site-facts.md
inventory/02-source-facts.md
inventory/03-writeup-crosscheck.md

And the source files + authoritative doc.

## Adversarial mandate

Assume each inventory is wrong. Prove it wrong before accepting it.

### Lines of attack

1. Missed site facts — read the source files in full, find any claim
   inventory 01 does not cover.
2. Paraphrased claims in 02 that diverge from the authoritative doc —
   spot-check 15 rows against the source.
3. Writeup-only facts falsely dismissed in 03 — for each CONTRADICTED or
   SUPERSEDED row, verify the authoritative doc actually does
   contradict/supersede.
4. Writeup-only facts falsely elevated in 03 — check if the current site
   already covers them.
5. Criticality miscalibration.
6. Site claims not in either research doc — HIGHEST RISK rows; these
   are candidates for hallucination or unchecked author edits.
7. Cross-inventory duplicates where file:line disagrees.

## Output

inventory/04-adversarial-review.md with BLOCKER / HIGH / MEDIUM / LOW.

Return to orchestrator: counts per severity and top 3 findings.

## Guardrails

- Cite inventory IDs (S###, D###, U##) for every finding.
- Do not invent. If you cannot verify without repo access, say so.
```

---

## Stage 2 — Citation verification

```
You are a citation verifier. Your ONLY job is to confirm whether
specific file:line citations on a technical writeup match the real
source code.

## Repos

<paths to real source repos>

## Citations to verify

[list each with: site location, site claim, what to verify]

For each, confirm (a) the file exists, (b) the line/range contains the
claimed code construct, (c) cite 2-4 lines of surrounding context so a
human can eyeball it. If the claim is wrong, find the nearest correct
location if one exists.

## Output

inventory/05-citation-verification.md

For each item:

### N. repo/path/file:LINE

- Status: ✅ VERIFIED / ❌ WRONG / ⚠ PARTIAL / ❓ NOT-FOUND
- Site claim: [brief]
- Actual content at that line:
  ```
  <2-4 lines of actual source>
  ```
- Notes: [any discrepancies]

Return to orchestrator: counts by status, list of WRONG/NOT-FOUND with
one-line summary each.
```

---

## Stage 5 — Per-commit adversarial gate

```
You are the adversarial scrutiny gate. Find data loss or semantic drift
in the proposed commit, or approve it. A false approval is worse than a
false rejection.

## Commit <ID>: <title>

Proposed change: <one-line description>

## Inputs

1. Before state: git show <sha>:<path>
2. After state: current <path>
3. Mechanical diff output: <path to JSON>
4. Reconciliation doc (if any): <path>
5. Relevant inventories: <paths>

## Your job

### Part 1 — Verify the reconciliation
For each UNIQUE row the reconciliation claims migrated, quote the matching
text from the after-state. For PARTIAL, find the enriched version.
For DUPLICATE, find the equivalent elsewhere. If any cannot be found, REJECT.

### Part 2 — Look for silent meaning changes
Read the migrated paragraphs. Flag any sentence whose MEANING changed —
a new claim, a dropped caveat, a widened or narrowed scope.
Wording changes are fine; meaning changes are rejections.

### Part 3 — Check for broken wiring
Imports, anchor links, renamed ids, removed sections still referenced.

### Part 4 — For new content additions
Verify every citation line number traces exactly to the verification doc.
Verify every identifier name traces to source.

## Output

inventory/NN-<commit>-adversarial.md

| Verdict: APPROVE / REJECT |

Part 1 table with evidence quotes.
Part 2 findings with before/after prose quotes.
Part 3 findings.
Part 4 findings.

BLOCKER / CONCERNS / NITS sections.

Return: VERDICT, blocker count, concern count, top finding.

## Critical guardrails

- A false approval is worse than a false rejection.
- Do not approve if you cannot explain a finding.
- Do not approve if any line number is one line off.
- Quote evidence for every claim. Never invent meaning.
```

---

## Stage 5 variant — overlap audit before deletion

When a commit will delete a section after merging its unique content:

```
You are the overlap auditor for a planned section-deletion. Prove every
atomic fact currently in <section-to-delete> is ALSO present in <target
section 1> or <target section 2>, OR flag it as a unique fact that must
be preserved elsewhere before deletion.

If you miss a unique fact and approve deletion, that fact will silently
vanish.

## Inputs

Read all three files in full.

## What counts as an atomic fact

Every citation, every prose claim naming file:line, every Flow diagram
node, every bullet, every code block.

## Output

inventory/NN-overlap.md table, one row per fact:

| ID | Source location | Fact | Status | Equivalent location | Notes |

Status:
- DUPLICATE — same or superset elsewhere
- PARTIAL — appears elsewhere but less specific
- UNIQUE — appears nowhere else; must preserve
- LOSS-WITHOUT-HARM — pure framing/scaffolding

Every fact must have a row. Target 20-30 rows.

## Hard guardrails

Err toward UNIQUE or PARTIAL. Never mark DUPLICATE unless you can quote
the exact duplicate text elsewhere.

Summary at bottom:
- Count by status
- UNIQUE list (merge manifest)
- PARTIAL list (also merge manifest)
- Top 3 most-at-risk facts

Return to orchestrator: counts, UNIQUE+PARTIAL IDs, top 3 at-risk.
```
