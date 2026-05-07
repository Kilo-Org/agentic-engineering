---
name: review-pii-deletion
description: Use when reviewing schema files or database migrations that add or modify tables with user-identifiable columns (user IDs, emails, IPs, device IDs, names, addresses). Checks whether the account deletion or anonymization flow covers the new data. Triggers on review of schema definitions, migration files, Drizzle schemas, Prisma schemas, or any DDL that introduces PII-bearing columns.
filePattern: "**/schema.ts,**/schema/**,**/migrations/**,**/drizzle/**,**/prisma/schema.prisma,**/migrate/**,**/db/schema*,**/*.sql"
---

# PII Deletion Coverage Review

Review schema changes for PII columns that are not covered by the account deletion/anonymization flow. When a new table or column stores user-identifiable data, the deletion function must be updated to anonymize it — otherwise deleted users' PII persists indefinitely, violating GDPR, CCPA, and similar regulations.

## When to Use

- Reviewing a PR that adds a new database table with columns referencing users or storing personal data
- Reviewing a migration that adds PII-bearing columns to an existing table
- Reviewing schema changes in Drizzle, Prisma, raw SQL migrations, or any ORM schema definition
- Auditing whether the account deletion flow covers all tables that store user-identifiable data

## Core Principle

**Every column that can identify a specific person must be anonymized when that person's account is deleted.** If a new table stores user IDs, emails, IPs, or any other personal identifier, the deletion function must cover it. A table that is not in the deletion flow is a compliance gap from the moment it is deployed.

## Review Methodology

### Step 1: Identify PII Columns in Changed Schema

Scan new or modified table definitions for columns whose names suggest user-identifiable data:

| Category | Column name patterns |
|----------|---------------------|
| Direct identifiers | `user_id`, `kilo_user_id`, `owner_id`, `created_by`, `email`, `phone`, `name`, `first_name`, `last_name`, `username`, `display_name` |
| Indirect identifiers | `ip`, `public_ip`, `ip_address`, `device_id`, `session_id`, `browser_fingerprint`, `user_agent` |
| Location data | `address`, `street`, `city`, `zip`, `postal_code`, `latitude`, `longitude`, `geo_location` |
| Other PII | `date_of_birth`, `ssn`, `tax_id`, `national_id`, `passport`, `license_number` |

Also check column comments, references, and foreign keys pointing to a users table — these indicate the row is user-scoped even if the column name is just `id` or `owner`.

**If no PII columns are found in the changed files, stop here.** Report "No PII columns detected in schema changes — nothing to review" and skip the remaining steps. Do not waste reviewer time.

### Step 2: Locate the Account Deletion Function

Search the codebase for the function that handles account deletion or anonymization. Common names:

- `softDeleteUser`, `deleteUser`, `deleteAccount`
- `anonymizeUser`, `anonymizeAccount`, `purgeUserData`
- `gdprDelete`, `handleDeletionRequest`

Also check for a dedicated file or module (e.g., `account-deletion.ts`, `user-cleanup.ts`, `gdpr.ts`).

### Step 3: Check Deletion Coverage

For each new table with PII columns, verify:

| Check | What to look for |
|-------|-----------------|
| Table is referenced in deletion function | The deletion function queries or updates the new table |
| Direct identifiers are anonymized | `user_id` / `email` set to a "deleted" sentinel value (e.g., `'deleted-<uuid>'`) or nulled |
| Indirect identifiers are nulled | `ip`, `device_id`, `session_id` set to `NULL` |
| Aggregate/analytics fields are preserved | Usage counts, timestamps, non-identifying metrics are NOT deleted — they have legitimate retention value |
| Audit timestamps are preserved | `created_at`, `updated_at`, `deleted_at` kept for audit trails |

### Step 4: Check Test Coverage

Verify that a test exists (or is added in the PR) that:

1. Creates a user with data in the new table
2. Calls the account deletion/anonymization function
3. Asserts that direct identifiers are set to the deleted sentinel or nulled
4. Asserts that indirect identifiers are nulled
5. Asserts that aggregate fields and audit timestamps are preserved

If no test exists for the new table's anonymization, flag it.

## Finding Format

```
### PII not covered by account deletion: [table_name].[column_name(s)]

**Table**: `table_name` in `path/to/schema.ts:LINE`

**PII columns**: [list columns and their category — e.g., "`kilo_user_id` (direct identifier), `public_ip` (indirect identifier)"]

**Deletion function**: `softDeleteUser` in `path/to/account-deletion.ts:LINE` (or "not found" if no deletion function exists)

**Gap**: [what is missing — e.g., "table not referenced in deletion function", "user_id anonymized but public_ip not nulled"]

**Fix**: Update the deletion function to:
- Set [direct identifiers] to the deleted sentinel value
- Set [indirect identifiers] to NULL
- Preserve [aggregate/analytics columns] unchanged

**Test needed**: Add a test that creates a user with a row in `table_name`, calls the deletion function, and asserts PII columns are anonymized while analytics fields are preserved.
```

## What NOT to Flag

- **Tables with no PII columns.** A table storing only system configuration, feature flags, or aggregate metrics with no user identifier does not need deletion coverage.
- **Tables already covered by the deletion function.** If the PR adds a table and the deletion function already handles it (in the same PR or existing code), no finding is needed.
- **Cascade deletes that already handle the table.** If the table has a foreign key with `ON DELETE CASCADE` to the users table, the rows are automatically removed — no separate anonymization needed. However, verify that hard-deleting user-scoped rows (vs. anonymizing) is acceptable for the use case.
- **Aggregate/analytics columns.** Do not flag retention of non-identifying counts, durations, or computed metrics. These should be preserved.
- **System-generated IDs.** A table's own primary key (`id`) or internal reference IDs that do not identify a person externally do not need anonymization.

## Severity Calibration

| Severity | Criteria |
|----------|----------|
| **High** | Direct identifiers (user ID, email, name, phone) in a new table with no deletion coverage. Compliance violation from day one. |
| **Medium** | Indirect identifiers (IP, device ID, session ID) in a new table with no deletion coverage. Lower re-identification risk but still a gap. |
| **Low** | Deletion function covers the table but misses one indirect identifier column, or test coverage exists but does not assert every PII column. |

Focus review time on high-severity findings. A new table with a `user_id` column and no deletion coverage is always worth flagging.
