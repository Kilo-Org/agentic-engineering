---
name: review-sibling-branch-symmetry
description: Use when reviewing code with multiple branches that handle structurally parallel conditions — same external check, same error shape, same recovery need — but one or more branches are missing the handling that their sibling has. Identifies asymmetric treatment across branches within a function and across sibling functions (e.g., getStatus and cancelRun both check the same condition but only one handles it). Triggers on review of multi-branch reconciliation, status-checking, error-handling, or any code where two or more conditions represent "the same shape of problem" but receive different treatment.
---

# Sibling Branch Symmetry Review

Review code for asymmetric branch handling — cases where two or more branches represent the same shape of problem but receive different treatment. When one branch correctly handles a failure case (persists state, logs, returns an error), its structural sibling should almost certainly do the same thing. An asymmetry is either a bug or needs an explicit comment explaining why the asymmetry is intentional.

## When to Use

- Reviewing code with multiple conditional branches that check related conditions against the same external system
- Reviewing functions that have an "X not found" branch alongside an "X found but wrong" branch
- Reviewing sibling functions (same file, same pattern) that both check the same condition but handle it differently
- Auditing error-handling paths for completeness after one path was fixed or improved
- Reviewing sibling routes or handlers that consume the same boundary shape but normalize, validate, sanitize, or narrow it differently
- Any code where a reviewer notices "this branch handles it, why doesn't that branch?"

## Core Principle

**Structurally parallel conditions need structurally parallel handling.** When two branches represent different manifestations of the same underlying problem (e.g., "the external system has no record" vs. "the external system has a different record"), they need the same recovery action. An asymmetry between them is a strong signal that one branch was written (or fixed) without considering its sibling.

## The Asymmetry Pattern

```
// Branch A: external system has no record → HANDLED
if (!externalStatus.hasRecord) {
  await persistFailure(row, 'lost');
  return terminalResult;
}

// Branch B: external system has a different record → NOT HANDLED (bug)
if (!isRecordForRow(row, externalStatus)) {
  return { status: 'running' };  // ← same problem, different treatment
}
```

Branch A and Branch B are siblings: they both detect that the external system cannot provide a terminal state for this row. Branch A persists a failure. Branch B silently returns unchanged. The asymmetry is the bug.

## Review Methodology

### Phase 1: Identify Sibling Branches Within Functions

Scan each function for sequential conditional checks against the same data source. Sibling branches share:

| Property | How to recognize |
|----------|-----------------|
| Same input data | Both branches check the same external response or the same row fields |
| Same underlying problem | Both mean "this row will not get a terminal state from the external system" or "this request cannot proceed" |
| Same expected recovery | The row needs the same kind of cleanup, the caller needs the same kind of signal |

Common sibling pairs:

| Branch A | Branch B | Same problem? |
|----------|----------|--------------|
| External has no record (`!hasRun`) | External has a different record (identity mismatch) | Yes — external cannot resolve this row |
| Resource not found (404) | Resource found but belongs to different owner (403) | Yes — this request has no valid target |
| Config key missing (`undefined`) | Config key present but invalid format | Yes — config is unusable |
| Auth token expired | Auth token for wrong user/scope | Yes — auth is invalid |
| Parent record deleted | Parent record reassigned to different owner | Yes — parent relationship is broken |

### Phase 2: Check Handling Symmetry

For each pair of sibling branches, compare what they do:

| Dimension | Branch A | Branch B | Symmetric? |
|-----------|----------|----------|------------|
| Persists terminal state? | ✓/✗ | ✓/✗ | ? |
| Returns terminal result to caller? | ✓/✗ | ✓/✗ | ? |
| Includes distinct reason/message? | ✓/✗ | ✓/✗ | ? |
| Sets completion timestamp? | ✓/✗ | ✓/✗ | ? |
| Preserves existing partial data? | ✓/✗ | ✓/✗ | ? |
| Has test coverage? | ✓/✗ | ✓/✗ | ? |

Any ✓/✗ mismatch between siblings is a finding. The branch with less handling is the one that needs fixing, and the branch with more handling is the template for the fix.

### Phase 3: Identify Sibling Functions

Sibling branches also exist across functions. When two functions in the same file or module check the same condition, they need parallel handling. Common sibling function pairs:

| Function A | Function B | Shared condition |
|-----------|-----------|-----------------|
| `getStatus()` | `cancel()` | Both check external-system identity match |
| `create()` | `update()` | Both validate input against the same schema |
| `provision()` | `deprovision()` | Both check resource existence |
| `enqueue()` | `dequeue()` | Both verify queue state |

Search for the same helper function call or the same conditional pattern appearing in multiple exported functions. If Function A handles the condition with full recovery but Function B returns early without recovery, that is a cross-function asymmetry.

### Phase 4: Check Boundary Normalization Symmetry

When sibling branches, routes, or functions consume the same external or boundary shape, compare their normalization and defensive guards.

Boundary shapes include:

- RPC return values
- Webhook payloads
- Third-party API responses
- Database rows loaded through different query paths
- Discriminated unions crossing serialization boundaries
- Error objects crossing worker, RPC, process, or network boundaries

If one sibling defensively narrows, validates, unwraps, sanitizes, or normalizes the boundary value, sibling consumers of the same shape should usually do the same or call a shared helper.

