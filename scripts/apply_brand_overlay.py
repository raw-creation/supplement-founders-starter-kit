#!/usr/bin/env python3
"""
apply_brand_overlay.py - replace a supplier-branded region in a product
photo with the user's brand mark. Pillow-based, no browser, deterministic.

The kit ships with Inter (300, 400, 600, 700) at brand/fonts/. The brand
mark is drawn in the user's own design system: weight rhythm wordmark,
optional apothecary icon, ink color from brand/tokens.md.

Two callable surfaces:

1. CLI (single erase + single brand mark per call):

    python3 scripts/apply_brand_overlay.py \\
      --input  brand-assets/rawcreation-stock/<folder>/image-1.png \\
      --output .work/branded/<slug>/image-1.png \\
      --brand-name "PillsandPowders" \\
      --style wordmark_icon \\
      --x-pct 0.42 --y-pct 0.18 --w-pct 0.20 --h-pct 0.05 \\
      --ink "#111111" \\
      --bg-mode median-ring \\
      --lockup-height-pct 0.05

2. Library (multi-erase + brand mark, called from prep_rc_images.py):

    from scripts.apply_brand_overlay import (
        apply_erase, apply_brand_mark, parse_hex
    )
    img = Image.open(src).convert("RGBA")
    apply_erase(img, x, y, w, h, bg_mode="median-ring")
    apply_brand_mark(img, "PillsandPowders", bx, by, lockup_h, ink)
    img.save(out)

Background modes:
    median-ring (default) - sample 16 points just outside the erase box,
                            fill with the median RGB. Blends into tinted,
                            striped, or gradient backgrounds.
    single                - fill with --erase-bg <hex>. Use when the
                            surround isn't the desired fill (e.g. erasing
                            text on a bottle label where the surround is
                            the bottle, not the label).

Lockup height:
    --lockup-height-pct <float>  fraction of image height (e.g. 0.05 = 5%)
    --lockup-height-px  <int>    absolute pixels
    Neither flag        - fit the lockup to the erase box height (legacy).

Brand mark anchor:
    --brand-x-pct, --brand-y-pct  top-left of the lockup
    Neither flag         - center the lockup inside the erase box (legacy).

Styles:
    wordmark         text only with weight rhythm
    wordmark_icon    apothecary jar+capsule mark on the left + wordmark
    monogram         square initials (DEPRECATED: kit no longer uses this)

Crop flags (--crop-x/y/w/h-pct) are kept for backwards-compat only;
they are not used by the catalog flow (no cropping, original dimensions).
"""
from __future__ import annotations

import argparse
import pathlib
import re
import statistics
import sys
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


KIT_ROOT = pathlib.Path(__file__).resolve().parents[1]
FONT_DIR = KIT_ROOT / "brand" / "fonts"
FONT_LIGHT = FONT_DIR / "Inter-300.ttf"
FONT_REGULAR = FONT_DIR / "Inter-400.ttf"
FONT_SEMIBOLD = FONT_DIR / "Inter-600.ttf"
FONT_BOLD = FONT_DIR / "Inter-700.ttf"

CONNECTORS = {"and", "&", "of", "the", "for", "on", "in", "to"}
LETTER_SPACING_EM = -0.025
WORD_GAP_EM = 0.16  # gap between weighted runs, in font-size units

ERASE_OUTSET_DEFAULT = 6  # px around erase box, covers anti-aliased edges


# --------------------------------------------------------------------
# Brand-name parsing - mirror of generate_tokens.split_brand_name
# --------------------------------------------------------------------
def split_brand_name(name: str) -> list[Tuple[str, int]]:
    cleaned = name.strip()
    parts = cleaned.split()
    if len(parts) == 1:
        single = parts[0]
        spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", single)
        parts = spaced.split()

    expanded: list[str] = []
    for part in parts:
        peeled = False
        for connector in ("and", "of", "for"):
            lower = part.lower()
            if lower.endswith(connector) and len(part) >= len(connector) + 3:
                stem = part[: -len(connector)]
                expanded.append(stem)
                expanded.append(connector)
                peeled = True
                break
            if lower.startswith(connector) and len(part) >= len(connector) + 3 and part[len(connector)].isupper():
                expanded.append(connector)
                expanded.append(part[len(connector):])
                peeled = True
                break
        if not peeled:
            expanded.append(part)

    out: list[Tuple[str, int]] = []
    for p in expanded:
        out.append((p, 300 if p.lower() in CONNECTORS else 600))
    return out


def initials_for_monogram(name: str) -> str:
    cleaned = name.strip()
    parts = cleaned.split()
    if len(parts) >= 2:
        return (parts[0][:1] + parts[1][:1]).upper()
    single = parts[0] if parts else "B"
    capitals = re.findall(r"[A-Z]", single)
    if len(capitals) >= 2:
        return (capitals[0] + capitals[1]).upper()
    return single[:2].upper() if len(single) >= 2 else single[:1].upper()


