# Shipping Calendar Creator Skill

A professional skill for creating visually appealing shipping calendars that showcase product releases, feature launches, and development milestones using official Kilo branding.

## Features

- **Kilo Brand Integration**: Uses official brand colors (yellow, dark, blue) and JetBrains Mono typography
- **Flexible Input Formats**: Accepts simple lists, structured JSON, or conversational descriptions
- **Category-Based Color Coding**: Different colors for feature types (integrations, billing, etc.)
- **Emoji Enhancement**: Automatically adds relevant emojis to make shipped features exciting
- **Responsive Design**: Professional presentation that adapts to any screen size

## Files

- `SKILL.md` - Complete skill definition with step-by-step implementation
- `evals/evals.json` - Evaluation test cases for quality assurance
- `README.md` - This documentation file

## Usage

This skill is triggered when users want to:
- Create shipping calendars from feature lists
- Visualize product releases and milestones
- Show development timelines and sprint deliverables
- Convert shipped items into professional calendar format

Keywords that trigger this skill: "calendar", "shipped", "releases", "timeline", "product roadmap"

## Key Features

### Input Processing
- Parses dates, features, and categories from various input formats
- Handles natural language descriptions of shipping dates
- Automatically categorizes features (integration, billing, UI, etc.)

### Visual Enhancement
- Adds contextually relevant emojis (🚀 for launches, 💳 for billing, etc.)
- Applies Kilo brand colors consistently across all calendar elements
- Uses professional typography with JetBrains Mono font

### Calendar Generation
- Creates responsive HTML calendars with proper date formatting
- Implements category-based color coding for visual organization
- Ensures consistent branding and professional appearance

### Quality Assurance
- Includes evaluation framework with test cases
- Validates proper emoji usage and color application
- Tests various input formats and edge cases

## Example Output

The skill generates an interactive HTML calendar featuring:
- Clean, professional layout with Kilo branding
- Color-coded shipping items by category
- Emoji-enhanced feature descriptions
- Responsive design for all screen sizes

## Dependencies

No external dependencies required - generates pure HTML/CSS/JavaScript.

## Brand Standards (Kilo)

- **Colors**: Yellow (#FAF74F), Dark (#1a1a18), Blue (#087bc9)
- **Typography**: JetBrains Mono font family
- **Design**: Clean, professional, responsive layouts

## Best Practices

1. Use clear, descriptive feature names
2. Group similar features by category when possible  
3. Include specific shipping dates for accuracy
4. Test calendar display across different screen sizes
5. Verify emoji usage enhances rather than clutters content