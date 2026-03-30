# Playwright Screenshot Test Template

This is the full template for the Playwright test file. Read this when you're ready to write the test in Phase 3.

## Table of Contents

- [Structure overview](#structure-overview)
- [API mocking patterns](#api-mocking-patterns)
  - [tRPC batch routes](#trpc-batch-routes)
  - [REST endpoints](#rest-endpoints)
  - [GraphQL](#graphql)
- [Full template](#full-template)
- [Before-screenshot technique](#before-screenshot-technique)

## Structure overview

The test file has three concerns:

1. **Mock the API** so real React components render with realistic data (no backend needed)
2. **Capture screenshots** at mobile (375×812) and desktop (1280×800)
3. **Assert overflow** to quantify the fix (`scrollWidth <= clientWidth`)

## API mocking patterns

Use `page.route()` to intercept network requests. The pattern depends on the backend framework. Read the app's API types/router definitions to build accurate mock data — incorrect shapes cause runtime errors or empty renders.

### tRPC batch routes

tRPC sends batch requests with procedure names encoded in the URL path, separated by commas. Each response item wraps data in `{ result: { data: ... } }`.

```typescript
const TRPC_MOCKS: Record<string, unknown> = {
  'router.procedure1': { /* match the return type */ },
  'router.procedure2': { /* match the return type */ },
};

function mockApi(page: import('@playwright/test').Page) {
  return page.route('**/api/trpc/**', async route => {
    const url = new URL(route.request().url());
    const procedures = url.pathname.replace('/api/trpc/', '').split(',');
    const batch = procedures.map(proc => {
      const data = TRPC_MOCKS[proc];
      return data !== undefined ? { result: { data } } : { result: { data: null } };
    });
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(batch),
    });
  });
}
```

If a procedure isn't in the mock map, return `{ result: { data: null } }` — this prevents infinite loading spinners from queries that never resolve.

### REST endpoints

```typescript
function mockApi(page: import('@playwright/test').Page) {
  return page.route('**/api/**', async route => {
    const url = new URL(route.request().url());
    const mocks: Record<string, unknown> = {
      '/api/status': { status: 'running', id: 'abc' },
      '/api/config': { theme: 'dark' },
    };
    const data = mocks[url.pathname];
    if (data) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(data),
      });
    } else {
      await route.fulfill({ status: 404, body: '{}' });
    }
  });
}
```

### GraphQL

```typescript
function mockApi(page: import('@playwright/test').Page) {
  return page.route('**/graphql', async route => {
    const body = JSON.parse(route.request().postData() || '{}');
    const mocks: Record<string, unknown> = {
      GetStatus: { data: { status: { state: 'running' } } },
    };
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(mocks[body.operationName] || { data: null }),
    });
  });
}
```

## Full template

Adapt the `mockApi` function to match the app's API framework (see patterns above). Replace `/your-route` and `'text=Some visible text'` with the actual route and a landmark element that proves the page loaded.

```typescript
import { test, expect } from '@playwright/test';

// --- Insert mockApi function and mock data here ---

// Mobile (375×812)
test.describe('Mobile layout (375×812)', () => {
  test.use({ viewport: { width: 375, height: 812 } });
  test.beforeEach(async ({ page }) => { await mockApi(page); });

  test('no horizontal overflow', async ({ page }) => {
    await page.goto('/your-route');
    await page.waitForSelector('text=Some visible text');
    const { scrollWidth, clientWidth } = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }));
    expect(scrollWidth).toBeLessThanOrEqual(clientWidth);
  });

  test('screenshot: after fix', async ({ page }) => {
    await page.goto('/your-route');
    await page.waitForSelector('text=Some visible text');
    await page.screenshot({
      path: 'tests/e2e/screenshots/mobile-after.png',
      fullPage: true,
    });
  });

  test('screenshot: before fix (reverted classes)', async ({ page }) => {
    await page.goto('/your-route');
    await page.waitForSelector('text=Some visible text');

    // See "Before-screenshot technique" section below
    await page.evaluate(() => {
      // Revert each CSS fix — target elements by role, class pattern, or data-testid
      // Example: remove truncate from a long-text element
      const el = document.querySelector('.truncate');
      if (el) el.className = el.className.replace('truncate', '').replace(/min-w-0/g, '');

      // Example: revert flex-col stacking back to flex-row
      const btns = document.querySelector('[class*="flex-col"][class*="sm:flex-row"]');
      if (btns) (btns as HTMLElement).className = 'flex flex-wrap items-center gap-2';
    });

    await page.screenshot({
      path: 'tests/e2e/screenshots/mobile-before.png',
      fullPage: true,
    });

    // Verify the reverted state actually overflows
    const { scrollWidth, clientWidth } = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }));
    expect(scrollWidth).toBeGreaterThan(clientWidth);
  });
});

// Desktop (1280×800)
test.describe('Desktop layout (1280×800)', () => {
  test.use({ viewport: { width: 1280, height: 800 } });
  test.beforeEach(async ({ page }) => { await mockApi(page); });

  test('screenshot: desktop', async ({ page }) => {
    await page.goto('/your-route');
    await page.waitForSelector('text=Some visible text');
    await page.screenshot({
      path: 'tests/e2e/screenshots/desktop.png',
      fullPage: true,
    });
  });
});
```

## Before-screenshot technique

The "before" screenshot is tricky because the fix is already applied in the source code. The approach: render the real page with the fixed code, then use `page.evaluate()` to strip the CSS fixes from the live DOM. This works because:

1. The real React components render with real styling (no JIT issues, no missing classes)
2. Reverting a few class names on the DOM is fast and targeted
3. The Playwright overflow assertion proves the reverted state actually breaks

The alternative — checking out old code, rebuilding, screenshotting — is slow, fragile, and risks dependency issues. The `page.evaluate()` approach takes seconds and produces a faithful reproduction.

To write the revert logic, look at your `git diff` and invert each class change. For example:
- You added `truncate` → remove `truncate`
- You changed `flex` to `flex flex-col sm:flex-row` → revert to `flex`
- You added `overflow-x-auto` → remove `overflow-x-auto`

Target elements using CSS selectors that match the fixed classes (e.g., `[class*="truncate"]`, `[role="tablist"]`).