# --------------------------------------------------------------------
# Font helpers
# --------------------------------------------------------------------
def font_for_weight(weight: int, size: int) -> ImageFont.FreeTypeFont:
    if weight <= 300:
        path = FONT_LIGHT
    elif weight <= 450:
        path = FONT_REGULAR
    elif weight <= 650:
        path = FONT_SEMIBOLD
    else:
        path = FONT_BOLD
    return ImageFont.truetype(str(path), size)


def text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def measure_wordmark(draw: ImageDraw.ImageDraw, weighted: list[Tuple[str, int]], size: int) -> Tuple[int, int]:
    total_w = 0
    max_h = 0
    for i, (word, weight) in enumerate(weighted):
        font = font_for_weight(weight, size)
        w = text_width(draw, word, font)
        w += int(LETTER_SPACING_EM * size * len(word))
        if i > 0:
            w += int(WORD_GAP_EM * size)
        total_w += w
        bbox = font.getbbox("Hxg")
        h = bbox[3] - bbox[1]
        if h > max_h:
            max_h = h
    return total_w, max_h


def fit_size_for_box(draw: ImageDraw.ImageDraw, weighted: list[Tuple[str, int]],
                    box_w: int, box_h: int, max_size: int = 400) -> int:
    """Largest font size whose wordmark fits the box (8% horizontal padding)."""
    lo, hi = 8, max_size
    target_w = int(box_w * 0.92)
    target_h = int(box_h * 0.96)
    best = lo
    while lo <= hi:
        mid = (lo + hi) // 2
        w, h = measure_wordmark(draw, weighted, mid)
        if w <= target_w and h <= target_h:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def fit_size_for_height(draw: ImageDraw.ImageDraw, weighted: list[Tuple[str, int]],
                        target_h: int, max_size: int = 400) -> int:
    """Largest font size whose wordmark height fits target_h."""
    lo, hi = 8, max_size
    best = lo
    while lo <= hi:
        mid = (lo + hi) // 2
        _, h = measure_wordmark(draw, weighted, mid)
        if h <= target_h:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


# --------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------
def draw_wordmark(draw: ImageDraw.ImageDraw, weighted: list[Tuple[str, int]],
                  origin_x: int, baseline_y: int, size: int, ink: tuple) -> int:
    x = origin_x
    for i, (word, weight) in enumerate(weighted):
        if i > 0:
            x += int(WORD_GAP_EM * size)
        font = font_for_weight(weight, size)
        draw.text((x, baseline_y), word, font=font, fill=ink, anchor="ls")
        w = text_width(draw, word, font)
        x += w + int(LETTER_SPACING_EM * size * len(word))
    return x


def draw_apothecary_icon(draw: ImageDraw.ImageDraw, x: int, y: int, h: int, ink: tuple) -> int:
    """
    Draw a generic apothecary mark (jar + capsule) inside a square of side h.
    Returns the right edge x so the caller can place the wordmark next to it.

    Coordinate map (in 56-unit space, scaled to h):
      jar body:    rect(3,14, 20w, 36h, rx=2.5)
      jar cap:     rect(6,6,  14w, 8h,  rx=1.5)
      jar stripe:  line(6,26, 20,26)
      capsule:     rect(32,22, 22w, 11h, rx=5.5)
      capsule split: line(43,22, 43,33)
    """
    s = h / 56.0
    stroke = max(1, int(round(1.5 * s)))

    def sx(v):
        return int(x + v * s)

    def sy(v):
        return int(y + v * s)

    draw.rounded_rectangle((sx(3), sy(14), sx(3 + 20), sy(14 + 36)),
                           radius=int(2.5 * s), outline=ink, width=stroke)
    draw.rounded_rectangle((sx(6), sy(6), sx(6 + 14), sy(6 + 8)),
                           radius=int(1.5 * s), outline=ink, width=stroke)
    draw.line((sx(6), sy(26), sx(20), sy(26)), fill=ink, width=stroke)
    draw.rounded_rectangle((sx(32), sy(22), sx(32 + 22), sy(22 + 11)),
                           radius=int(5.5 * s), outline=ink, width=stroke)
    draw.line((sx(43), sy(22), sx(43), sy(33)), fill=ink, width=stroke)

    return sx(54) + int(8 * s)


