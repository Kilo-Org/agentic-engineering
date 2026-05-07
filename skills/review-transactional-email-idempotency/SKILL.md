---
name: review-transactional-email-idempotency
description: Use when reviewing code that sends transactional emails, receipts, billing confirmations, webhook-triggered notifications, or post-commit emails with idempotency markers. Detects duplicate sends, missed sends, terminal skip ambiguity, recipient recomputation leaks, retry provenance bugs, and best-effort boundary failures. Triggers on transactional email, receipt email, confirmation email, email marker, idempotency marker, webhook recovery, duplicate payment recovery, after() email tasks, or notification sends after durable business events.
---

# Transactional Email Idempotency Review

Review transactional email flows for durable idempotency, retry correctness, recipient provenance, and best-effort isolation. These emails usually run after a payment, credit, subscription, or other durable business event has already committed, so the review must prove retries cannot duplicate, suppress, or misdirect user-facing notifications.

## When to Use

- Reviewing code that sends transactional emails, receipts, billing confirmations, subscription notifications, or payment confirmations
- Reviewing email sends triggered by Stripe/webhook handlers, duplicate payment recovery, background jobs, or `after()` callbacks
- Reviewing new or changed `transactional_email_log`, email marker, outbox, idempotency key, or notification log logic
- Reviewing recipient lookup for organization, team, billing-owner, admin, or multi-recipient transactional emails
- Reviewing retry/recovery paths that reconstruct an email after durable state already exists
- Reviewing tests for exactly-once or at-most-once email behavior

## Core Principle

**A transactional email send is part of the durable business event's consistency boundary, even when delivery is best-effort.** Once the payment, credit, or subscription row commits, every retry must be able to distinguish sent, intentionally skipped, retryable failure, and terminal failure without recomputing history into a different audience or payload.

## Methodology

### Phase 1: Identify The Durable Event

Map the email to the business event that makes it eligible to send.

| Question | What to capture |
|---|---|
| What committed first? | Payment row, credit transaction, subscription transition, audit event, invoice settlement |
| What uniquely identifies the event? | Stripe charge/invoice ID, credit transaction ID, subscription period, activation timestamp |
| What data belongs to the original event? | Amount, date, receipt URL, organization/user, plan, period, recipient eligibility |
| What retry paths exist? | Duplicate webhook, manual replay, background recovery, provider retry, queued task retry |

If the email can be recovered after the durable event exists, treat the durable event data as authoritative. Avoid rebuilding payload fields from current wall-clock time or mutable current state unless that is explicitly intended.

### Phase 2: Audit Marker Timing

Trace where the idempotency marker is written relative to every fallible step.

| Sequence | Risk | Expected structure |
|---|---|---|
| Provider metadata or receipt lookup before marker insert | Metadata outage leaves no marker and can duplicate later sends | Insert marker before nonessential metadata lookups |
| Recipient lookup before marker insert and outside `try` | DB/read failure escapes best-effort handling and can reject post-commit work | Put lookup inside protected block and define marker cleanup policy |
| Marker inserted after first successful recipient | Earlier recipients can receive duplicates if later send fails and retry runs | Insert one event marker before the recipient loop, or use per-recipient markers intentionally |
| Marker retained after all retryable sends fail | Retry is suppressed even though no one received the email | Clear marker for all-recipient retryable failures |
| Marker cleared after terminal recipient rejection | Terminal rejection is retried forever or repeatedly reported | Keep marker or per-recipient terminal state for terminal failures |

Review the catch block too. If a marker was inserted and a retryable pre-send failure occurs, the code must intentionally choose between clearing it for retry or retaining it to avoid duplicates. The choice must match the failure class.

### Phase 3: Classify Early Returns And Skips

Every early return after the durable event must be one of these states.

| State | Examples | Marker behavior |
|---|---|---|
| Duplicate/already handled | Existing marker for same event | Return without sending |
| Intentionally terminal skip | No eligible recipients, user opted out where opt-out is final for event, terminal validation rejection | Write/retain marker or explicit terminal skip record |
| Retryable skip | Provider unavailable, all recipient sends fail retryably, receipt lookup required but unavailable | Clear marker or avoid writing marker so recovery can retry |
| Unsafe ambiguous skip | Return before marker with no persisted reason | Flag as a bug |

No-recipient skips need special scrutiny. If recipient eligibility is recomputed on retry, returning without a marker can email historical payment details to users added after the original event. If no eligible recipients means “do not send for this event,” persist that terminal decision.

