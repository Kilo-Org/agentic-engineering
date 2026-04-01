# UI Fix with Playwright Screenshots Skill

A comprehensive skill for diagnosing and fixing UI/layout issues while generating draft PRs with visual evidence through automated Playwright screenshots.

## Features

- **Interactive & Autonomous Modes**: Choose between collaborative fixing or fully automated workflow
- **Cross-Viewport Testing**: Captures screenshots at both mobile and desktop viewports
- **Visual Evidence**: Before/after screenshots hosted on GitHub for PR documentation
- **Tailwind CSS Focus**: Specialized in fixing responsive layout issues
- **Draft PR Generation**: Creates PRs with embedded screenshots without committing images

## Files

- `SKILL.md` - Complete skill definition with diagnostic workflows
- `references/compose-screenshots.py` - Image composition utility for side-by-side comparisons
- `references/playwright-template.md` - Detailed Playwright test template and patterns
- `README.md` - This documentation file

## Usage

This skill is triggered when users:
- Report UI bugs with screenshots showing broken layouts
- Need mobile/desktop responsive fixes
- Want before/after visual evidence in PRs
- Encounter Tailwind CSS responsive issues
- Request layout overflow fixes

Keywords: "fix this on mobile", "layout is broken", "take a screenshot", "create a PR with screenshots"

## Key Features

### Diagnostic Capabilities
- Reads component trees to identify layout issues
- Compares user reports against rendered layouts
- Identifies common mobile overflow patterns
- Analyzes Tailwind responsive class usage

### Fix Patterns
- Minimal Tailwind class changes for targeted fixes
- Responsive breakpoint adjustments (sm:, md:, lg:)
- Overflow handling with `overflow-x-auto` and `min-w-0`
- Flex layout corrections for mobile stacking

### Screenshot Automation
- Playwright test generation with API mocking
- Before/after screenshot capture at multiple viewports
- Automatic image upload to GitHub draft releases
- Side-by-side image composition for visual comparison

### PR Integration
- Draft PR creation with embedded screenshots
- Images hosted on GitHub without repository commits
- Detailed descriptions linking before/after states
- Clean separation of code changes from assets

## Workflow Modes

### Interactive Mode (Recommended)
1. Diagnose and apply CSS fixes
2. Show `git diff` for user approval
3. Wait for feedback and iterate on fixes
4. Proceed to screenshots only after approval
5. Generate draft PR with final results

### Autonomous Mode
1. Complete end-to-end pipeline without stops
2. Diagnose → Fix → Screenshot → Upload → PR
3. Best for well-defined, straightforward issues

## Dependencies

### Required Tools
- **Playwright**: For automated screenshot capture
- **Python**: For image composition utilities
- **GitHub CLI**: For PR and release management

### Installation
```bash
npm install playwright
pip install pillow
```

## Common Fix Patterns

| Problem | Solution |
|---------|----------|
| Horizontal overflow | `min-w-0 truncate` on text, `min-w-0` on flex parents |
| Tab/nav overflow | `overflow-x-auto` on scrollable containers |
| Cramped mobile layout | `flex-col sm:flex-row` responsive stacking |
| Button wrapping | `flex-col gap-2 sm:flex-row sm:flex-wrap` |

## Best Practices

1. Always start with interactive mode for complex layouts
2. Apply minimal changes - avoid unnecessary refactoring  
3. Test fixes across multiple viewport sizes
4. Verify screenshot quality before PR creation
5. Include detailed descriptions of changes made
6. Clean up temporary files after PR generation

## Troubleshooting

- **Missing screenshots**: Verify Playwright test runs without errors
- **Upload failures**: Check GitHub authentication and repository access
- **Layout still broken**: Try additional responsive classes or different approach
- **Image composition errors**: Ensure Python dependencies are installed