# --------------------------------------------------------------------
# Color
# --------------------------------------------------------------------
def parse_hex(s: str) -> tuple:
    s = s.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError(f"bad hex color: {s!r}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


# --------------------------------------------------------------------
# Public helpers (used by CLI and prep_rc_images.py)
# --------------------------------------------------------------------
def sample_median_ring(img: Image.Image, x: int, y: int, w: int, h: int,
                       n_per_edge: int = 4, ring_offset: int = 8) -> Tuple[int, int, int]:
    """Sample n_per_edge*4 points in a ring just outside (x,y,w,h) on img.
    Return median RGB. Used by apply_erase when bg_mode='median-ring'."""
    img_w, img_h = img.size
    rgb_view = img.convert("RGB") if img.mode != "RGB" else img
    samples: list[tuple[int, int, int]] = []

    def collect(px: int, py: int) -> None:
        px = max(0, min(img_w - 1, px))
        py = max(0, min(img_h - 1, py))
        samples.append(rgb_view.getpixel((px, py)))

    for i in range(n_per_edge):
        t = i / max(1, n_per_edge - 1)
        collect(int(x + t * w), y - ring_offset)
        collect(int(x + t * w), y + h + ring_offset)
        collect(x - ring_offset, int(y + t * h))
        collect(x + w + ring_offset, int(y + t * h))

    r_med = int(statistics.median(s[0] for s in samples))
    g_med = int(statistics.median(s[1] for s in samples))
    b_med = int(statistics.median(s[2] for s in samples))
    return (r_med, g_med, b_med)


def apply_erase(img: Image.Image, x: int, y: int, w: int, h: int,
                bg_mode: str = "median-ring",
                erase_bg: Optional[Tuple[int, int, int]] = None,
                outset: int = ERASE_OUTSET_DEFAULT) -> None:
    """Paint a solid rect over (x,y,w,h) on img, with `outset` px bleed.
    bg_mode='median-ring': sample around the box, fill with median RGB.
    bg_mode='single': fill with erase_bg (raises if erase_bg is None)."""
    img_w, img_h = img.size
    ox = max(0, x - outset)
    oy = max(0, y - outset)
    ox2 = min(img_w, x + w + outset)
    oy2 = min(img_h, y + h + outset)
    if ox2 <= ox or oy2 <= oy:
        return

    if bg_mode == "median-ring":
        bg = sample_median_ring(img, ox, oy, ox2 - ox, oy2 - oy)
    elif bg_mode == "single":
        if erase_bg is None:
            raise ValueError("bg_mode='single' requires erase_bg")
        bg = erase_bg
    else:
        raise ValueError(f"unknown bg_mode: {bg_mode!r}")

    eraser = Image.new("RGBA", (ox2 - ox, oy2 - oy), (*bg, 255))
    img.paste(eraser, (ox, oy))


def apply_brand_mark(img: Image.Image, brand_name: str,
                     anchor_x: int, anchor_y: int,
                     lockup_height_px: int, ink: Tuple[int, int, int],
                     style: str = "wordmark_icon", align: str = "left") -> None:
    """Place the brand lockup on img.
    align='left':   (anchor_x, anchor_y) = lockup's top-left
    align='center': (anchor_x, anchor_y) = lockup's center
    lockup_height_px = visual height (icon-square side for wordmark_icon,
    or wordmark cap-height envelope for plain wordmark)."""
    draw = ImageDraw.Draw(img)

    if style == "monogram":
        initials = initials_for_monogram(brand_name)
        font_size = max(8, int(lockup_height_px * 0.85))
        font = font_for_weight(700, font_size)
        if align == "center":
            cx, cy = anchor_x, anchor_y
        else:
            cx = anchor_x + lockup_height_px // 2
            cy = anchor_y + lockup_height_px // 2
        draw.text((cx, cy), initials, font=font, fill=ink, anchor="mm")
        return

    weighted = split_brand_name(brand_name)
    font_size = fit_size_for_height(draw, weighted, lockup_height_px)
    word_w, word_h = measure_wordmark(draw, weighted, font_size)

    if style == "wordmark_icon":
        icon_size = lockup_height_px
        icon_gap = int(icon_size * 0.16)
        total_w = icon_size + icon_gap + word_w
    elif style == "wordmark":
        icon_size = 0
        icon_gap = 0
        total_w = word_w
    else:
        raise ValueError(f"unknown style: {style!r}")

    if align == "center":
        top_x = anchor_x - total_w // 2
        top_y = anchor_y - lockup_height_px // 2
    elif align == "left":
        top_x = anchor_x
        top_y = anchor_y
    else:
        raise ValueError(f"unknown align: {align!r}")

    if style == "wordmark_icon":
        draw_apothecary_icon(draw, top_x, top_y, icon_size, ink)
        baseline_y = top_y + (lockup_height_px + word_h) // 2
        draw_wordmark(draw, weighted, top_x + icon_size + icon_gap,
                      baseline_y, font_size, ink)
    else:
        baseline_y = top_y + (lockup_height_px + word_h) // 2
        draw_wordmark(draw, weighted, top_x, baseline_y, font_size, ink)


# --------------------------------------------------------------------
# Main (CLI)
# --------------------------------------------------------------------
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--brand-name", required=True)
    p.add_argument("--style", default="wordmark_icon",
                   choices=["wordmark", "wordmark_icon", "monogram"])
    p.add_argument("--x-pct", type=float, required=True,
                   help="left edge of erase box, fraction of image width 0..1")
    p.add_argument("--y-pct", type=float, required=True)
    p.add_argument("--w-pct", type=float, required=True)
    p.add_argument("--h-pct", type=float, required=True)
    p.add_argument("--ink", default="#111111")
    p.add_argument("--erase-bg", default=None,
                   help="hex color for bg-mode=single. If unset and "
                        "bg-mode=median-ring, the script samples surroundings.")
    p.add_argument("--bg-mode", default="median-ring",
                   choices=["median-ring", "single"])
    p.add_argument("--no-erase", action="store_true",
                   help="skip the erase step, just place the brand mark")
    p.add_argument("--align", default="center",
                   choices=["center", "left"])
    p.add_argument("--brand-x-pct", type=float, default=None,
                   help="brand mark anchor x (fraction). If unset, center "
                        "of erase box is used.")
    p.add_argument("--brand-y-pct", type=float, default=None)
    p.add_argument("--lockup-height-pct", type=float, default=None,
                   help="lockup height as fraction of image height (e.g. 0.05 = 5 percent)")
    p.add_argument("--lockup-height-px", type=int, default=None)
    # crop (deprecated but kept for backwards-compat)
    p.add_argument("--crop-x-pct", type=float, default=None,
                   help="DEPRECATED: kit catalog flow does not crop")
    p.add_argument("--crop-y-pct", type=float, default=None)
    p.add_argument("--crop-w-pct", type=float, default=None)
    p.add_argument("--crop-h-pct", type=float, default=None)
    args = p.parse_args()

    src = pathlib.Path(args.input)
    if not src.exists():
        print(f"input not found: {src}", file=sys.stderr)
        return 1

    img = Image.open(src).convert("RGBA")

    # Optional crop FIRST (deprecated but supported).
    crop_args = (args.crop_x_pct, args.crop_y_pct, args.crop_w_pct, args.crop_h_pct)
    if any(a is not None for a in crop_args):
        if not all(a is not None for a in crop_args):
            print("crop requires all four of --crop-x-pct/y-pct/w-pct/h-pct", file=sys.stderr)
            return 1
        OW, OH = img.size
        cx = max(0, int(args.crop_x_pct * OW))
        cy = max(0, int(args.crop_y_pct * OH))
        cw = max(1, int(args.crop_w_pct * OW))
        ch = max(1, int(args.crop_h_pct * OH))
        cx2 = min(OW, cx + cw)
        cy2 = min(OH, cy + ch)
        if cx2 - cx < 8 or cy2 - cy < 8:
            print(f"crop region too small ({cx2-cx}x{cy2-cy})", file=sys.stderr)
            return 1
        img = img.crop((cx, cy, cx2, cy2))

    W, H = img.size

    box_x = int(args.x_pct * W)
    box_y = int(args.y_pct * H)
    box_w = int(args.w_pct * W)
    box_h = int(args.h_pct * H)
    if box_w <= 4 or box_h <= 4:
        print(f"box too small ({box_w}x{box_h})", file=sys.stderr)
        return 1

    ink = parse_hex(args.ink)

    # Erase
    if not args.no_erase:
        erase_bg = parse_hex(args.erase_bg) if args.erase_bg else None
        if args.bg_mode == "single" and erase_bg is None:
            print("--bg-mode single requires --erase-bg", file=sys.stderr)
            return 1
        apply_erase(img, box_x, box_y, box_w, box_h,
                    bg_mode=args.bg_mode, erase_bg=erase_bg)

    # Brand mark sizing
    if args.lockup_height_px is not None:
        lockup_h = args.lockup_height_px
    elif args.lockup_height_pct is not None:
        lockup_h = int(args.lockup_height_pct * H)
    else:
        # Legacy: lockup fits inside the erase box
        lockup_h = max(8, box_h - 2 * int(box_h * 0.08))

    # Brand mark anchor
    if args.brand_x_pct is not None and args.brand_y_pct is not None:
        bx = int(args.brand_x_pct * W)
        by = int(args.brand_y_pct * H)
        align = args.align
    else:
        # Legacy: center within erase box
        bx = box_x + box_w // 2
        by = box_y + box_h // 2
        align = "center"

    apply_brand_mark(img, args.brand_name, bx, by, lockup_h, ink,
                     style=args.style, align=align)

    out = pathlib.Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() in (".jpg", ".jpeg"):
        img.convert("RGB").save(out, quality=92)
    else:
        img.save(out)

    print(f"OK {out}  ({W}x{H}, erase {box_w}x{box_h} at {box_x},{box_y}, "
          f"lockup_h={lockup_h}, bg={args.bg_mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
