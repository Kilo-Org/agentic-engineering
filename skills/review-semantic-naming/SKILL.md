---
name: review-semantic-naming
description: Use when reviewing code that introduces or modifies variable names, column names, function names, or boolean flags where the literal meaning of the name may diverge from runtime behavior. Identifies names that count more or fewer things than implied, functions that mutate when the name suggests a pure transform, booleans that are true in more or fewer cases than the name suggests, and status fields whose values cover different states than named. Triggers on review of counters, metrics columns, functions with both mutation and return value, boolean flags, status enums, or any code where a downstream consumer would misinterpret behavior by trusting the name.
---

# Semantic Naming Review

Review code for names whose literal meaning diverges from what the code actually does at runtime. These are not style issues -- they are latent bug generators. The code works today because current callers happen to use the value correctly, but the misleading name sets a trap for future developers, monitoring systems, and code reviewers who trust the name to understand data flow.

## When to Use

- Reviewing code that introduces or renames a counter, metric, or database column
- Reviewing functions that both mutate arguments and return a value
- Reviewing boolean variables or flags whose name implies a narrower (or broader) condition than the code enforces
- Reviewing status fields or enums where the named states do not match the actual conditions that produce them
- Reviewing persisted audit logs or event records where a human-readable `message` carries variable details that should live in structured metadata
- Any code where a future consumer reading only the name would make incorrect assumptions about the value's meaning

## Core Principle

**A name is a contract with every future reader.** When a counter named `failure_count` increments on success paths too, it is an `attempt_count` wearing a misleading label. When a function named `syncForStorage` mutates its argument in place, the name promises a pure transform it does not deliver. The damage is not in the current code -- it is in every future consumer that trusts the name.

## Review Methodology

### Phase 1: Identify Names with Semantic Claims

Scan the changed files for names that make an implicit claim about behavior:

| Name pattern | Implicit claim | Example |
|---|---|---|
| `*_count`, `*Count`, `num_*` | Counts exactly the thing named | `failure_count` claims to count failures only |
| `is_*`, `has_*`, `should_*`, `can_*` | Boolean is true exactly when the named condition holds | `isReady` claims the resource is fully ready |
| `*_status`, `*State` | Value corresponds to the named lifecycle | `provisioning_status` claims to reflect provisioning |
| Verb-noun function names | Function does what the verb says to the noun | `syncForStorage` claims to sync (not mutate) |
| `get*`, `fetch*`, `compute*`, `prepare*` | Pure read/transform, no side effects | `getUpdatedState` claims no mutation |
| `update*`, `apply*`, `set*` | Mutation, caller expects side effects | `applyPatch` claims to mutate in place |

### Phase 2: Trace Producers -- What Actually Happens

For each name identified in Phase 1, trace every code path that **writes** the value (or executes the function). Answer:

1. **Under what conditions is this value set/incremented/returned?** List every branch.
2. **Does the set of conditions match the name's claim?** If `failure_count` is incremented in both the success and catch branches, the name is wrong.
3. **Are there multiple producers?** If the same column is written by two different services or functions, check whether they all use it consistently with the same semantic.

Build a divergence table:

| Name | Name implies | Code actually does | Divergence |
|---|---|---|---|
| `auto_resume_failure_count` | Incremented only on failures | Incremented on every attempt (success and failure) | Yes -- should be `attempt_count` |
| `syncProviderStateForStorage` | Pure transform preparing data for storage | Mutates argument in place AND returns a patch | Yes -- name hides the mutation side effect |

### Phase 3: Trace Consumers -- Who Trusts the Name

A misleading name only matters if something reads it. For each divergence found in Phase 2, trace every **consumer**:

1. **Database queries**: Who reads this column? Dashboards, monitoring, alerting, admin tools?
2. **Downstream callers**: Who calls this function? Do they use only the return value, only the side effect, or both?
3. **Backoff/retry logic**: Does any calculation use the value as input where the semantic matters (e.g., exponential backoff based on a "failure" count that is really an attempt count)?
4. **Documentation/comments**: Do comments or docs repeat the misleading name's semantic?

A name with no consumers outside the immediate caller is low risk. A name read by dashboards, alerts, or cross-service queries is high risk.

### Phase 4: Check for Duplication

Misleading names compound when duplicated. Check whether:

- The same column name appears in multiple tables or services
- The same function pattern was copied to a sibling file
- A misleading boolean is checked in multiple unrelated modules

Each duplicate multiplies the blast radius of the semantic mismatch.

### Phase 5: Produce Findings

For each semantic divergence, produce a finding with:

1. **The name**: What it is and what it claims
2. **The divergence**: What the code actually does vs. what the name implies
3. **The consumers**: Who reads this value and would be misled
4. **The consequence**: What breaks when a consumer trusts the name
5. **The fix**: A more accurate name, or if renaming is too costly, a code comment that explicitly documents the actual semantic

## Finding Format

```
### Semantic mismatch: `name` in `path/to/file.ts:LINE`

**Name implies**: [what a reader would assume from the name alone]

**Code actually does**: [what the code does -- trace the specific branches]

**Consumers at risk**: [who reads this value -- dashboards, callers, retry logic, etc.]

**Consequence**: [what breaks when a consumer trusts the name -- e.g., inflated backoff, misinterpreted metrics, desynchronized state]

**Fix**: Rename to `accurate_name` / Add explicit doc comment clarifying actual semantic / Split function into pure transform + separate mutation
```

## What NOT to Flag

- **Style preferences.** This skill is not about camelCase vs snake_case, abbreviations, or naming conventions. Only flag names where the literal semantic meaning diverges from runtime behavior.
- **Imprecise but harmless names.** A variable named `data` is vague but not misleading -- no consumer will make incorrect assumptions based on it.
- **Names accurate at all current call sites.** If a function named `getX` truly is a pure getter everywhere it is called today and there is no indication it will be used differently, the name is fine even if theoretically someone could misuse it.
- **Internal-only locals with obvious scope.** A loop variable `i` named `count` inside a 5-line block where the increment logic is visible is not a semantic trap.
- **Names where the divergence is documented.** If a code comment directly above the name explains the actual semantic (e.g., `// This counts all attempts, not just failures`), the name is still imperfect but the trap is defused.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Name is on a persisted column, metric, or public API consumed by dashboards, alerting, cross-service queries, or backoff calculations. The semantic mismatch causes incorrect operational decisions or compounding errors. |
| **Medium** | Name is on a function or variable consumed by other modules. The mismatch could cause bugs if a new caller trusts the name, but current callers happen to use the value correctly. |
| **Low** | Name is misleading but scoped to a single file or function with few consumers. The mismatch is unlikely to cause bugs in practice but should be noted for future awareness. |

Focus review time on high-severity findings where the name is read by systems or people who have no reason to distrust it.