Asymmetry to flag:

| Sibling A | Sibling B | Risk |
|-----------|-----------|------|
| Checks `isRecord(response) && typeof response.conflict === 'string'` | Checks `'conflict' in response` directly | Malformed primitive throws instead of returning controlled error |
| Validates `error.code` before mapping it | Assumes `error.code` is a string | Bad error shape maps inconsistently or crashes |
| Handles `null`/unknown RPC variants | Assumes only known object variants | Future/old RPC implementations fail differently by route |
| Sanitizes third-party payload fields | Passes sibling payload fields through directly | Same upstream drift is safe in one path and unsafe in another |
| Personal/org routes translate an upstream 409/code into typed application errors | Admin/internal route calls the same client and lets the raw upstream error bubble | Operators see generic failures for the same actionable conflict users see clearly |

Why it matters: boundary drift and serialization quirks usually affect all sibling consumers of the same upstream shape. If only one sibling is hardened, malformed or future variants produce inconsistent behavior: one path returns a controlled error while another throws, leaks details, or reports the wrong status.

Preferred fix: use the same guard in each sibling branch, or extract a small local helper when two or more siblings need identical boundary normalization. When multiple routes call the same client method, audit every route family (personal, organization, admin, background/internal) for the same upstream status/code mapping and add parallel tests for each exposed route.

### Phase 5: Distinguish Intentional vs. Accidental Asymmetry

Not every asymmetry is a bug. Some are intentional:

| Reason | How to verify |
|--------|--------------|
| Branch B cannot persist (read-only path) | Function signature and DB access pattern confirm no write capability |
| Branch B has a different caller contract | The caller explicitly handles the non-terminal return and retries |
| Branch B is a temporary state with a guaranteed resolver | A cron job, background worker, or retry loop will catch it. Verify the resolver exists and covers this case |
| Branch B was intentionally left for a future iteration | A `// TODO` comment explains the gap |

If the asymmetry is intentional, the code should have a comment explaining why. If there is no comment and no structural reason, the asymmetry is accidental.

### Phase 6: Evaluate Test Symmetry

Test coverage for sibling branches should also be symmetric. For each sibling pair:

1. If Branch A has a test, Branch B should have a parallel test with the same assertion structure
2. If Branch A's test asserts a DB persist + terminal return, Branch B's test should assert the same
3. If one sibling has been fixed (e.g., from returning unchanged to persisting failure), check that the test was updated to assert the new behavior — a test asserting the old buggy behavior is itself a bug

### Phase 7: Produce Findings

For each asymmetry, produce a finding with:

1. **The siblings**: Which branches or functions are structurally parallel
2. **The asymmetry**: What Branch A does that Branch B doesn't (or vice versa)
3. **Why they're parallel**: What underlying problem or boundary shape they share
4. **The fix template**: Branch A's handling, adapted for Branch B (different reason message, same persist/return pattern, or same boundary guard)
5. **Cross-function check**: If the fix applies to a sibling function too

## Finding Format

```
### Asymmetric handling: [Branch A description] vs. [Branch B description]

**Location**: `functionName` in `path/to/file.ts:LINE_A` and `LINE_B`

**Branch A** (handled): [what it does — e.g., "persists 'failed' with lost-run message, returns terminal result"]
**Branch B** (unhandled): [what it does — e.g., "returns { status: 'running' } without persisting"]

**Same underlying problem**: [why they're siblings — e.g., "both detect that the external system cannot provide a terminal state for this row"]

**Fix**: Apply Branch A's pattern to Branch B with a distinct reason message, or reuse the same boundary normalization guard/helper.

**Cross-function check**: [e.g., "cancelRun() at line N has the same Branch B pattern — apply the same fix there"]

**Suggested test**:
- Setup: [precondition for Branch B]
- Call: `functionName({ ... })`
- Assert: [same assertion structure as Branch A's test, adapted for Branch B's condition]
```

## What NOT to Flag

- **Branches with genuinely different semantics.** If Branch A means "permanent failure" but Branch B means "temporary unavailability, retry later," different handling is correct.
- **Read-only vs. read-write paths.** A read-only function returning stale data is not the same as a read-write function failing to persist. Different capabilities justify different handling.
- **Already-documented intentional asymmetry.** If a comment explains why one branch doesn't need the same handling, trust it unless the explanation is wrong.
- **Trivial branches with no side effects.** If neither branch persists anything or affects state, asymmetry in return shape is a style concern, not a correctness concern.
- **Different trust boundaries.** If Branch A consumes external data and Branch B consumes a locally constructed value with static type guarantees, Branch B may not need the same defensive guard.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | The unhandled sibling causes data to get stuck (ghost rows), go missing (silent data loss), or be misreported (incorrect status returned to user). The handled sibling proves the team already knows recovery is needed. |
| **Medium** | The unhandled sibling returns incorrect data to the caller but does not cause persistent state corruption. The next retry or poll will self-correct. Boundary normalization is asymmetric, so malformed or future upstream values produce inconsistent controlled-error vs throw behavior. |
| **Low** | The asymmetry is cosmetic (different log levels, different error messages for the same outcome) or affects only internal tooling with no user impact. |

Focus on high-severity findings where the handled sibling already demonstrates the correct recovery pattern and the unhandled sibling causes persistent state corruption.