### Phase 4: Verify Recipient Provenance

For each recipient list, determine whether it is event-time or retry-time data.

| Pattern | Risk | Expected behavior |
|---|---|---|
| Organization owners/billing managers recomputed on duplicate webhook | New contacts receive old receipts or top-up details | Terminal no-recipient marker, event-time recipient snapshot, or documented retry-time policy |
| Multi-recipient send has one shared marker | One success suppresses retries for failed recipients | Accept only if at-most-one-email-per-event is the policy; otherwise use per-recipient markers |
| Deduping by email but marker keyed only by event | Role/email changes can alter recipient set on replay | Tests should prove intended behavior after membership changes |
| Invited/pending/inactive users included by helper reuse | Transactional details leak to non-eligible contacts | Filter active recipients at the send path or use a dedicated recipient helper |

When reviewing organization/team emails, check the recipient helper's source data and status filters. Recipient helpers used for UI member lists may include invited members, bots, inactive members, or roles that should not receive billing details.

### Phase 5: Verify Payload Provenance

Recovery sends should describe the original event, not the retry attempt.

| Field | Correct source |
|---|---|
| Purchase/payment date | Durable payment/credit row timestamp or provider event timestamp |
| Amount/credits/plan | Durable row or provider invoice/payment data tied to the idempotency key |
| Receipt URL | Provider object tied to original charge/invoice/payment intent |
| Organization/user identity | Durable row plus validation that it matches the requested recovery context |
| Email variant | Durable event metadata or route-specific explicit context, not inferred from mutable current settings unless intended |

Flag recovery branches that use `new Date()` for the purchase date, current organization settings for historical copy, or request parameters without cross-checking the existing durable row.

### Phase 6: Audit Tests

Transactional email tests should cover the orchestration path, not only template helpers.

| Scenario | Required assertions |
|---|---|
| First successful send | Durable event committed, marker written, email sent once |
| Duplicate/replay after marker | No duplicate send |
| Missing marker recovery | Email sends using original event data, marker written |
| Terminal no-recipient skip | Marker or terminal skip record written, no email sent |
| Recipient added after terminal no-recipient skip | Duplicate/replay still sends no email |
| All retryable recipient failures | Marker cleared or absent so retry can happen |
| Terminal recipient failures | Marker retained or terminal recipient state written |
| Pre-send lookup failure | Function resolves/logs as best-effort and marker cleanup matches retry policy |
| Cross-entity duplicate key mismatch | No email sent for the wrong user/org/entity; mismatch captured/logged |

Prefer tests that call the public payment/top-up/webhook orchestration function. A direct sender test is useful only when the public path cannot set up the failure cleanly.

## Finding Format

Use this structure for findings:

```markdown
### Transactional email idempotency: [short issue]

**Function**: `functionName` in `path/to/file.ts:LINE`

**Durable event**: [payment/credit/subscription row and idempotency key]

**Failure mode**: [duplicate send, missed send, wrong recipient, wrong date, unhandled best-effort rejection]

**Why it happens**: [marker timing, early return, retry-time recomputation, missing cross-check]

**Production impact**: [specific user/admin/billing consequence]

**Fix**: [marker timing / terminal skip state / payload provenance / recipient snapshot or policy]

**Suggested test**: [setup, call, assertions]
```

## What NOT to Flag

- Marketing or digest emails where duplicate delivery is acceptable and no payment/receipt details are included
- Pure template rendering changes with no send, marker, retry, or recipient-selection logic
- Best-effort emails that intentionally do not retry and have no duplicate recovery path, if the code clearly documents fire-and-forget behavior
- No-recipient skips where a persisted terminal marker, terminal skip row, or event-time recipient snapshot already prevents future recipient recomputation
- Shared markers for multi-recipient sends when the product policy is explicitly “at most one send attempt per event” and tests prove the chosen behavior

## Severity Calibration

| Severity | Criteria |
|---|---|
| **High** | Can send payment/receipt/billing details to the wrong user/org/contact, duplicate-charge-looking receipts, or suppress required billing confirmation indefinitely after committed payment |
| **Medium** | Can miss a non-critical transactional email, use wrong purchase date/amount context, or retry terminal failures noisily without leaking sensitive data |
| **Low** | Test coverage gap or unclear marker policy where current code appears safe but future changes could regress it |

Focus review time on marker timing, terminal skip ambiguity, and recipient provenance. These are the branches most likely to create privacy leaks or user-visible billing confusion.
