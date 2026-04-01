# Monthly PR Authorship Analysis Skill

A comprehensive skill for analyzing pull request contributions from the prior calendar month, with special focus on identifying real human contributors behind bot-created PRs.

## Features

- **Automated Date Calculation**: Automatically determines prior month date ranges
- **Bot PR Detection**: Identifies and analyzes bot-created PRs to find real contributors
- **Commit History Analysis**: Examines commit authorship behind PR merges
- **Statistical Reporting**: Provides detailed contributor rankings and team metrics
- **GitHub CLI Integration**: Uses native GitHub API for accurate data retrieval

## Files

- `SKILL.md` - Complete skill definition with analysis workflows
- `README.md` - This documentation file

## Usage

This skill is triggered when users ask about:
- Monthly PR analysis and contribution reports
- "PRs from last month" or "prior month's PRs"  
- Monthly team productivity statistics
- Finding real contributors behind bot PRs
- Monthly contributor rankings
- Team performance for completed months

## Key Features

### Automated Time Range Calculation
- Calculates prior month start and end dates automatically
- Handles month boundaries and leap years correctly
- Uses bash date utilities for reliable date arithmetic

### Comprehensive Data Collection
- Retrieves all merged PRs from the prior month
- Fetches PR metadata (title, author, merge date, body)
- Verifies complete data collection vs API limits
- Handles large datasets with proper pagination

### Bot PR Analysis
- Identifies common bot accounts (`app/kilo-code-bot`, `kilo-code-bot[bot]`, etc.)
- Analyzes commit histories to find real human authors
- Maps bot PRs back to their actual contributors
- Provides transparency into automated PR workflows

### Statistical Analysis
- Ranks contributors by PR count and impact
- Calculates team productivity metrics
- Identifies most active contributors
- Provides monthly contribution summaries

## Methodology

### 1. Date Range Calculation
```bash
# Automatic prior month calculation
PRIOR_MONTH_START=$(date -d "$(date +%Y-%m-01) -1 month" +%Y-%m-01)
PRIOR_MONTH_END=$(date -d "$(date +%Y-%m-01) -1 day" +%Y-%m-%d)
```

### 2. Data Collection
```bash
# Complete PR dataset retrieval
gh pr list --state merged --search "merged:>=$PRIOR_MONTH_START merged:<=$PRIOR_MONTH_END" \
    --json number,title,author,mergedAt,body --limit 1000
```

### 3. Bot Detection
- Scans PR authors for known bot patterns
- Analyzes commit histories for bot-authored PRs
- Identifies real contributors behind automated PRs

### 4. Reporting
- Generates contributor rankings
- Provides PR count statistics
- Highlights significant contributions
- Formats results for easy reading

## Dependencies

### Required Tools
- **GitHub CLI (`gh`)**: For API access and authentication
- **Bash utilities**: For date calculations and text processing
- **jq**: For JSON processing and analysis

### Authentication
Requires GitHub CLI authentication with repository access:
```bash
gh auth login
```

## Output Format

The skill provides:
- **Summary Statistics**: Total PRs, contributor count, date range
- **Contributor Rankings**: Sorted by PR contributions with counts
- **Bot Analysis**: Real authors behind automated PRs
- **Team Insights**: Productivity patterns and collaboration metrics

## Best Practices

1. Run analysis after month completion for accurate data
2. Verify API limits aren't truncating results
3. Review bot detection patterns for accuracy
4. Cross-reference results with team expectations
5. Use results for team retrospectives and planning

## Troubleshooting

- **Missing PRs**: Check GitHub CLI authentication and repository access
- **Incomplete data**: Verify API pagination and increase limits if needed  
- **Bot detection errors**: Update bot account patterns as needed
- **Date calculation issues**: Ensure proper bash date utility availability