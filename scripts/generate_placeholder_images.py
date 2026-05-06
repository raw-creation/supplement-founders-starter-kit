#!/usr/bin/env python3
"""
Generate stylish placeholder images for starter-kit catalog products.

Reads brand-assets/starter-catalog.json and brand/tokens.md, produces a
1080×1080 PNG per product written to .work/placeholders/<slug>/01-hero.png.

The placeholder is a line-drawn silhouette of the product container (pouch,
jar, or bottle) over the brand background colour, with the product name and
format descriptor stacked below. Matches the editorial pp-* visual language
on pillsandpowders.com — minimal, "label coming soon" feel.

Usage:
    # Generate all products in the catalog
    python3 scripts/generate_placeholder_images.py --all

    # Generate one or more by slug
    python3 scripts/generate_placeholder_images.py --slugs creatine-monohydrate-300g,functional-coffee

    # Override brand-asset paths (advanced)
    python3 scripts/generate_placeholder_images.py --all \
      --catalog brand-assets/starter-catalog.json \
      --tokens brand/tokens.md \
      --output .work/placeholders

Inputs:
    brand-assets/starter-catalog.json — products with placeholder_image spec
    brand/tokens.md                   — brand colours (--pp-bg, --pp-ink, --pp-accent, --pp-mute)

Output:
    .work/placeholders/<slug>/01-hero.png  (1080×1080)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent

# ── Defaults if brand/tokens.md is missing or unparseable ──
FALLBACK_COLORS = {
    "bg": "#FFFFFF",
    "surface": "#F6F6F4",
    "ink": "#111111",
    "mute": "#8C8C88",
    "accent": "#2F4A3A",
    "line": "#E5E5E2",
}

# Font candidates (system, fallback chain). Most macOS / Linux setups have at
# least one. If none resolve, PIL falls back to its default bitmap font.
FONT_CANDIDATES = [
    "/Library/Fonts/Inter-SemiBold.ttf",
    "/Library/Fonts/Inter-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def parse_tokens_md(path: Path) -> dict:
    """Parse brand/tokens.md and return {bg, ink, mute, accent, line, surface}.

    Looks for `--pp-<name>: #HEX` patterns. Falls back to FALLBACK_COLORS for
    any name not found.
    """
    colors = dict(FALLBACK_COLORS)
    if not path.exists():
        return colors
    text = path.read_text()
    for name in colors:
        m = re.search(rf"--pp-{name}\s*:?\s*(#[0-9A-Fa-f]{{6}})", text)
        if m:
            colors[name] = m.group(1).upper()
    return colors


def load_font(size: int) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


# ── Silhouette geometry ──────────────────────────────────────────────
# Drawn centred horizontally, vertically positioned in upper half of canvas.
# The lower half holds the text block. Stroke 4 px (line color from tokens).

def draw_pouch(draw: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int, stroke):
    """Stand-up pouch: rounded shoulders + top seal."""
    half_w, half_h = w // 2, h // 2
    # Body (rounded rectangle)
    draw.rounded_rectangle(
        [(cx - half_w, cy - half_h), (cx + half_w, cy + half_h)],
        radius=int(w * 0.10),
        outline=stroke,
        width=4,
    )
    # Top seal — small inset rectangle above
    seal_w = int(w * 0.55)
    seal_h = int(h * 0.06)
    draw.rectangle(
        [(cx - seal_w // 2, cy - half_h - seal_h - 8),
         (cx + seal_w // 2, cy - half_h - 8)],
        outline=stroke,
        width=4,
    )
    # Subtle horizontal divider (label line) at 1/3 from top
    div_y = cy - half_h + int(h * 0.32)
    draw.line(
        [(cx - half_w + int(w * 0.12), div_y),
         (cx + half_w - int(w * 0.12), div_y)],
        fill=stroke,
        width=2,
    )


def draw_jar(draw: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int, stroke):
    """Capsule jar: cylinder with lid."""
    half_w, half_h = w // 2, h // 2
    lid_h = int(h * 0.14)
    body_top = cy - half_h + lid_h
    # Lid
    draw.rounded_rectangle(
        [(cx - half_w, cy - half_h), (cx + half_w, body_top)],
        radius=int(w * 0.04),
        outline=stroke,
        width=4,
    )
    # Body
    draw.rounded_rectangle(
        [(cx - half_w, body_top), (cx + half_w, cy + half_h)],
        radius=int(w * 0.04),
        outline=stroke,
        width=4,
    )
    # Label band (centred horizontal stripe)
    label_top = body_top + int(h * 0.18)
    label_bottom = body_top + int(h * 0.62)
    draw.line(
        [(cx - half_w + 8, label_top), (cx + half_w - 8, label_top)],
        fill=stroke, width=2,
    )
    draw.line(
        [(cx - half_w + 8, label_bottom), (cx + half_w - 8, label_bottom)],
        fill=stroke, width=2,
    )


def draw_bottle(draw: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int, stroke):
    """Simple bottle silhouette: narrow neck + body."""
    half_w, half_h = w // 2, h // 2
    neck_w = int(w * 0.32)
    neck_h = int(h * 0.18)
    shoulder_h = int(h * 0.10)
    # Neck
    draw.rounded_rectangle(
        [(cx - neck_w // 2, cy - half_h),
         (cx + neck_w // 2, cy - half_h + neck_h)],
        radius=int(neck_w * 0.10),
        outline=stroke,
        width=4,
    )
    # Shoulder + body (single rounded rectangle, narrowed top via overlay neck)
    draw.rounded_rectangle(
        [(cx - half_w, cy - half_h + neck_h),
         (cx + half_w, cy + half_h)],
        radius=int(w * 0.18),
        outline=stroke,
        width=4,
    )
    # White out shoulder corners between neck and body for a smoother junction
    # (skipped for simplicity; the join already reads OK at 1080 px)


SHAPE_DRAWERS = {
    "pouch": draw_pouch,
    "jar": draw_jar,
    "bottle": draw_bottle,
}


def draw_text_block(draw, cx, top, lines, format_line, ink, mute, canvas_w):
    """Draw the centred name lines + a faint format descriptor."""
    name_size = 56  # px
    fmt_size = 28
    name_font = load_font(name_size)
    fmt_font = load_font(fmt_size)

    y = top
    line_gap = 14
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=name_font)
        tw = bbox[2] - bbox[0]
        draw.text((cx - tw // 2, y), line, font=name_font, fill=ink)
        y += (bbox[3] - bbox[1]) + line_gap

    if format_line:
        y += 18
        bbox = draw.textbbox((0, 0), format_line, font=fmt_font)
        tw = bbox[2] - bbox[0]
        draw.text((cx - tw // 2, y), format_line, font=fmt_font, fill=mute)


def render_placeholder(product: dict, colors: dict, out_path: Path) -> None:
    """Render one product's placeholder PNG."""
    canvas = 1080
    bg = hex_to_rgb(colors["bg"])
    ink = hex_to_rgb(colors["ink"])
    mute = hex_to_rgb(colors["mute"])
    line = hex_to_rgb(colors["line"])
    accent = hex_to_rgb(colors["accent"])

    img = Image.new("RGB", (canvas, canvas), bg)
    draw = ImageDraw.Draw(img)

    # Top accent rule (subtle brand presence)
    draw.line([(canvas // 2 - 64, 96), (canvas // 2 + 64, 96)], fill=accent, width=3)

    # Silhouette in upper-middle area
    spec = product.get("placeholder_image", {})
    shape = spec.get("shape", "pouch")
    label_lines = spec.get("label_lines") or [product["display_name"]]
    format_line = spec.get("format_line") or product.get("format_descriptor", "")

    drawer = SHAPE_DRAWERS.get(shape, draw_pouch)
    silhouette_w = 360
    silhouette_h = 480 if shape == "pouch" else (400 if shape == "jar" else 540)
    silhouette_cy = 380  # centre of silhouette block
    drawer(draw, canvas // 2, silhouette_cy, silhouette_w, silhouette_h, line)

    # Text block below silhouette
    text_top = silhouette_cy + silhouette_h // 2 + 70
    draw_text_block(draw, canvas // 2, text_top, label_lines, format_line, ink, mute, canvas)

    # Bottom accent rule (mirrors the top)
    draw.line([(canvas // 2 - 64, canvas - 96), (canvas // 2 + 64, canvas - 96)],
              fill=accent, width=3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--all", action="store_true", help="Generate placeholders for all products in the catalog")
    g.add_argument("--slugs", help="Comma-separated list of product slugs")
    ap.add_argument("--catalog", default="brand-assets/starter-catalog.json")
    ap.add_argument("--tokens", default="brand/tokens.md")
    ap.add_argument("--output", default=".work/placeholders")
    args = ap.parse_args()

    catalog_path = ROOT / args.catalog
    tokens_path = ROOT / args.tokens
    output_dir = ROOT / args.output

    if not catalog_path.exists():
        sys.exit(f"Catalog not found: {catalog_path}")

    catalog = json.loads(catalog_path.read_text())
    products = catalog.get("products", [])
    if not products:
        sys.exit("No products in catalog")

    if args.slugs:
        wanted = {s.strip() for s in args.slugs.split(",") if s.strip()}
        products = [p for p in products if p["slug"] in wanted]
        missing = wanted - {p["slug"] for p in products}
        if missing:
            sys.exit(f"Slugs not in catalog: {sorted(missing)}")

    colors = parse_tokens_md(tokens_path)
    print(f"Brand colors (from {tokens_path.name if tokens_path.exists() else 'fallback'}):")
    for k, v in colors.items():
        print(f"  --pp-{k}: {v}")

    print(f"\nGenerating {len(products)} placeholder(s) → {output_dir}")
    for p in products:
        out = output_dir / p["slug"] / "01-hero.png"
        render_placeholder(p, colors, out)
        print(f"  ✓ {p['slug']:35s}  {out.relative_to(ROOT)}")

    print(f"\nDone. {len(products)} image(s) written.")


if __name__ == "__main__":
    main()
