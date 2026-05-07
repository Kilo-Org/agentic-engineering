---
name: review-ghost-rows
description: Use when reviewing code that reconciles internal database state with external systems (controllers, third-party APIs, queues, caches). Identifies rows that can get stuck in non-terminal states (e.g., 'running', 'pending', 'processing') because the external system has moved on and no code path will ever resolve them. Also identifies rows that reach a terminal state but record the wrong outcome because the external system evicted the real result before reconciliation could capture it. Produces actionable findings with the stuck condition, accumulation consequence, and fix pattern. Triggers on review of status polling, lifecycle reconciliation, instance reuse, external state sync, or any code where an internal row depends on an external system to reach a terminal state.
---

# Ghost Row Review

Review code for ghost rows — database records that get stuck in a non-terminal state because the external system they depend on has moved on. These rows accumulate silently over time, inflating counts in dashboards, breaking admin queries, and masking real operational state.

Also review for **phantom-terminal rows** — the inverse problem where a row *does* reach a terminal state, but records the wrong outcome (e.g., `'failed'` when the operation actually completed successfully) because the external system evicted the real result before reconciliation could capture it. See [The Phantom-Terminal Pattern](#the-phantom-terminal-pattern) below.

## When to Use

- Reviewing code that polls an external system (controller, API, queue) to determine the state of an internal DB row
- Reviewing reconciliation logic where an internal record tracks the lifecycle of an external resource
- Reviewing instance-reuse or resource-recycling flows where a new operation can replace an old one on the same external resource
- Auditing status-transition code for rows that depend on external events to reach terminal states
- Any code where a DB row stays in a non-terminal state (`running`, `pending`, `processing`, `provisioning`) and relies on a future external signal to resolve it
- Reviewing code that writes a fallback terminal state (e.g., `'failed'`) when the external system has no record — check whether the fallback is honest about the uncertainty and preserves existing partial data

## Core Principle

**If the external system can forget, replace, or move past the operation your row tracks, every code path that detects this divergence must terminate the row.** Returning early without persisting a terminal state is only safe when a concrete future event is guaranteed to resolve the row. If no such event exists, the row is a ghost — it will stay non-terminal forever.

## The Ghost Row Pattern

Ghost rows arise from a specific sequence:

```
1. Internal row created in non-terminal state (e.g., status = 'running')
2. External system is the source of truth for when the operation completes
3. External system moves on (instance reused, process replaced, state evicted, TTL expired)
4. Reconciliation code detects the mismatch but does NOT persist a terminal state
5. Row stays non-terminal forever — no future event will resolve it
```

The critical question for each reconciliation branch is: **after this branch executes, is there a concrete future event that will move this row to a terminal state?** If the answer is "no" or "only if conditions are exactly right," the row is at risk.

## The Phantom-Terminal Pattern

Phantom-terminal rows are the solved-but-lossy variant of ghost rows. The row reaches a terminal state (avoiding the ghost problem), but records an **incorrect outcome** because the external system already evicted the real result:

```
1. Internal row created in non-terminal state (e.g., status = 'running')
2. External system completes the operation (success or failure)
3. External system evicts the result (TTL expiry, memory limit, process restart)
4. Reconciliation code polls the external system, gets "no record" (e.g., hasRun: false)
5. Code correctly writes a terminal state (e.g., 'failed') to avoid a ghost row
6. But the real outcome was different — data fidelity is permanently lost
```

This is a **strict improvement** over ghost rows (the row doesn't stay stuck forever), but it creates data-accuracy problems:
- A run that actually succeeded appears as `'failed'` in the user's run history
- Operational dashboards over-count failures and under-count successes
- Users who triggered the race (e.g., clicked "cancel" just as a run finished) see misleading results

### How to Review for Phantom-Terminal Rows

When evaluating a "no record" / "evicted" branch in reconciliation code:

1. **Is the fallback terminal state honest about the uncertainty?** The status should indicate "outcome unknown" rather than asserting a definitive result. If the code writes `'failed'`, ensure it uses a **distinguishable sentinel** (e.g., a distinct output message like `[run state unavailable: ...]`) so downstream consumers can tell "failed because outcome unknown" from "failed because the process crashed."

2. **Is the limitation documented?** The function's docstring should explain that the fallback terminal state does not necessarily reflect the actual outcome — it means the real result was evicted from the external system. This prevents future readers from assuming the code is wrong and "fixing" it incorrectly.

3. **Can a re-poll recover the real outcome?** Sometimes "no record" is transient (controller restart, temporary eviction). If the external system supports durable result storage, consider a single retry before falling back. If the external system's eviction is permanent (fire-and-forget, in-memory-only state), document that a re-poll cannot help.

4. **Does the branch preserve existing partial data?** If the row already has partial output or progress from a previous poll (while the run was still active), the fallback persist should keep it (`row.output ?? SENTINEL`), not overwrite unconditionally. Partial real data is more valuable than the sentinel message.

5. **Is the limitation symmetric across sibling functions?** If `getStatus` has this limitation, `cancel` likely does too. Both should document it and both should use the same sentinel conventions.

## Review Methodology

### Phase 1: Identify External-State Dependencies

Scan the changed files for rows whose lifecycle depends on an external system. Look for:

| Signal | Example |
|--------|---------|
| Status polling functions | `getRunStatus()`, `checkJobState()`, `pollProvisioningStatus()` |
| External API calls in reconciliation paths | `controller.getStatus()`, `api.getJobResult()`, `queue.peek()` |
| Timestamp correlation | Comparing `row.started_at` with `external.startedAt` to verify identity |
| Instance/resource ID matching | Checking whether the external resource still corresponds to the internal row |

For each dependency, identify the non-terminal states the row can be in and what external event is supposed to resolve each one.

### Phase 2: Map Reconciliation Branches

For each reconciliation function, enumerate every branch that handles an external-state response. Build a table:

| External response | Row state | What code does | Row reaches terminal? | Future resolver exists? |
|---|---|---|---|---|
| External has no record at all | Non-terminal | ? | ? | ? |
| External has a record with matching identity | Non-terminal | ? | ? | ? |
| External has a record with different identity (replaced/reused) | Non-terminal | ? | ? | ? |
| External has a terminal result with matching identity | Non-terminal | ? | ? | ? |
| External is unreachable (timeout/error) | Non-terminal | ? | ? | ? |

Fill in columns 3-5 for every intersection. Any row where column 4 is "No" and column 5 is "No" is a ghost row bug.

### Phase 3: Check for Identity Verification

A common source of ghost rows is **assuming the external record corresponds to the internal row without checking identity**. Identity verification patterns:

| Pattern | Reliability |
|---------|------------|
| Timestamp correlation by instant (`Date.parse(row.started_at) === Date.parse(external.startedAt)`) | Good — catches instance reuse without false mismatches from equivalent timestamp text (`+00:00` vs `Z`) |
| Explicit ID correlation (`row.external_job_id === external.jobId`) | Best — unambiguous binding |
| Implicit assumption (same user + same instance = same operation) | Dangerous — breaks on instance reuse |
| No identity check at all | Broken — any external response is assumed to be "ours" |

When identity verification fails (mismatch detected), the code must handle it as a "moved on" case, not silently return unchanged.

### Phase 4: Evaluate the "Moved On" Branch

This is the branch the reviewer cares most about. When the external system has moved on (identity mismatch, record evicted, resource replaced), check:

1. **Does the branch compare identity by semantic value, not raw text?** Timestamp identity must normalize to instants (for example, `Date.parse`) before comparison; equivalent text forms like `+00:00` and `Z` must not create false "moved on" detections.
2. **Does the branch persist a terminal state?** If not, the row is stuck forever.
3. **Is the terminal state appropriate?** Usually `failed` or `lost` — the outcome is unknown, but the row must stop being non-terminal.
4. **Is there a distinct message/reason?** Operational tooling needs to distinguish "failed because the process crashed" from "failed because the controller moved on." Use a distinct output/reason string.
5. **Does the branch complete the timestamp?** A terminal row without `completed_at` will confuse duration calculations.
6. **Does the branch preserve existing partial data?** If the row already has partial output or progress, the terminal persist should keep it (use `row.output ?? DEFAULT_MESSAGE`, not overwrite unconditionally).

### Phase 5: Audit Sibling Branches

Ghost row bugs cluster. If one "moved on" case is unhandled, check every other branch in the same function and its siblings (e.g., if `getRunStatus` has the bug, check `cancelRun` too). The same external-state check often appears in:

- The read/poll path (e.g., `getStatus`)
- The cancel/abort path (e.g., `cancelRun`)
- The cleanup/reconciliation path (e.g., `reconcileStaleRuns`)

All paths need the same terminal-state treatment for the "moved on" case. Cancel/abort paths also need a same-run terminal branch: if the external system reports the matching operation is already `completed`, `failed`, or `cancelled`, persist that terminal status before attempting cancellation rather than forwarding a cancel request that will be rejected and leave the row non-terminal.

### Phase 6: Evaluate Test Coverage

For each "moved on" branch, check whether a test exists that:

1. Creates a row in a non-terminal state with a specific identity marker (e.g., `startedAt: T1`)
2. Configures the external system to return a record with a different identity (e.g., `startedAt: T2`)
3. Calls the reconciliation function
4. Asserts the return value shows a terminal state
5. Asserts the DB row was persisted as terminal with the correct reason/message

If the test asserts the row stays non-terminal, that is testing the bug, not the fix.

### Phase 7: Estimate Accumulation Rate

Ghost rows are silent individually — the damage comes from accumulation. Estimate:

- **How often does the trigger occur?** Instance reuse, job replacement, TTL eviction
- **How many rows per occurrence?** Usually 1, but batch operations can ghost many rows at once
- **Is there a cleanup job?** A background reconciliation that catches up? If not, accumulation is unbounded
- **What queries are affected?** Dashboards showing "in-progress" counts, admin tools filtering by non-terminal status, billing calculations for active usage

## Finding Format

```
### Ghost row: [condition that leaves row stuck]

**Function**: `functionName` in `path/to/file.ts:LINE`

**Stuck condition**: [e.g., "row is 'running', controller reports hasRun: true with a different startedAt"]

**Why it's stuck**: [e.g., "the controller has moved on to a newer run — no future poll will ever return a matching startedAt for this row"]

**Accumulation**: [how often this happens — e.g., "every time an instance is reused for a new CLI run"]

**Impact**: [what breaks — e.g., "dashboard in-progress count never decreases, admin queries show ghosts"]

**Fix**: Persist terminal state (e.g., `status: 'failed'`) with a distinct reason message. Preserve any existing partial data on the row.

**Sibling check**: [list other functions with the same external-state check — e.g., "cancelRun at line N has the same !isControllerStatusForRun branch"]

**Suggested test**:
- Setup: create row in non-terminal state with identity marker A
- Configure external: return record with identity marker B (different from A)
- Call: `functionName({ ... })`
- Assert return: terminal state with distinct reason
- Assert DB: row persisted as terminal, partial data preserved
```

### Phantom-Terminal Finding Format

```
### Phantom-terminal: [condition that records wrong outcome]

**Function**: `functionName` in `path/to/file.ts:LINE`

**Trigger**: [e.g., "controller reports hasRun: false because the run completed and was evicted before the cancel/poll arrived"]

**What's recorded**: [e.g., "'failed' with sentinel output, even though the run may have completed successfully"]

**Data impact**: [e.g., "user sees 'failed' in run history for a run that actually succeeded; failure counts inflated"]

**Mitigations present**:
- [ ] Distinguishable sentinel output (can filter "outcome unknown" from real failures)
- [ ] Limitation documented in docstring
- [ ] Partial data preserved (`row.output ?? SENTINEL`, not unconditional overwrite)
- [ ] Sibling functions have symmetric documentation

**Mitigations missing**: [list any unchecked items above]

**Suggested test**:
- Setup: create row in non-terminal state, write partial output to the row
- Configure external: return "no record" / evicted response
- Call: `functionName({ ... })`
- Assert: row persisted as terminal with partial output preserved (not overwritten by sentinel)
```

## What NOT to Flag

- **Rows with a guaranteed future resolver.** If a background cron job will catch and terminate stale rows within a bounded time, the reconciliation branch returning unchanged is acceptable — document the cron dependency in a comment.
- **Rows in terminal states.** If the row is already `completed`, `failed`, `cancelled`, etc., it cannot become a ghost.
- **Transient external unavailability.** If the external system is just temporarily unreachable (timeout, 503), returning unchanged and retrying on the next poll is correct. The ghost risk is when the external system is reachable but has structurally moved on.
- **Read-only paths.** Functions that only read and return state without any persist path cannot create ghost rows (though they may return stale data — that's a different concern).

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Ghost rows accumulate on a routine operation (instance reuse, job replacement) with no cleanup job. Dashboard counts, admin queries, or billing calculations are affected. |
| **Medium** | Ghost rows accumulate on an infrequent operation (rare edge case) or a cleanup job exists but runs on a long interval (hours/days). Phantom-terminal rows record wrong outcomes on a routine operation without a distinguishable sentinel. |
| **Low** | Ghost rows are possible in theory but the trigger condition is extremely rare or the affected queries are not user/admin-facing. Phantom-terminal rows have all mitigations in place (sentinel, docs, partial data preserved) — the limitation is documented and operationally distinguishable. |

Focus review time on high-severity findings where ghost rows accumulate on routine operations. For phantom-terminal findings, severity depends on whether the mitigations (sentinel, docs, partial data) are in place — a documented, distinguishable limitation is low severity; an undocumented one that silently corrupts history is medium.
