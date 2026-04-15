---
name: review-race-conditions
description: Use when reviewing code that performs read-modify-write cycles, state transitions with async gaps, or database operations guarded by WHERE clauses that assume current state. Identifies race windows where concurrent actors (polling loops, webhooks, background workers, other requests) can mutate shared state between a read and a subsequent write. Produces actionable findings with the race window, consequence, and fix pattern. Triggers on review of database updates with state guards, async operations between SELECT and UPDATE, optimistic concurrency, cancellation flows, or any code where two actors can observe and mutate the same row.
---

# Race Condition Review

Review code for race windows — gaps between reading state and writing state where a concurrent actor can change the underlying data. These bugs are invisible in single-request testing and only manifest under real concurrency: polling loops, concurrent cancellations, webhook deliveries, or background workers hitting the same rows.

## When to Use

- Reviewing code that reads a DB row, performs async work (network call, external API), then updates the same row
- Reviewing state-transition logic where a WHERE clause assumes the row is still in the state that was read
- Reviewing cancellation or shutdown flows where multiple actors can race to finalize a resource
- Auditing flows with optimistic concurrency (version columns, timestamp guards)
- Reviewing mutexes, queues, or other serialized critical sections added to prevent double-start/double-submit races
- Any code where two request paths can observe and mutate the same row or resource

## Core Principle

**The state you read is stale the moment you use it.** Any async operation between a SELECT and an UPDATE creates a window where another actor can change the row. The review question is always: *what happens when that UPDATE affects zero rows because the WHERE clause no longer matches?*

## Review Methodology

### Phase 1: Map the Read-Modify-Write Cycles

For each function in the changed files, identify sequences where:

1. **Read**: A row or resource is fetched (SELECT, cache lookup, API call)
2. **Gap**: Async work happens — network call, external API, sleep, or even just `await`ing another DB query
3. **Write**: The same row is updated with a WHERE clause that assumes the state from step 1

Draw the timeline:

```
  t0: SELECT row WHERE id = X         → row.status = 'running'
  t1: await callExternalAPI(...)       ← RACE WINDOW: another actor can change row
  t2: UPDATE row SET status = 'done'
      WHERE id = X AND status = 'running'  → 0 rows updated if status changed
```

The gap between t0 and t2 is the race window. The wider the gap (more async work), the more likely a race.

### Phase 1b: Review Serialization Scope

When code uses a mutex, queue, per-resource lock, Durable Object serialization, or any other exclusive section to close a race, review both **whether it serializes enough** and **whether it serializes too much**.

The critical section should usually contain only the state transition that races:

1. Re-check the shared state inside the lock (`activeRun?.status`, row status, version, etc.)
2. Mutate or reserve the shared state inside the same lock (`activeRun = run`, `UPDATE ... RETURNING`, insert reservation row)
3. Exit the lock before doing slow, user-controlled, or unrelated work when possible

**Good lock scope:** parse/validate request outside the lock, then lock around `if (activeRun is running) return 409` and `activeRun = newRun`.

**Bad lock scope:** lock around body reading, JSON parsing, schema validation, network calls, large file reads, or other work that does not need exclusive access. This causes head-of-line blocking: an invalid or slow request can delay a valid request even though it can never win the race.

Do not over-shrink the lock either. If process spawning or external allocation can fail before the shared state is reserved, either keep the reservation and rollback inside the lock, or reserve a transitional state (`starting`, `creating`, `pending`) that makes concurrent requests return the correct conflict while cleanup handles failures.

### Phase 2: Identify Concurrent Actors

For each race window, enumerate who else might touch the same state:

| Actor | How it arrives | What it does |
|-------|---------------|-------------|
| Polling loop (UI) | Periodic GET/tRPC query | Reads status, may persist terminal state from external system |
| Cancel request | User action | Reads status, calls external cancel, marks row cancelled |
| Webhook/callback | External system push | Delivers terminal state, persists completion |
| Background worker | Cron/alarm/queue | Reconciles stale rows, marks lost runs as failed |
| Concurrent user request | Parallel HTTP request | Same operation on same resource (retry, double-click) |

If two actors from this table can reach the same write within the same race window, there is a race condition.

### Phase 3: Evaluate the Write Guard

Check what happens when the UPDATE affects zero rows. This is the critical question.

**Safe patterns** (the code already handles the race):

| Pattern | Why it's safe |
|---------|--------------|
| `UPDATE ... WHERE status = 'running' RETURNING id` + check `rows.length` | Detects the race, can return a distinct result |
| Idempotent write (SET status = X regardless of current state) | Converges to correct state no matter who wins |
| Row-level lock (`SELECT ... FOR UPDATE`) within a transaction | Serializes access, no race window exists |
| Version column (`WHERE version = N`, retry on zero rows) | Explicit optimistic concurrency |
| Narrow critical section that re-checks and reserves shared state | Prevents double-winners without blocking unrelated work |

**Unsafe patterns** (the code ignores the race or over-serializes unnecessarily):

