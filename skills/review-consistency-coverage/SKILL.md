---
name: review-consistency-coverage
description: Use when reviewing code that contains state-transition logic, orchestration functions, or consistency branches (e.g., polling, caching, sync, reconciliation). Identifies untested branches in functions that decide whether to persist, skip, transform, or short-circuit based on runtime conditions. Also triggers on composite payload validation where one invalid derived field could reject an entire payload of otherwise valid data (blast-radius bugs), on post-commit side-effect chains where optional work can prevent required follow-up work, and on retry/recovery paths that rebuild user-facing payloads from wall-clock time instead of durable original event timestamps. Produces actionable findings with concrete test descriptions. Triggers on review of status polling, run lifecycle, cache invalidation, distributed state sync, webhook after-callbacks, payment/email retry recovery, or any function that coordinates multiple helpers behind conditional logic.
---

# Consistency Branch Coverage Review

Review code for untested consistency branches — conditional logic in orchestration functions that decides whether to persist state, skip work, transform data, or short-circuit. These branches are where correctness bugs compose, and they are routinely missed when only the helpers they call are tested in isolation.

## When to Use

- Reviewing a PR that adds or modifies state-transition logic (status polling, run lifecycle, cache sync, reconciliation)
- Reviewing orchestration functions that coordinate multiple helpers behind conditional branches
- Auditing test coverage for functions that decide *whether* to call a side-effecting operation, not just testing the operation itself
- Any function that matches the pattern: read state, call external system, branch on result, optionally persist
- Reviewing webhook/background `after()` callbacks or post-commit workflows where multiple side effects are sequenced after the durable state change
- Reviewing retry/recovery paths that reconstruct emails, receipts, audit entries, webhooks, or other user-facing payloads after durable state was already committed

## Core Principle

**Testing the helpers is not testing the orchestration.** A pure function like `shouldPersist(row, status)` can have full unit coverage, but the `if (shouldPersist(...)) { await persist(...) }` integration in the calling function is a separate branch that needs its own test. The composition — the `if` + the `await` + the return shape — is where bugs hide.

## Review Methodology

### Phase 1: Identify Orchestration Functions

Scan the changed files for functions that:

1. **Read state** from a database, cache, or external system
2. **Branch** on that state (early returns, conditional calls, timestamp comparisons)
3. **Optionally persist** or **skip persistence** based on the branch
4. **Return different shapes** depending on which branch executed

These are orchestration functions. Common patterns:

| Pattern | Example |
|---------|---------|
| Status polling | `getRunStatus()` — reads DB row, calls controller, branches on terminal/running/lost/mismatch |
| Cancellation | `cancelRun()` — checks current state, conditionally issues cancel, handles races |
| Cache invalidation | `refreshEntry()` — reads cache, checks staleness, conditionally fetches and persists |
| Reconciliation | `syncRecord()` — compares local vs remote, branches on drift, optionally updates |
| Lifecycle management | `provisionResource()` — checks existing state, branches on idempotency, conditionally creates |

### Phase 2: Enumerate Branches

For each orchestration function, enumerate every distinct execution path. A branch is any point where the function's behavior diverges based on a condition. Map each branch to what it does:

| Branch condition | Expected behavior | Side effect |
|---------|---------|---------|
| Row not found | Return empty/null result | None |
| Row already terminal | Return stored state | None — must NOT call external system |
| External system says "not found" | Persist failure state, return terminal | DB write |
| External system timestamp mismatch | Return current row state | None — must NOT persist stale data |
| External system says "still active" + timestamps match | Return pass-through of external state | None |
| External system says "terminal" + timestamps match | Persist terminal state, return it | DB write |
| Race condition (row changed between read and write) | Return stale-safe result | None — write was no-op |
| Optional post-commit side effect fails | Log/capture the failure and continue | Required follow-up side effects still run |

Not every function has all of these. The point is to be exhaustive for the specific function under review.

#### Composite Payload Validation Blast Radius

When a schema validates a composite object (checkin payloads, telemetry bundles, status reports), check whether one invalid field causes the entire payload to be rejected. If the payload carries independent data streams (disk stats + CPU stats + network stats), validation failure on one stream should not silently drop all streams.

Also check **derived value edge cases**: when a field is computed (e.g., `total - available`), the computation can produce values outside the schema's allowed range (negative numbers, `NaN`, `Infinity`). A `Math.max(0, ...)` clamp or returning `null` when the derivation is nonsensical prevents a single bad field from cascading into a full-payload rejection.

