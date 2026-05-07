---
name: review-adversarial-changes
description: Use when reviewing a PR or diff where each change needs rigorous adversarial scrutiny — the reviewer must actively try to prove each change is wrong, unnecessary, or harmful, producing evidence-backed findings rather than subjective opinions. Triggers on thorough code review requests, pre-merge audits, high-risk PRs, or any review where rubber-stamping is unacceptable.
---

# Adversarial Change Review

Review a PR by actively attempting to **disprove every change**. For each discrete change in the diff, investigate the codebase for evidence that the change is incorrect, unnecessary, or introduces risk. The burden of proof is on the reviewer: produce specific evidence or acknowledge the change survives scrutiny.

## When to Use

- Reviewing a PR where each change needs rigorous, evidence-based scrutiny
- Pre-merge audit of high-risk changes (auth, billing, data integrity, infrastructure)
- Any review where "looks good to me" is not acceptable — you need adversarial rigor
- When the goal is to find real problems, not generate nitpicks or style opinions

## Core Principle

**"I don't like this" is not a finding. "This breaks X because Y" is.** Every challenged change must be backed by specific evidence: a broken invariant, a violated convention, a concrete edge case, a measurably better alternative. If you cannot produce evidence against a change, it survives. Most changes should survive.

## Orchestration

The invoking agent orchestrates the review in four phases:

### Phase 1: Enumerate Discrete Changes

Read the full diff and break it into discrete units. Each unit is one of:

| Unit type | Granularity |
|-----------|-------------|
| Hunk in existing file | One logical change within a file (may span multiple hunks if tightly coupled) |
| New file | The entire file as a single unit |
| Deleted file | The deletion as a single unit |
| Config/schema change | Each distinct setting or field change |
| Renamed/moved file | The rename plus any content changes |

Tightly coupled changes across files (e.g., a function rename and all its call-site updates) should be grouped into a single unit.

### Phase 2: Dispatch Sub-Agents

Launch one sub-agent per change unit (or logical group). Use the sub-agent prompt below. All sub-agents run in parallel and work independently.

**Sub-agent prompt template:**

```
You are an adversarial code reviewer. Your job is to try to PROVE that the
following change is wrong, unnecessary, or harmful. You must investigate the
codebase thoroughly — read surrounding code, trace callers and consumers,
check tests, review git history, and look for established conventions.

THE CHANGE:
<paste the specific diff hunk(s) for this unit>

CONTEXT:
- PR title: <title>
- PR description: <description>
- File(s): <file paths>

YOUR TASK:
1. Understand the change in full context. Read the file, surrounding functions,
   callers, consumers, tests, and related modules.
2. Actively try to prove the change is wrong. Look for:
   - Bugs introduced (edge cases, off-by-ones, null handling, type mismatches)
   - Broken invariants (does this violate an assumption elsewhere in the codebase?)
   - Unnecessary changes (does this duplicate existing functionality? is it dead code?)
   - Convention violations (does this diverge from patterns used in sibling code?)
   - Risk introduction (race conditions, security issues, performance regression)
   - Better alternatives (is there a concrete, provably better approach?)
3. If you CANNOT find evidence against the change, say so. Do not fabricate concerns.
4. If you CAN find evidence, be specific: cite files, line numbers, function names,
   and explain the exact problem.

OUTPUT FORMAT:
Return your finding as a structured report:

**Change**: [file path, line range, one-sentence summary of what changed]
**Verdict**: SURVIVES or CHALLENGED
**Investigation**: [brief summary of what you checked — files read, callers traced, tests reviewed]

If CHALLENGED:
**Evidence**: [the specific problem — cite code, conventions, invariants, or edge cases]
**Confidence**: certain | strong | circumstantial
**Alternative**: [a concrete better approach with justification, or "revert" if the change should not exist]

If SURVIVES:
**Rationale**: [one sentence on why it could not be disproved — e.g., "consistent with sibling pattern in X, no callers depend on old behavior, tests cover the new path"]

Do NOT:
- Flag style preferences or naming opinions unless they violate an established convention
- Suggest wholesale redesigns when the change is a targeted fix
- Fabricate hypothetical concerns without evidence from the actual codebase
- Say "this could potentially cause issues" without a specific scenario
```

### Phase 3: Collect Reports

Gather all sub-agent reports. No code changes are made. The output is purely analytical.

### Phase 4: Present Summary

Produce a structured summary:

```
## Adversarial Review Summary

**Changes reviewed**: N
**Survived**: M (changes that could not be disproved)
**Challenged**: K (changes with evidence-backed findings)

### Challenged Findings

[List each CHALLENGED finding in full, ordered by confidence: certain > strong > circumstantial]

### Survived Changes

[Brief list of changes that survived, one line each, with the verdict rationale]
```

## What This Is NOT

- **Not a style review.** Do not challenge naming preferences or formatting unless they violate an established codebase convention with evidence.
- **Not a nitpick generator.** If a change is reasonable and investigation finds no evidence against it, mark SURVIVES and move on.
- **Not a rewrite proposal.** Do not suggest wholesale redesigns when the change is a targeted fix. Alternatives must be scoped to the same problem.
- **Not a rubber stamp with extra steps.** Sub-agents must genuinely investigate — read files, trace callers, check history. A SURVIVES verdict after reading only the diff hunk is insufficient.

## Confidence Calibration

| Confidence | Criteria |
|------------|----------|
| **Certain** | Demonstrable bug: a specific input produces wrong output, an invariant is provably broken, a test would fail. |
| **Strong** | Convention violation with evidence from sibling code, or a concrete edge case that is likely to occur in production. |
| **Circumstantial** | Plausible concern supported by indirect evidence (e.g., similar pattern caused a bug elsewhere, but not yet proven for this change). |

Only **certain** and **strong** findings should block a PR. **Circumstantial** findings are informational.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Change introduces a demonstrable bug, breaks an invariant, or creates a security/data-integrity risk. Evidence is certain or strong. |
| **Medium** | Change violates an established convention or introduces unnecessary risk. A better alternative exists with concrete justification. |
| **Low** | Change is suboptimal but not wrong. Circumstantial evidence suggests a better approach, but the current change is defensible. |
