# Reconciliation document template

When Stage 4's mechanical gate reports LOSS but the commit is intentional (e.g., deleting a duplicate section), write a reconciliation document that maps every reported loss to its audit-approved disposition. This is what makes semantic zero-loss provable even when structural loss is non-zero.

## Template

```markdown
# P<N> mechanical-gate reconciliation

The mechanical gate correctly reports LOSS because P<N> intentionally
<action: deletes, consolidates, moves>. This document maps every reported
loss to its audit-approved disposition. Zero unexplained losses means the
semantic zero-loss guarantee holds even though the raw diff shows
non-zero structural deltas.

Source of truth for audit dispositions: `inventory/NN-overlap.md`.

## Summary of reported losses

| Category   | Raw loss count | Unexplained |
|------------|----------------|-------------|
| citations  | N              | 0           |
| citeRefs   | N              | 0           |
| codeBlocks | 0              | 0           |
| inlineCode | 0              | 0           |
| flowNodes  | N              | 0           |
| prose      | N sentences    | 0           |

## Citation losses (N)

| # | Lost `<Cite>` / `<CiteInline>` | Audit row | Disposition |
|---|---|---|---|
| 1 | <quote the lost citation> | L<id> UNIQUE | Replaced with `<CiteInline>` at same file:line in <location> (appears in mechanical ADDs list). Same fact, different render form. |
| 2 | <quote> | L<id> DUPLICATE | Same file:line still present as `<CiteInline>` × N and `ref()` × M in <location>. Verified via JSON query. |
| ... |

## CiteRef losses (N)

| # | Lost `ref()` | Disposition |
|---|---|---|
| 1 | <cite> | Paired with citation loss #N. Same fact now inline. |
| ... |

## FlowNode losses (N)

| # | Lost flow node | Audit row | Disposition |
|---|---|---|---|
| 1 | "<label>" (<repo>, <tone>) | L<id> LOSS-WITHOUT-HARM | Pure scaffolding; no factual content. |
| 2 | "<label>" with sub "<sub>" (<repo>, <tone>) | L<id> UNIQUE | Fact migrated to **prose** in <section>, paired with the <citation> inline citation. Stronger location — <reason>. |
| 3 | "<label>" | L<id> DUPLICATE | <Other section>'s flow node "<equivalent label>" carries identical semantics. |
| ... |

## InlineCode adds (N) — each traces to a source fact

| # | New inline-code token | Provenance |
|---|---|---|
| 1 | `<token>` | L<id> — <what this token represents, where it came from>. |
| ... |

## Prose sentence losses (N) — every one accounted for

<Option A: inline classification if few>

<Option B: categorized summary if many>:

- **N sentences** were rewritten/enriched with new citations (<list
  paragraphs by name>). Facts preserved; wording denser.
- **N sentences** were pure scaffolding headers / legends / transitions /
  inherited DUPLICATEs. Audit-approved for loss.
- **N sentences** were explicitly preserved in rephrased/relocated form —
  <list which with their new locations>.
- **N sentence** is extractor noise from <e.g. helper definition at end
  of file> — stripper false positive, not real prose.
- **N sentence** is a concatenated <e.g. section header and body>; both
  parts remain intact in the after state.

## Unexplained losses

**None.** Every structural loss maps to an audit-approved disposition.
Semantic zero-loss holds.
```

## When to use

Only when the mechanical gate reports LOSS > 0. A passing gate (0/0) needs no reconciliation — the raw diff is its own proof.

## What makes a reconciliation trustworthy

1. **Every row quotes from the inventory audit**, not from memory. "L12 UNIQUE" means the reconciliation's claim must match what the audit document says.
2. **Every DUPLICATE claim points at the duplicate location**. Not "this is duplicated somewhere" — "this is at `<file>:<line>` rendered as `<CiteInline>` with attributes `<attrs>`."
3. **Every PARTIAL claim quotes both the before-state version and the after-state upgrade**, so the adversarial agent can verify the upgrade happened.
4. **Extractor false positives get their own bucket**. "Stripper artifact" is a valid category but must be explicit, not hidden inside "DUPLICATE."
5. **The Unexplained count is 0**. If any loss cannot be mapped to the audit, that's a real bug — fix it before committing.

## What the adversarial gate will check

When the adversarial agent receives this reconciliation as input, it is prompted to:

- Re-verify every "DUPLICATE → equivalent at X" claim by reading the after-state
- Re-verify every "UNIQUE → migrated to Y" claim by quoting the new location
- Flag any paraphrase that changes meaning, not just wording
- Reject if any row in the reconciliation cannot be independently confirmed

A reconciliation that claims too many "DUPLICATE" without evidence will get rejected. A reconciliation with clear provenance trails and quoted evidence will pass.