| Pattern | What goes wrong |
|---------|----------------|
| `UPDATE ... WHERE status = 'running'` without checking row count | Silently no-ops; caller reports success when nothing changed |
| Read → async gap → write without any guard | Write may overwrite a concurrent actor's more-recent state |
| Assuming the external API result is still valid after the gap | External state may have changed again between the API call and the persist |
| Returning success without verifying the write landed | Caller acts on a lie (e.g., reports "cancelled" when the row is actually "completed") |
| Locking around request parsing or validation | Slow/invalid user input causes avoidable head-of-line blocking for valid requests |
| Locking around external calls when only local reservation needs exclusivity | One slow dependency serializes unrelated attempts and amplifies latency/failure blast radius |

### Phase 4: Evaluate Test Coverage

Race condition tests follow a specific pattern: **simulate the concurrent mutation in the test setup, then verify the function handles it.**

For each race window, check whether a test exists that:

1. Creates the initial state (e.g., row in `'running'`)
2. **Directly mutates the row in the DB** to simulate the concurrent actor (e.g., `UPDATE SET status = 'completed'` before calling the function, or between the function's internal read and write)
3. Calls the function under test
4. Asserts the function's return value reflects the race (e.g., `cancelled: false` instead of `cancelled: true`)
5. Asserts the DB row is in the correct final state (the concurrent actor's state wins, not the function's stale assumption)

The direct DB mutation in step 2 is the key technique. It's deterministic, doesn't require actual concurrency, and precisely simulates the race window.

For lock/queue fixes, also check for tests that prove both sides of the serialization contract:

1. Concurrent valid attempts produce exactly one winner and one conflict
2. Failed or rejected attempts do not stall the queue forever
3. Invalid or malformed requests are rejected before entering the critical section when they do not need exclusive state
4. Slow work outside the state transition does not block later requests from observing the correct conflict state

### Phase 5: Produce Findings

For each race window, produce a finding with:

1. **The window**: Which read and write, with what gap between them
2. **The concurrent actor**: Who else can mutate this state during the gap
3. **The consequence**: What happens when the write silently no-ops or overwrites
4. **The fix**: Which safe pattern to apply (RETURNING + row count check, idempotent write, version column, row-level lock, or narrower critical section)
5. **The test**: Concrete setup/call/assert for simulating the race

For over-broad locks/queues, produce a finding with:

1. **The protected state**: What shared state actually needs serialization
2. **The over-serialized work**: Body parsing, validation, external call, file I/O, etc.
3. **The consequence**: Head-of-line blocking, slow-client amplification, avoidable latency, or queue starvation risk
4. **The fix**: Move non-state-transition work outside the critical section while preserving the in-lock re-check and reservation
5. **The test**: Demonstrate invalid/slow work does not delay valid requests from reaching the conflict/success path

## Finding Format

```
### Race window: [read] → [gap] → [write]

**Function**: `functionName` in `path/to/file.ts:LINE`

**Window**: SELECT at line N, async gap (external API call at line M), UPDATE at line P

**Concurrent actor**: [who — polling loop, cancel request, webhook, etc.]

**What happens**: [consequence — silent no-op, stale overwrite, incorrect return value, etc.]

**Fix pattern**: [RETURNING + row count / idempotent write / version column / FOR UPDATE]

**Suggested test**:
- Setup: create row in state A
- Simulate race: UPDATE row SET status = B directly in DB
- Call: `functionName({ ... })`
- Assert return: [reflects the race — e.g., cancelled: false]
- Assert DB: [row remains in state B, not overwritten]
```

For over-broad serialization findings, use:

```
### Over-broad critical section: [serialized work]

**Function**: `functionName` in `path/to/file.ts:LINE`

**Protected state**: [state that actually races — e.g., `activeRun`]

**Over-serialized work**: [body parsing, validation, network call, file I/O, etc.]

**What happens**: [head-of-line blocking or queue starvation consequence]

**Fix pattern**: Move non-racing work before/after the lock; keep the in-lock state re-check and reservation.

**Suggested test**:
- Setup: create a slow/invalid request and a valid concurrent request
- Call: issue both requests in an order that would expose head-of-line blocking
- Assert: invalid request fails independently, valid request reaches success/conflict promptly, and the queue still accepts later attempts
```

## What NOT to Flag

- **Single atomic operations** with no async gap (e.g., a single UPDATE with a RETURNING clause and no preceding SELECT). These have no race window.
- **Read-only paths** that don't write back. A SELECT followed by a return is fine — staleness is the caller's problem.
- **Serialized access** behind a mutex, queue, or Durable Object single-threaded guarantee. If concurrency is structurally impossible, there is no race. Still review whether the serialized critical section is unnecessarily broad and causes head-of-line blocking.
- **Eventually-consistent designs** where temporary staleness is acceptable by design (e.g., a cache that will be refreshed on the next poll). Only flag these if the staleness window causes data corruption, not just stale reads.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Race causes data corruption: a write overwrites a more-recent state, or a silent no-op causes the caller to report an incorrect result that the user acts on (e.g., "cancelled" when still running). |
| **Medium** | Race causes a stale return value but no data corruption. The next poll or retry will self-correct. Over-broad serialization lets slow/invalid user-controlled work delay valid operations on the same resource. |
| **Low** | Race window exists but is extremely narrow (no async gap, microsecond window) or the consequence is benign (e.g., logging an outdated status). Over-broad serialization exists but only wraps cheap, bounded, trusted work. |

Focus review time on high-severity findings. Medium findings deserve a comment noting the window exists. Low findings can be omitted unless the reviewer is doing a thorough audit.