| Branch condition | Expected behavior | Side effect |
|---------|---------|---------|
| Derived field produces out-of-range value (e.g., negative bytes) | Clamp or null the field; persist remaining valid data | Partial write — valid fields persisted, invalid field omitted or clamped |
| Schema rejects entire composite payload due to one invalid field | Should NOT reject — validation blast radius must be scoped to the invalid field | Silent data loss of all co-located valid data |

#### Post-Commit Side-Effect Blast Radius

When a workflow commits durable state and then runs several follow-up side effects, classify the side effects by business criticality. Optional bonus/promo/analytics/reconciliation work must not be awaited in a way that prevents required user-facing or operationally required follow-up work, especially in webhook handlers where the provider may not retry after the HTTP response has already succeeded.

Look for patterns like:

| Sequence | Risk | Expected structure |
|----------|------|--------------------|
| Commit payment/credit row, then `after(async () => { await optionalBonus(); await requiredEmail(); })` | Optional failure suppresses required notification with no provider retry | Wrap optional step in its own catch/log block, or run required step in a separately protected block |
| Post-commit workflow awaits analytics before idempotency marker/send | Analytics outage suppresses durable marker or send | Analytics best-effort; marker/send isolated |
| Background job processes one user's optional cleanup before required terminal-state update | Cleanup failure leaves state stale | Required state transition first or protected from cleanup failure |

Tests for this class should inject or mock the optional step to throw, then assert the required later side effect still occurs and any durable marker/state for that side effect is written.

#### Retry Recovery Temporal Provenance

When a retry, replay, or recovery branch detects that durable state already exists, check whether any user-facing payload is rebuilt from the current wall-clock time instead of the original committed event time. Recovery sends should describe the payment, transaction, or state transition that already happened, not the retry attempt.

Look for patterns like:

| Sequence | Risk | Expected structure |
|----------|------|--------------------|
| Duplicate payment webhook finds existing transaction, then sends receipt email with `new Date()` | Delayed Stripe replay shows a purchase date days after the user paid | Load `credit_transactions.created_at`, provider payment timestamp, or equivalent durable timestamp and pass it to the send path |
| Outbox recovery rebuilds audit/event payload from retry time | Audit trail appears to record when recovery ran, not when the business event occurred | Persist or reload the business event timestamp before emitting recovered payload |
| Idempotent retry reuses original amount/id but regenerates date/status metadata | User support and reconciliation tools see mixed original/retry provenance | Treat idempotency identity, amount, and timestamp as one provenance bundle from durable state |

Tests for this class should insert the already-committed durable row with an old timestamp, trigger the duplicate/recovery branch, and assert the emitted payload contains the original timestamp rather than the current retry time.

### Phase 3: Audit Existing Tests

For each branch identified in Phase 2, check whether a test exists that:

1. **Sets up the precondition** (e.g., row in a specific state, external system returning a specific response)
2. **Exercises the branch** (calls the orchestration function with those inputs)
3. **Asserts the return value** matches the expected shape for that branch
4. **Asserts the side effect** (or absence of one) — e.g., DB row was/wasn't updated, external system was/wasn't called

A test that only checks the return value but not the side effect is incomplete. A test that checks a helper in isolation but not the orchestration function is not coverage for the orchestration branch.

When a PR's purpose is to fix a race, conflict, idempotency, reconciliation, or state-transition bug, the test suite must prove the fix directly. Regression tests that only cover error translation at an outer layer are not sufficient if the core changed branch is a controller queue, lock, Durable Object return variant, guarded DB update, reconciliation decision, or other state-transition point.

### Phase 4: Check Testability

If untested branches exist, check whether the function is testable without spinning up real external dependencies. Look for:

- **Injection seams**: Can the external dependency be passed as a parameter? (e.g., `getControllerStatus?: (userId, instanceId) => Promise<Status>`)
- **Consistency with siblings**: If a sibling function (same file, same pattern) already has an injection seam, the function under review should too.
- **Mock-free testability**: Prefer injection over mocking. If the function hardcodes `new Client()`, the fix is adding an optional parameter, not adding jest.mock.

### Phase 5: Produce Findings

For each untested branch, produce a finding with:

1. **The branch**: Which condition is untested (e.g., "controller returns `hasRun: false`")
2. **Why it matters**: What breaks if this regresses (e.g., "stale `running` rows accumulate, UI never shows failure")
3. **The test**: A concrete description of what the test should set up, call, and assert
4. **Testability prerequisite**: If the function needs an injection seam added first, say so explicitly and point to the sibling that already has the pattern

## Exhaustiveness Mode

