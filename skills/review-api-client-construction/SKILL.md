---
name: review-api-client-construction
description: Use when reviewing code that introduces or modifies an HTTP/REST client module — files containing fetch, axios, got, or similar calls to external APIs. Identifies missing timeouts, unsafe URL interpolation, silent env-var defaults, unnecessary headers, and absent test coverage. Triggers on review of new API client files, SDK wrappers, payment integrations, or any module that constructs HTTP requests to third-party services.
---

# API Client Construction Review

Review new or modified HTTP client modules for construction hygiene — the class of bugs that arises from building a REST client without a systematic checklist. These bugs are invisible in happy-path manual testing and surface as hangs, security holes, silent misconfiguration, or production incidents in deployed environments.

## When to Use

- Reviewing a PR that adds a new HTTP/REST client module (fetch, axios, got, undici, ky)
- Reviewing code that wraps a third-party API (payment processors, SaaS integrations, internal microservices)
- Reviewing SDK or client wrappers that construct URLs, set headers, and handle authentication
- Auditing existing API client code during refactors
- Any module that interpolates user-supplied IDs into URL paths and attaches credentials

## Core Principle

**Every new HTTP client is a trust boundary.** It sends credentials to an external system, interpolates untrusted input into URLs, and blocks on network I/O. Each of these concerns has a known failure mode that must be addressed at construction time, not discovered in production.

## Review Checklist

Run through each item for every HTTP client module in the PR. Items are ordered by severity.

### 1. Request Timeout / AbortSignal

**Check:** Does every `fetch()` (or equivalent) call include a timeout mechanism?

A fetch with no timeout will wait indefinitely if the external API hangs. This blocks user-facing operations, exhausts connection pools, and can cascade into service-wide outages.

| Pattern | Status |
|---------|--------|
| `signal: AbortSignal.timeout(30_000)` | Safe |
| Wrapper applies timeout to all requests by default | Safe |
| axios instance with `timeout` config | Safe |
| Bare `fetch(url, { ... })` with no signal or timeout | Unsafe — hangs indefinitely |

**Fix:** Add `signal: AbortSignal.timeout(ms)` to every fetch call, or apply it in a shared request wrapper so no call site can omit it.

### 2. Path Traversal on Interpolated IDs

**Check:** Are user-supplied IDs interpolated directly into URL paths without validation?

A value like `../../admin/something` in an ID parameter alters the request path while the org's API key is still attached. This is a path traversal attack on the external API.

```typescript
// UNSAFE: id is interpolated with no validation
const url = `${baseUrl}/cards/${cardId}/transactions`;

// SAFE: reject IDs containing path-traversal characters
function assertSafeId(id: string, name: string): void {
  if (/[\/\\]|\.\./.test(id)) {
    throw new Error(`${name} contains invalid characters`);
  }
}
```

