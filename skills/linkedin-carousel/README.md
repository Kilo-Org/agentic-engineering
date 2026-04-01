# LinkedIn Carousel Creator Skill

A comprehensive skill for creating professional LinkedIn carousels from blog posts and written content.

## Features

- **Interactive HTML Preview**: View your carousel before exporting
- **PDF Export**: Generate downloadable PDFs ready for LinkedIn upload
- **Brand-Aware**: Supports custom branding with Kilo Code defaults
- **Typography-First**: Careful attention to font sizing and text overflow
- **Color Strategy**: Smart background rotation for visual rhythm

## Files

- `SKILL.md` - Complete skill definition with step-by-step instructions
- `generate_carousel_pdf.py` - Example Python script showing PDF generation
- `README.md` - This documentation file

## Usage

This skill is triggered when users want to:
- Turn articles into LinkedIn carousels
- Create slide decks for social media
- Convert written content into visual posts
- Export carousels as downloadable PDFs

## Key Features

### Narrative Structure
- Extracts hook, insights, and CTAs from source content
- Maps content to 5-7 strategic slides
- Follows proven carousel engagement patterns

### Brand Integration  
- Customizable colors, fonts, and watermarks
- Built-in Kilo Code brand defaults
- Consistent visual identity across slides

### Technical Implementation
- ReportLab PDF generation with font fallbacks
- Precise text measurement and wrapping
- Responsive HTML previews with tab navigation
- Cross-platform font compatibility

### Quality Assurance
- Conservative typography sizing to prevent overflow
- Iterative layout adjustment guidance
- Fallback strategies for complex layouts
- Common issue troubleshooting

## Example Output

The skill generates two deliverables:

1. **Interactive Widget** - HTML preview with slide navigation
2. **Downloadable PDF** - Square 540×540pt pages optimized for LinkedIn

## Dependencies

For PDF generation:
```bash
pip install reportlab
```

## Brand Defaults (Kilo Code)

- **Colors**: Yellow (#FAF74F), Dark (#1a1a18), Blue (#087bc9)
- **Font**: JetBrains Mono with system fallbacks
- **Watermark**: "Kilo.ai"

## Best Practices

1. Start with larger font sizes, expect to reduce
2. Use simple text formatting over complex cards when possible
3. Test with actual content, not placeholders
4. Prioritize readability over design complexity
5. Ensure watermark visibility on all backgrounds

## Troubleshooting

- **Text overflow**: Reduce font sizes or break into multiple lines
- **Card alignment**: Switch to simple bold text formatting
- **Watermark invisible**: Check background contrast
- **Cramped layout**: Reduce padding and increase line spacing