Use this mode when the user asks whether tests are exhaustive, whether coverage is sufficient, or when a PR adds tests for orchestration/state-transition logic. In this mode, do not only report production correctness bugs. Produce a coverage matrix for every changed orchestration branch, including branches whose implementation currently appears correct.

For each changed branch, classify coverage as:

| Coverage | Meaning |
|----------|---------|
| **Direct** | A test sets up this exact branch, calls the public orchestration path, and asserts both return value and side effect / absence of side effect. |
| **Indirect** | A test exercises nearby behavior but does not prove this exact branch or side effect. |
| **Missing** | No test proves this branch. |
| **Not Needed** | Branch is trivial, unreachable in production, or duplicate of an already tested path with no behavioral difference. |

Required matrix columns:

| Function | Branch / condition | Expected behavior | Side effect | Coverage | Test file | Gap |
|----------|--------------------|-------------------|-------------|----------|-----------|-----|

Report missing coverage as findings even when production code appears correct, but calibrate severity as test-risk:

| Test-risk severity | Criteria |
|--------------------|----------|
| **High** | Missing test for concurrency guard, persistence-vs-skip decision, terminal state transition, conflict/idempotency behavior, queue/lock recovery, or guarded DB update where the caller's return value depends on whether the write landed. |
| **Medium** | Missing test for boundary normalization, fallback messages, sibling route symmetry, or malformed external response handling. |
| **Low** | Missing test for defensive guards or trivial fallback behavior. |

Do not treat "no production bug found" as "coverage is exhaustive." If the user asks specifically about test exhaustiveness, return the matrix and gaps even if the final merge recommendation is still approve.

Examples of branches that require direct tests:

- A mutex or queue added to serialize concurrent starts: test two concurrent starts produce one success and one conflict.
- A queue designed not to stall after rejection: test a failed or rejected attempt followed by a successful attempt.
- A Durable Object method returning `{ conflict }` instead of throwing: test each conflict-producing branch at the DO layer, not only at HTTP/platform layers.
- Sibling web routes translating the same upstream conflict: test personal, organization, and admin variants symmetrically, or explicitly document why one is not exposed.
- A guarded DB update with `WHERE status = 'running'`: test the zero-row/no-op case if the caller's return value depends on whether the write landed.
- A boundary guard that accepts only a normalized return shape: test malformed or future-shaped boundary values when the guard is newly added to prevent crashes or inconsistent errors.
- A composite payload validated by a single schema (e.g., checkin with disk + CPU + network): test that one field producing an out-of-range derived value (negative bytes, NaN) does not cause the entire payload to be rejected, silently dropping all other valid data.
- A derived field with arithmetic that can go out of range (e.g., `usedBytes = totalBytes - availableBytes` where `avail > total`): test the edge case to confirm the value is clamped or nulled rather than violating the schema constraint.
- A retry/recovery email path for an already-committed payment or transaction: test that the duplicate branch uses the original row's created timestamp, not `new Date()` at retry time.

## Finding Format

Structure each finding as:

```
### Untested branch: [condition]

**Function**: `functionName` in `path/to/file.ts:LINE`

**What happens if this regresses**: [concrete consequence — stale rows, misreported state, silent data loss, etc.]

**Suggested test**:
- Setup: [precondition — e.g., "create a running row, configure controller to return hasRun: false"]
- Call: `functionName({ ...params, getControllerStatus: async () => ({ hasRun: false, ... }) })`
- Assert return: [expected return shape]
- Assert side effect: [expected DB state or mock call count]

**Testability**: [ready to test / needs injection seam — point to sibling pattern if applicable]
```

## What NOT to Flag

- **Helpers with full unit coverage** that are called by a tested orchestration path. If `shouldPersist()` has its own tests and the orchestration function's `if (shouldPersist(...))` branch is tested end-to-end, the helper coverage is sufficient.
- **Error handling for infrastructure failures** (network timeouts, DB connection errors) unless the function has explicit retry/fallback logic for them.
- **Happy-path-only gaps** when the function is simple CRUD with no branching. This skill targets conditional orchestration, not basic persistence.
- **Trivially derivable branches** where the test would be identical to an existing test with one field changed and no behavioral difference.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Untested branch controls whether data is persisted or skipped. Regression causes stale/incorrect state that propagates to users. |
| **Medium** | Untested branch controls a return shape difference. Regression causes incorrect UI display but no data corruption. |
| **Low** | Untested branch is a defensive guard (e.g., row-not-found early return) that is unlikely to regress but has no coverage. |

Focus review time on high-severity findings. Low-severity findings can be mentioned but shouldn't block.
