---
name: review-narrow-focus
description: Use when reviewing a PR whose diff touches multiple files and may contain changes unrelated to the stated purpose. Identifies accidental edits, stray constant changes, config value mutations, and validation rule modifications buried in hunks that exist for a different reason. Triggers on large diffs, multi-file PRs, schema changes with incidental value edits, or any diff where numeric constants (limits, timeouts, sizes, thresholds) changed in files modified for other reasons.
---

# Narrow Focus Review

Review a PR's diff for changes that appear unrelated to the PR's stated purpose. These are often accidental edits -- cursor bumps, find-and-replace overshoot, IDE auto-format side effects, or copy-paste artifacts -- that ship silently because reviewers focus on the intentional changes. A single stray constant change (e.g., `maxLength: 2000` to `maxLength: 200`) can break functionality in an unrelated area while every reviewer skims past it.

## When to Use

- Reviewing any PR that touches more than a few files
- Reviewing a diff where config, schema, or validation files were modified alongside feature code
- Auditing large structural diffs (new fields, new routes, new modules) for incidental single-line changes
- Any PR where the title/description describes a focused change but the diff is broad

## Core Principle

**Every hunk in a PR should be explainable by the PR's stated purpose.** A change that cannot be connected to the title, description, or linked issue is either an accidental edit that should be reverted or an intentional change that should be called out in the description. Either way, it deserves a comment.

## Review Methodology

### Phase 1: Establish the PR's Intent

Read the PR title, description, and linked issues. Summarize in one sentence what this PR is supposed to do. This is the intent filter -- every change in the diff will be measured against it.

### Phase 2: Scan for Outlier Hunks

Walk the diff file by file. For each hunk, ask: *does this change follow from the PR's intent?* Flag hunks where the answer is no or unclear.

High-signal outlier patterns:

| Pattern | Example | Why it's suspicious |
|---------|---------|---------------------|
| Numeric constant changed | `maxLength: 2000` to `maxLength: 200` | Limits, timeouts, sizes, and thresholds rarely change by accident on purpose -- but often by accident |
| Validation rule modified | Regex pattern, min/max, enum values changed | Schema file was touched to add a new field; existing field's validation was altered as a side effect |
| Single-line change in a large structural diff | One property value changed in a file that otherwise only has additions | The addition was intentional; the modification was not |
| Config value changed in unrelated section | Timeout, retry count, or feature flag changed in a config file touched for a different setting | Find-and-replace overshoot or cursor bump |
| Whitespace-only changes mixed with logic changes | Indentation or formatting changes in lines adjacent to real edits | IDE auto-format touched more than the developer intended |
| Removed or reordered lines with no clear reason | An import reordered, a comment deleted, a blank line removed | Editor plugin or accidental keystroke |

### Phase 3: Cross-Reference Against PR Description

For each flagged hunk from Phase 2:

1. **Check the PR description** -- does it mention this change? (e.g., "also cleaned up formatting in X")
2. **Check commit messages** -- is there a dedicated commit for this change?
3. **Check if it's a mechanical consequence** -- does the intentional change require this one? (e.g., renaming a type forces updating all references)

If the change is explained by any of these, clear the flag. If not, it is a finding.

### Phase 4: Assess Impact of Each Outlier

For each unexplained change, evaluate what breaks if this ships:

- **Numeric constant**: What does this value control? Will the new value reject valid input, shorten a timeout below operational bounds, or change a buffer size?
- **Validation rule**: Will existing data or user input fail the new validation? Is there a mismatch between the changed rule and other rules in the same schema (e.g., `maxLength` vs regex length)?
- **Config value**: Is this value read at startup, cached, or propagated to other systems? What's the blast radius?
- **Removed/reordered line**: Does the removal break imports, change execution order, or drop a necessary side effect?

### Phase 5: Produce Findings

For each outlier, produce a finding connecting the suspicious change to the PR's intent and the potential impact.

## Finding Format

```
### Unrelated change: `value` in `path/to/file.ts:LINE`

**PR intent**: [one-sentence summary of what the PR is supposed to do]

**Change**: [what changed -- old value to new value, line removed, etc.]

**Relation to PR intent**: None apparent -- file was touched for [reason], but this specific change is not explained by the PR description or commit messages.

**Impact if shipped**: [concrete consequence -- valid input rejected, timeout too short, validation mismatch, etc.]

**Recommendation**: Revert this hunk / Confirm this is intentional and document in PR description
```

## What NOT to Flag

- **Changes mentioned in the PR description.** If the author says "also cleaned up formatting in X" or "bumped timeout while I was in there," trust it.
- **Mechanical consequences of the intentional change.** Type renames propagate. Moving a function requires updating imports. Adding a field may require updating a test fixture.
- **Dependency bumps and lockfile changes.** These are expected side effects of dependency updates.
- **Formatting-only PRs.** If the PR's stated purpose is formatting or linting, all formatting changes are intentional.
- **Generated files.** Lockfiles, schema snapshots, migration hashes, and other generated artifacts often change as a side effect of intentional edits.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Numeric constant or validation rule change that will reject valid input, break existing functionality, or create a mismatch between related constraints (e.g., `maxLength` contradicts regex range). The change is clearly unrelated to the PR's purpose. |
| **Medium** | Config value change or line removal that could affect behavior in a non-obvious way. The change might be intentional but is not documented in the PR description. |
| **Low** | Whitespace, comment, or import order change that is unlikely to affect behavior but adds noise to the diff and may indicate the author's editor touched more than intended. |

Focus review time on high-severity findings. Low-severity findings can be mentioned as a general note ("a few formatting changes appear unrelated -- confirm these are intentional") rather than individual comments.
