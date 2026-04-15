---
name: address-review-feedback
description: Use when addressing PR review comments, code review feedback, or reviewer-suggested fixes. Runs a structured 4-phase workflow — verify and fix, prove all points addressed with no scope creep, extract lessons learned, and create or update skills to prevent recurrence. Triggers when the user pastes review feedback, references a reviewer comment, says "address this review comment," "fix the reviewer's feedback," "handle this PR comment," or provides a block of feedback with a suggested fix. Also triggers when the user says "verify and fix" or "prove no scope creep."
---

# Address Review Feedback

Handle review feedback through a structured 4-phase workflow that goes beyond just fixing the code. The goal is to verify the feedback, apply a precise fix, prove completeness, extract transferable lessons, and crystallize them into skills so the same class of bug is caught earlier next time.

## When to Use

- A reviewer left feedback on a PR (inline comment, review summary, or pasted into chat)
- The user provides a block of review feedback with a suggested fix or concern
- The user says "address this review comment," "fix the reviewer's feedback," or "verify and fix"
- A code review identified a bug, missed edge case, or architectural concern that needs to be resolved
- The user wants proof that all review points were addressed without scope creep

## Core Principle

**Review feedback is a learning signal, not just a fix request.** Applying the fix is necessary but insufficient. The reviewer invested effort to identify a class of problem — the response should (1) fix the specific instance, (2) prove the fix addresses exactly what was raised, (3) extract why this class of problem matters, and (4) encode the detection method so agents and humans catch it earlier in the future.

## Workflow

### Phase 1: Verify and Fix

**Goal**: Confirm the feedback is valid, understand the root cause, then apply a precise fix.

#### Step 1: Read and understand the feedback

Parse the reviewer's comment to extract:

| Element | What to look for |
|---------|-----------------|
| **The bug/concern** | What specific behavior is wrong or risky |
| **The root cause** | Why the current code produces that behavior |
| **The suggested fix** | What the reviewer recommends (may be explicit or implied) |
| **The scope** | Which functions, branches, or code paths are affected |
| **The test expectation** | Whether the reviewer asked for a test (explicit or implied by "worth adding a test") |

#### Step 2: Verify the feedback against the code

Read the relevant source files. Confirm:

1. The code path the reviewer describes actually exists
2. The behavior they identify actually occurs (trace the logic)
3. The root cause they cite is accurate
4. The scope is complete — check for sibling functions/branches with the same problem

Do not blindly trust the feedback. If the reviewer is wrong about a detail, note it and adjust the fix accordingly. If the reviewer is right, proceed.

#### Step 3: Apply the fix

- **Match existing patterns.** If the codebase already handles a sibling case (e.g., the `!hasRun` branch persists `'failed'`), use the same structure for the fix. Same function calls, same persist shape, different reason message.
- **Fix all instances.** If the same bug exists in sibling functions (e.g., both `getStatus` and `cancel` have the same unhandled branch), fix them all. The reviewer may have pointed at one instance, but the bug class applies to all.
- **Use distinct identifiers.** When adding failure reasons, error messages, or status codes, make them distinguishable from existing ones so operational tooling can filter on them.
- **Preserve existing data.** When terminating a row that has partial data (output, progress), use `row.field ?? DEFAULT_MESSAGE`, not unconditional overwrite.

#### Step 4: Update or add tests

- **If the reviewer asked for a test**, add it with the exact scenario they described.
- **If an existing test asserts the old (buggy) behavior**, update it to assert the new (correct) behavior. A test that asserts a bug is itself a bug.
- **Add edge-case coverage** if the fix introduces a new branch (e.g., "preserves existing partial output when terminating a superseded row").
- **Follow the existing test style.** Match the test structure, helper usage, and assertion patterns of adjacent tests in the same file.

#### Step 5: Verify the fix

Run the project's verification commands:

1. Type checking (`pnpm typecheck` or equivalent)
2. Tests for the affected file(s)
3. Formatting (`pnpm format` or equivalent)

All must pass before moving to Phase 2.

### Phase 2: Prove All Points Addressed, No Scope Creep

**Goal**: Produce an auditable summary showing that every point from the feedback was addressed and nothing extraneous was changed.

Build a table with one row per point the reviewer raised:

| Reviewer point | What was changed | Where |
|---|---|---|
| [specific concern from feedback] | [what the fix does] | [file:line] |
| [suggested test] | [test added/updated] | [test file:line] |

Then verify scope by listing:

- **Files changed**: Only the files necessary for the fix
- **Exports added/removed**: None (unless the fix requires a new export)
- **Dependencies added**: None
- **Schema changes**: None (unless the fix requires a migration)
- **Unrelated changes**: None — if formatting or linting changed adjacent lines, note them as mechanical