**Fix:** Add an `assertSafeId()` guard (or equivalent) that rejects IDs containing `/`, `\`, or `..`. Apply it to every ID parameter before URL interpolation.

### 3. Silent Environment Variable Defaults

**Check:** What happens when a required env var (API key, base URL) is missing or empty?

Two failure modes to look for:

| Pattern | Problem |
|---------|---------|
| `const API_KEY = process.env.API_KEY ?? ''` at module level, with some functions checking and others not | Inconsistent — unchecked paths silently use empty key or wrong URL |
| `baseUrl()` falls through to production URL when env var is missing | Misconfigured staging silently hits production APIs |
| Empty API key produces a valid-looking request that the external API rejects with a generic 401 | Hard to debug — no clear error message at the source |

**Fix:** Either (a) read env vars inside functions and throw immediately if missing, or (b) have a single initialization guard that all code paths must pass through. Never silently default to a production URL or empty credential.

### 4. Module-Level Environment Variable Capture

**Check:** Are env vars read once at module import time (`const API_KEY = process.env.API_KEY`) rather than at call time?

Module-level capture causes two problems:

1. **Test interference** — tests that set `process.env.API_KEY` after import get the stale value
2. **Runtime reconfiguration** — env var changes (e.g., secret rotation) require a full process restart

**Fix:** Read from `process.env` inside functions, or use a lazy getter that reads on first access and can be reset in tests.

### 5. Content-Type on Bodyless Requests

**Check:** Is `Content-Type: application/json` set on every request, including GETs and DELETEs with no body?

Setting Content-Type on bodyless requests is a protocol violation (RFC 9110 Section 8.3). Some proxies, CDNs, and APIs reject or mishandle these requests. It also signals that headers were copy-pasted without consideration.

**Fix:** Only set `Content-Type` when `body` is present. A shared request wrapper can handle this:

```typescript
const headers: Record<string, string> = {
  'Authorization': `Bearer ${apiKey}`,
};
if (body !== undefined) {
  headers['Content-Type'] = 'application/json';
}
```

### 6. Unit Test Coverage

**Check:** Does the new client module have unit tests?

A new API client module needs tests that mock the HTTP layer and verify:

| What to test | Why |
|-------------|-----|
| URL construction for each endpoint | Catches typos, incorrect path segments, missing IDs |
| Auth header presence on every request type | Catches credential omission on specific methods |
| Error handling (4xx, 5xx, network errors) | Catches silent swallowing of failures |
| Empty/missing API key guard | Proves the guard works before deployment |
| Timeout behavior | Proves the timeout is actually attached |
| ID validation (path traversal rejection) | Proves the guard rejects malicious input |

**Fix:** Add tests that mock `fetch` (or use `msw`, `nock`, etc.) and assert on the constructed request — URL, headers, method, body, signal presence.

## Review Methodology

### Phase 1: Identify Client Modules

Scan the PR for files that construct HTTP requests to external services. Common locations:

- `**/client.ts`, `**/api-client.*`, `**/sdk.*`
- `**/integrations/**`, `**/services/**`, `**/lib/external/**`
- Any file importing `fetch`, `axios`, `got`, `ky`, `undici`, or `node-fetch`

### Phase 2: Run the Checklist

For each client module, work through all 6 checklist items. Record which items pass and which have findings.

### Phase 3: Check for Shared Request Wrapper

If the module has a shared `request()` or `callApi()` function that all endpoints use, check whether the wrapper enforces the checklist items centrally. A well-designed wrapper eliminates entire categories of bugs:

| Wrapper responsibility | Eliminates |
|----------------------|------------|
| Attaches `AbortSignal.timeout()` | Item 1 (timeout) |
| Validates IDs before interpolation | Item 2 (path traversal) |
| Reads and validates env vars at call time | Items 3-4 (env var handling) |
| Conditionally sets Content-Type | Item 5 (bodyless headers) |

If there is no shared wrapper and each endpoint constructs its own request, flag this as an additional finding — it multiplies the surface area for every checklist item.

### Phase 4: Produce Findings

For each checklist failure, produce a finding using the format below.

## Finding Format

```
### Missing: [checklist item name]

**File**: `path/to/client.ts:LINE`

**What's wrong**: [specific observation — e.g., "fetch() on line 42 has no AbortSignal"]

**Risk**: [consequence — e.g., "request hangs indefinitely if external API is unresponsive"]

**Fix**: [concrete fix — e.g., "add signal: AbortSignal.timeout(30_000) to the fetch options"]
```

## What NOT to Flag

- **Internal service calls behind a service mesh** with mesh-level timeouts and retries. The mesh handles timeout/retry; the client doesn't need its own.
- **One-shot scripts or CLI tools** that run interactively. Indefinite fetch is acceptable when a human is watching.
- **GraphQL clients** using established libraries (Apollo, urql) that handle timeout and headers internally.
- **Test files** that intentionally construct requests without guards for testing purposes.
- **Existing client code unchanged by the PR** unless the reviewer is doing a full audit.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Missing timeout (service hangs under load), missing path traversal guard (security), silent production URL fallback (misconfigured staging hits prod). |
| **Medium** | Module-level env var capture (test/rotation issues), missing unit tests (regression risk), Content-Type on bodyless requests (protocol violation, intermittent proxy issues). |
| **Low** | Style issues in header construction, minor inconsistencies in error message formatting, missing tests for trivial getter endpoints. |

Focus review time on high-severity findings. A new client module with no timeout and no ID validation is a blocking review comment. Missing tests are a strong non-blocking comment.
