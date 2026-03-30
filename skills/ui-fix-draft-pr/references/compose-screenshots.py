#!/usr/bin/env python3
"""Compose before/after screenshot pairs into labeled side-by-side images.

Usage:
    python3 compose-screenshots.py <output_dir> <label>:<before>:<after> [<label>:<before>:<after> ...]

Example:
    python3 compose-screenshots.py tests/e2e/screenshots \
        "Mobile (375x812):mobile-before.png:mobile-after.png"

Each argument after the output dir is a colon-separated triple:
    label:before_path:after_path

Produces one composed image per pair, plus an all_comparisons.png if there are
multiple pairs stacked vertically.
"""

import sys
import os
from PIL import Image, ImageDraw, ImageFont

PADDING = 30
GAP = 40
LABEL_HEIGHT = 60
TITLE_HEIGHT = 50
BG_COLOR = (30, 30, 30)
SEPARATOR = 60
DIVIDER_COLOR = (80, 80, 80)


def get_font():
    for fp in [
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial.ttf",
    ]:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, 22), ImageFont.truetype(fp, 26)
            except Exception:
                pass
    default = ImageFont.load_default()
    return default, default


def compose_pair(before_path, after_path, title, font, title_font):
    before = Image.open(before_path)
    after = Image.open(after_path)

    max_h = max(before.height, after.height)

    def scale_to_height(img, target_h):
        ratio = target_h / img.height
        return img.resize((int(img.width * ratio), target_h), Image.LANCZOS)

    before_scaled = scale_to_height(before, max_h)
    after_scaled = scale_to_height(after, max_h)

    total_w = PADDING + before_scaled.width + GAP + after_scaled.width + PADDING
    total_h = PADDING + TITLE_HEIGHT + LABEL_HEIGHT + max_h + PADDING

    canvas = Image.new("RGB", (total_w, total_h), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    # Title
    bbox = draw.textbbox((0, 0), title, font=title_font)
    tw = bbox[2] - bbox[0]
    draw.text(((total_w - tw) // 2, PADDING), title, fill=(255, 255, 255), font=title_font)

    y_labels = PADDING + TITLE_HEIGHT
    y_images = y_labels + LABEL_HEIGHT

    # Before label (red)
    before_x = PADDING
    draw.rounded_rectangle(
        [before_x, y_labels, before_x + before_scaled.width, y_labels + LABEL_HEIGHT - 5],
        radius=8, fill=(180, 60, 60),
    )
    bbox = draw.textbbox((0, 0), "Before", font=font)
    lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        (before_x + (before_scaled.width - lw) // 2, y_labels + (LABEL_HEIGHT - 5 - lh) // 2),
        "Before", fill=(255, 255, 255), font=font,
    )

    # After label (green)
    after_x = PADDING + before_scaled.width + GAP
    draw.rounded_rectangle(
        [after_x, y_labels, after_x + after_scaled.width, y_labels + LABEL_HEIGHT - 5],
        radius=8, fill=(60, 150, 60),
    )
    bbox = draw.textbbox((0, 0), "After", font=font)
    lw = bbox[2] - bbox[0]
    draw.text(
        (after_x + (after_scaled.width - lw) // 2, y_labels + (LABEL_HEIGHT - 5 - lh) // 2),
        "After", fill=(255, 255, 255), font=font,
    )

    canvas.paste(before_scaled, (before_x, y_images))
    canvas.paste(after_scaled, (after_x, y_images))
    return canvas


def stack_vertical(images):
    max_w = max(img.width for img in images)
    scaled = []
    for img in images:
        if img.width < max_w:
            ratio = max_w / img.width
            img = img.resize((max_w, int(img.height * ratio)), Image.LANCZOS)
        scaled.append(img)

    total_h = sum(img.height for img in scaled) + SEPARATOR * (len(scaled) - 1)
    canvas = Image.new("RGB", (max_w, total_h), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    y = 0
    for i, img in enumerate(scaled):
        canvas.paste(img, (0, y))
        y += img.height
        if i < len(scaled) - 1:
            line_y = y + SEPARATOR // 2
            draw.line([(40, line_y), (max_w - 40, line_y)], fill=DIVIDER_COLOR, width=2)
            y += SEPARATOR
    return canvas


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    output_dir = sys.argv[1]
    pairs = sys.argv[2:]
    font, title_font = get_font()

    composites = []
    for pair in pairs:
        parts = pair.split(":")
        if len(parts) != 3:
            print(f"Error: expected label:before:after, got: {pair}")
            sys.exit(1)
        label, before_path, after_path = parts
        composite = compose_pair(before_path, after_path, label, font, title_font)
        safe_name = label.lower().replace(" ", "_").replace("(", "").replace(")", "").replace("×", "x")
        out_path = os.path.join(output_dir, f"side_by_side_{safe_name}.png")
        composite.save(out_path)
        composites.append(composite)
        print(f"Created {out_path} ({composite.width}x{composite.height})")

    if len(composites) > 1:
        stacked = stack_vertical(composites)
        stacked_path = os.path.join(output_dir, "all_comparisons.png")
        stacked.save(stacked_path)
        print(f"Created {stacked_path} ({stacked.width}x{stacked.height})")


if __name__ == "__main__":
    main()