If any change doesn't trace back to a reviewer point, either remove it or explicitly justify it (e.g., "the same bug existed in `cancelRun` — same branch pattern, same fix needed").

#### Scope creep signals to watch for

| Signal | What to do |
|--------|-----------|
| Refactoring code the reviewer didn't mention | Remove unless it's necessary for the fix |
| Adding features or capabilities beyond the fix | Remove — that's a separate PR |
| Changing test assertions for unrelated tests | Remove |
| Updating comments or docs unrelated to the fix | Remove |
| Fixing a second unrelated bug noticed while reading | Note it for a follow-up, don't include it |

### Phase 3: Lessons Learned

**Goal**: Extract why this class of bug matters and what structural pattern allowed it to exist.

Answer three questions:

#### 1. Why does this matter in practice?

Describe the concrete production impact if the bug went undetected. Not abstract ("this could cause issues") but specific:
- What data accumulates or corrupts?
- What user-facing or admin-facing behavior degrades?
- How does the problem compound over time?

#### 2. What structural pattern allowed the bug?

Identify the code-level pattern that made this bug possible:
- Was it an asymmetric branch (one case handled, sibling case not)?
- Was it a missing terminal-state transition in a reconciliation loop?
- Was it an assumption about external-system behavior that doesn't hold?
- Was it a test asserting buggy behavior, preventing detection?

#### 3. How can this class of bug be caught earlier?

Propose detection strategies that operate before the code reaches a reviewer:
- A review skill that agents can load to check for the pattern
- A lint rule or static check (if the pattern is mechanically detectable)
- A test pattern that exercises the specific failure mode
- A code comment convention that forces the author to justify asymmetry

### Phase 4: Create or Update Skills

**Goal**: Encode the detection methodology into reusable skills so agents catch this class of bug in future reviews.

#### When to create a new skill

Create a new skill when the lesson learned identifies a **distinct review domain** — a class of bug that:
1. Has its own recognition pattern (how you spot it in code)
2. Has its own methodology (how you systematically audit for it)
3. Is not already covered by an existing skill
4. Will recur in other parts of the codebase or in other codebases

#### When to update an existing skill

Update an existing skill when the lesson learned is a **new case or refinement** of a domain already covered. For example, adding a new "sibling pair" example to `review-sibling-branch-symmetry` or a new "identity verification" pattern to `review-ghost-rows`.

#### Skill structure

New skills go in the skills directory alongside existing ones. Follow the established format:

1. **Frontmatter**: `name` and `description` (with trigger phrases)
2. **Title and summary**: One-paragraph description of what the skill detects
3. **When to Use**: Bullet list of trigger conditions
4. **Core Principle**: Bold one-sentence principle that captures the fundamental insight
5. **Methodology**: Phased review process with tables
6. **Finding Format**: Template for structured findings
7. **What NOT to Flag**: Exclusions to prevent false positives
8. **Severity Calibration**: Table mapping conditions to severity levels

#### Separating by domain

Each skill should cover one review domain. If the lessons learned span multiple domains (e.g., both a data-lifecycle issue and a code-structure issue), create separate skills for each. Domain boundaries:

| Domain | Scope | Example skills |
|--------|-------|---------------|
| Data lifecycle | Rows getting stuck, accumulating, or losing terminal states | `review-ghost-rows` |
| Code structure | Asymmetric branches, missing parallel handling | `review-sibling-branch-symmetry` |
| Concurrency | Race windows, read-modify-write gaps | `review-race-conditions` |
| Branch coverage | Untested orchestration branches | `review-consistency-coverage` |
| API contracts | Response shape mismatches, missing error handling | (create when needed) |
| Auth/authz | Permission checks missing on sibling endpoints | (create when needed) |

## Output Format

When the workflow is complete, produce a structured summary with all four phases:

```
## Phase 1: Verify and Fix
[Brief description of what was found, confirmed, and fixed]
[List of changes: file, what changed, why]

## Phase 2: Proof of Completeness
[Table: reviewer point → change → location]
[Scope check: files changed, nothing extraneous]

## Phase 3: Lessons Learned
**Why it matters**: [production impact]
**Structural pattern**: [what allowed the bug]
**Earlier detection**: [how to catch it next time]

## Phase 4: Skills Created/Updated
[Skill name → what it covers → file path]
```

## What This Skill Does NOT Cover

- **Disagreeing with review feedback.** If the feedback is wrong, note the disagreement in Phase 1 Step 2 and adjust — but this skill is about addressing feedback, not debating it. If the feedback is fundamentally misguided, escalate to the user rather than silently ignoring it.
- **Cosmetic review comments.** Formatting preferences, naming bikesheds, or style suggestions don't need the full 4-phase treatment. Apply them directly.
- **Review comments that are pure questions.** If the reviewer is asking for clarification rather than requesting a change, answer the question — don't run the fix workflow.
