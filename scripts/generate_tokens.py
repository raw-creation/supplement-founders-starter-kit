#!/usr/bin/env python3
"""
generate_tokens.py — write a complete brand identity package from a
confirmed brand profile.

Outputs:
    brand/tokens.md                  design tokens (colors, type, spacing)
    brand/voice.md                   voice principles + EU compliance posture
    brand/logo/wordmark.svg          horizontal lockup, real (not placeholder)
    brand/logo/wordmark-icon.svg     same wordmark with apothecary mark on left
                                     (only when logo_direction = wordmark_icon)
    brand/logo/favicon.svg           monogram favicon (square, currentColor)
    brand/guidelines.html            single-page editorial brand book
                                     (logos at scale, color palette, type
                                      samples, voice, do/don't, tagline)

The HTML uses inline SVG and CSS only, no external dependencies. Open it
in any browser. It also prints cleanly if the user wants a PDF.

Usage:
    python3 scripts/generate_tokens.py --json '<brand-json>' [--out brand/]

JSON shape (all keys optional except `name`):
    {
      "name": "Pills and Powders",
      "pitch": "...",
      "audience": "...",
      "voice": ["calm", "factual", "anti-hype"],
      "primary_color_hex": "#2F4A3A",
      "primary_color_name": "apothecary green",
      "logo_direction": "wordmark_icon",
      "product_types": ["capsules", "powders"],
      "differentiator": "...",
      "tagline_lines": ["...", "...", "..."],
      "hype_tolerance": "strict"
    }

The script overwrites tokens.md, voice.md, the generated logos, and
guidelines.html. It never touches a user-uploaded logo named logo.svg
or logo.png.
"""
from __future__ import annotations

import argparse
import html as _html
import json
import pathlib
import re
import sys
import textwrap
from datetime import datetime, timezone


# ──────────────────────────────────────────────────────────────────────
# Defaults — used when a field is missing
# ──────────────────────────────────────────────────────────────────────
DEFAULTS = {
    "name": "Untitled Brand",
    "pitch": "Honest, well-made supplements with nothing to hide.",
    "audience": "Adults 25-55 who take supplements regularly and prefer clean, factual brands over loud marketing.",
    "voice": ["calm", "factual", "anti-hype"],
    "primary_color_hex": "#2F4A3A",
    "primary_color_name": "apothecary green",
    "logo_direction": "wordmark",
    "product_types": ["capsules", "powders"],
    "differentiator": "",
    "tagline_lines": [],
    "hype_tolerance": "strict",
}

CONNECTOR_WORDS = {"and", "&", "of", "the", "for", "on", "in", "to"}


# ──────────────────────────────────────────────────────────────────────
# Color math — derive supporting palette from primary
# ──────────────────────────────────────────────────────────────────────
def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{max(0, min(255, c)):02X}" for c in rgb)


def _mix(rgb: tuple[int, int, int], target: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(rgb, target))  # type: ignore[return-value]


def _luminance(rgb: tuple[int, int, int]) -> float:
    def chan(c: int) -> float:
        x = c / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def derive_palette(primary_hex: str) -> dict[str, str]:
    """
    Build a small, defensible palette from a single accent.

    For very dark or pure-black accents, the soft tints stay neutral grey
    rather than picking up unwanted color.
    """
    accent = _hex_to_rgb(primary_hex)
    is_near_black = _luminance(accent) < 0.04

    if is_near_black:
        surface = "#F0F0F0"
        line = "#E0E0E0"
        accent_soft = "#E6E6E6"
        accent_ink = primary_hex.upper()
    else:
        surface = _rgb_to_hex(_mix(accent, (255, 255, 255), 0.94))
        line = _rgb_to_hex(_mix(accent, (255, 255, 255), 0.88))
        accent_soft = _rgb_to_hex(_mix(accent, (255, 255, 255), 0.90))
        accent_ink = _rgb_to_hex(_mix(accent, (0, 0, 0), 0.45))

    return {
        "bg": "#FFFFFF",
        "surface": surface,
        "line": line,
        "mute": "#8C8C88",
        "ink": "#111111",
        "accent": primary_hex.upper(),
        "accent_soft": accent_soft,
        "accent_ink": accent_ink,
    }


# ──────────────────────────────────────────────────────────────────────
# Brand-name parsing — split into weighted parts
# ──────────────────────────────────────────────────────────────────────
def split_brand_name(name: str) -> list[tuple[str, int]]:
    """
    Return a list of (word, weight) tuples for wordmark rendering.

    Connectors (and, of, for, &) get weight 300 (Light), real words
    get weight 600 (Semibold).

    Smushed compound names like "PillsandPowders" are split first on
    camelCase boundaries (→ "Pillsand" + "Powders"), then any lowercase
    segment ending with an embedded connector is split again
    (→ "Pills" + "and" + "Powders"). This matches the natural reading
    of compound DTC brand names.
    """
    cleaned = name.strip()
    parts = cleaned.split()
    if len(parts) == 1:
        single = parts[0]
        # Step 1: insert space before each capital that follows lowercase.
        spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", single)
        parts = spaced.split()

    # Step 2: peel an embedded leading or trailing connector from
    # any segment that contains one (e.g. "Pillsand" → "Pills" + "and").
    expanded: list[str] = []
    for part in parts:
        peeled = False
        for connector in ("and", "of", "for"):
            lower = part.lower()
            # trailing: "Pillsand" → "Pills" + "and", but only if the
            # remaining stem is at least 2 chars (avoid splitting "Sand").
            if lower.endswith(connector) and len(part) >= len(connector) + 3:
                stem = part[: -len(connector)]
                expanded.append(stem)
                expanded.append(connector)
                peeled = True
                break
            # leading: "andOther" → "and" + "Other"
            if lower.startswith(connector) and len(part) >= len(connector) + 3 and part[len(connector)].isupper():
                expanded.append(connector)
                expanded.append(part[len(connector):])
                peeled = True
                break
        if not peeled:
            expanded.append(part)

    weighted: list[tuple[str, int]] = []
    for p in expanded:
        is_connector = p.lower() in CONNECTOR_WORDS
        weighted.append((p, 300 if is_connector else 600))
    return weighted


def initials_for_favicon(name: str) -> str:
    """
    Pick a 1- or 2-character monogram from the brand name.

    Two words → first letter of each. One smushed word → first two
    capitals. Single short word → first two letters.
    """
    cleaned = name.strip()
    parts = cleaned.split()
    if len(parts) >= 2:
        return (parts[0][:1] + parts[1][:1]).upper()
    single = parts[0] if parts else "B"
    capitals = re.findall(r"[A-Z]", single)
    if len(capitals) >= 2:
        return (capitals[0] + capitals[1]).upper()
    return single[:2].upper() if len(single) >= 2 else single[:1].upper()


# ──────────────────────────────────────────────────────────────────────
# SVG: wordmark
# ──────────────────────────────────────────────────────────────────────
WORDMARK_FONT_PX = 48
WORDMARK_HEIGHT = 80
LETTER_SPACING_EM = -0.025
WORD_GAP = 8


def _approx_word_width(word: str, weight: int) -> float:
    """Rough estimate at 48px Inter, semi/light. Used for layout only."""
    avg_char_px = 26 if weight >= 500 else 23
    return len(word) * avg_char_px + (LETTER_SPACING_EM * WORDMARK_FONT_PX * len(word))


def render_wordmark_runs(weighted: list[tuple[str, int]]) -> tuple[str, float]:
    """Return (tspan-runs-string, total-width)."""
    runs: list[str] = []
    total = 0.0
    for i, (word, weight) in enumerate(weighted):
        dx = 0 if i == 0 else WORD_GAP
        dx_attr = f' dx="{dx}"' if dx else ""
        escaped = _html.escape(word)
        runs.append(f'<tspan font-weight="{weight}"{dx_attr}>{escaped}</tspan>')
        total += _approx_word_width(word, weight) + dx
    return "".join(runs), total


def render_wordmark_svg(brand_name: str, padding: int = 16) -> str:
    weighted = split_brand_name(brand_name)
    runs, text_w = render_wordmark_runs(weighted)
    width = max(360, int(text_w + padding * 2))
    return textwrap.dedent(
        f"""\
        <svg xmlns="http://www.w3.org/2000/svg"
             viewBox="0 0 {width} {WORDMARK_HEIGHT}"
             role="img" aria-label="{_html.escape(brand_name)}">
          <text x="{padding}" y="{int(WORDMARK_HEIGHT * 0.72)}"
                font-family="Inter, system-ui, sans-serif"
                font-size="{WORDMARK_FONT_PX}"
                letter-spacing="{LETTER_SPACING_EM}em"
                fill="currentColor">
            {runs}
          </text>
        </svg>
        """
    ).strip() + "\n"


# ──────────────────────────────────────────────────────────────────────
# SVG: apothecary icon (jar + capsule)
# ──────────────────────────────────────────────────────────────────────
def render_apothecary_icon(size: int = 56) -> str:
    """
    Generic supplement-industry mark: rounded jar with cap on the left,
    capsule outline on the right. Stroke = currentColor, no fill.
    Designed at 56 viewBox units; scales freely.
    """
    return textwrap.dedent(
        """\
        <g class="brand-icon" fill="none" stroke="currentColor"
           stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
          <!-- jar body -->
          <rect x="3" y="14" width="20" height="36" rx="2.5"/>
          <!-- jar cap -->
          <rect x="6" y="6" width="14" height="8" rx="1.5"/>
          <!-- jar label hint -->
          <line x1="6" y1="26" x2="20" y2="26"/>
          <!-- capsule beside -->
          <rect x="32" y="22" width="22" height="11" rx="5.5"/>
          <!-- capsule split -->
          <line x1="43" y1="22" x2="43" y2="33"/>
        </g>
        """
    ).strip()


def render_wordmark_with_icon_svg(brand_name: str, padding: int = 16) -> str:
    weighted = split_brand_name(brand_name)
    runs, text_w = render_wordmark_runs(weighted)
    icon_w = 64  # icon area width including right gap
    width = max(420, int(text_w + icon_w + padding * 2))
    icon_svg = render_apothecary_icon()
    # Position icon roughly vertically centered against the cap height (~48*0.7 = 34)
    icon_y_offset = (WORDMARK_HEIGHT - 56) / 2
    text_x = padding + icon_w
    return textwrap.dedent(
        f"""\
        <svg xmlns="http://www.w3.org/2000/svg"
             viewBox="0 0 {width} {WORDMARK_HEIGHT}"
             role="img" aria-label="{_html.escape(brand_name)}">
          <g transform="translate({padding},{icon_y_offset:.0f})">
            {icon_svg}
          </g>
          <text x="{text_x}" y="{int(WORDMARK_HEIGHT * 0.72)}"
                font-family="Inter, system-ui, sans-serif"
                font-size="{WORDMARK_FONT_PX}"
                letter-spacing="{LETTER_SPACING_EM}em"
                fill="currentColor">
            {runs}
          </text>
        </svg>
        """
    ).strip() + "\n"


# ──────────────────────────────────────────────────────────────────────
# SVG: favicon
# ──────────────────────────────────────────────────────────────────────
def render_favicon_svg(brand_name: str) -> str:
    initials = initials_for_favicon(brand_name)
    font_size = 18 if len(initials) == 2 else 22
    return textwrap.dedent(
        f"""\
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"
             role="img" aria-label="{_html.escape(brand_name)}">
          <text x="16" y="22"
                font-family="Inter, system-ui, sans-serif"
                font-size="{font_size}" font-weight="700"
                letter-spacing="-0.04em"
                text-anchor="middle"
                fill="currentColor">{_html.escape(initials)}</text>
        </svg>
        """
    ).strip() + "\n"


# ──────────────────────────────────────────────────────────────────────
# tokens.md
# ──────────────────────────────────────────────────────────────────────
def render_tokens_md(brand: dict, palette: dict[str, str]) -> str:
    name = brand["name"]
    accent_name = brand.get("primary_color_name") or "accent"
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return textwrap.dedent(
        f"""\
        # {name} — design tokens

        Generated by the Starter Kit on {timestamp}. This is the canonical brand
        source. Anything in the theme reads from here. If a value is wrong here,
        it is wrong everywhere.

        ## Colors

        ```
        --brand-bg          {palette['bg']}   page background
        --brand-surface     {palette['surface']}   muted surface (section dividers, cards)
        --brand-line        {palette['line']}   borders and 1px rules
        --brand-mute        {palette['mute']}   secondary text
        --brand-ink         {palette['ink']}   primary text (off-black)
        --brand-accent      {palette['accent']}   {accent_name} (links, focus, badges)
        --brand-accent-soft {palette['accent_soft']}   soft wash for section tints
        --brand-accent-ink  {palette['accent_ink']}   darkest accent (logo dark variant)
        ```

        **Accent discipline:** the accent is for links, focus rings,
        small dividers, badges, and soft section tints. Do not paint
        full-bleed buttons or large surfaces in the accent unless the
        whole brand changes direction.

        ## Typography

        Family: **Inter** (loaded via Shopify font picker). Pick a
        different family later by changing one font_picker setting.

        | Token | Desktop | Mobile | Weight | Tracking | Line-height |
        |---|---|---|---|---|---|
        | `--brand-fs-h1`        | clamp(34px, 5.2vw, 60px) | scales | 600 | -0.025em | 1.12 |
        | `--brand-fs-h2`        | clamp(26px, 3.4vw, 36px) | scales | 600 | -0.015em | 1.18 |
        | `--brand-fs-h3`        | clamp(20px, 2.0vw, 24px) | scales | 600 | -0.005em | 1.25 |
        | `--brand-fs-lede`      | clamp(18px, 1.6vw, 22px) | scales | 400 | 0       | 1.45 |
        | `--brand-fs-body`      | 16px                     | 16px    | 400 | 0       | 1.55 |
        | `--brand-fs-small`     | 14px                     | 14px    | 400 | 0       | 1.55 |
        | `--brand-fs-eyebrow`   | 12px                     | 12px    | 500 | +0.08em | 1.5  |

        Italic is reserved for scientific notation only. No italic body copy.

        ## Spacing (4px base)

        ```
        --brand-s-1   4   --brand-s-6   32
        --brand-s-2   8   --brand-s-7   48
        --brand-s-3   12  --brand-s-8   64
        --brand-s-4   16  --brand-s-9   96
        --brand-s-5   24  --brand-s-10  128
        ```

        Section padding: mobile `s-7`, desktop `s-8`.
        Container max-widths: 1200 (wide), 960 (content), 720 (text).

        ## Border, radius, shadow

        - Default radius: **0** (factory/stempel feel; flip to a global
          radius token if your brand wants softer corners)
        - Border: 1px solid `--brand-line`
        - No drop shadows
        - No gradients
        - No blur

        ## Motion

        ```
        --brand-dur-fast  120ms
        --brand-dur-base  180ms
        --brand-dur-slow  280ms
        --brand-ease      cubic-bezier(0.2, 0.8, 0.2, 1)
        ```

        No parallax. No scroll-triggered hero zooms. Movement should
        feel mechanical, not theatrical.

        ## Breakpoints

        - Desktop: 990px and up
        - Tablet: 750-989px
        - Mobile: under 750px

        Verify every section at 390 / 768 / 1440 before declaring it done.
        """
    )


# ──────────────────────────────────────────────────────────────────────
# voice.md
# ──────────────────────────────────────────────────────────────────────
def render_voice_md(brand: dict) -> str:
    name = brand["name"]
    voice_words = ", ".join(brand.get("voice") or DEFAULTS["voice"])
    audience = brand.get("audience") or DEFAULTS["audience"]
    pitch = brand.get("pitch") or DEFAULTS["pitch"]
    differentiator = brand.get("differentiator") or ""
    hype = brand.get("hype_tolerance") or DEFAULTS["hype_tolerance"]
    tagline_block = "\n".join(brand.get("tagline_lines") or []) or "(not set yet)"

    hype_rules = {
        "strict": (
            "EFSA-approved Article 13 health claims only. No aspirational"
            " framing. No 'boost', no 'maximize', no 'transform'. Disease"
            " prevention or cure language is automatically refused."
        ),
        "moderate": (
            "EFSA-approved health claims required for any health benefit."
            " Aspirational framing allowed only when grounded in a verified"
            " functional benefit. Disease/cure language refused."
        ),
        "open": (
            "Aspirational framing welcome but health claims still require"
            " EFSA backing. Disease/cure language refused regardless."
        ),
    }
    hype_text = hype_rules.get(hype, hype_rules["strict"])

    return textwrap.dedent(
        f"""\
        # {name} — voice

        ## Pitch

        {pitch}

        ## Audience

        {audience}

        ## Voice descriptors

        {voice_words}

        ## Differentiator

        {differentiator or "(not set; revisit before launch)"}

        ## Tagline

        ```
        {tagline_block}
        ```

        ## Compliance posture

        {hype_text}

        ## Do

        - Lead with the product, not the promise.
        - Use plain numbers ("400mg per capsule, 60 capsules per bottle").
        - Name the place, the people, or the process when it adds trust.
        - Write the way you'd talk to one customer, not a crowd.

        ## Don't

        - Stack adjectives ("premium high-quality science-backed")
        - Use exclamation marks
        - Say "boost", "maximize", "unlock", "transform"
        - Imply a supplement prevents, treats, or cures disease
        - Use emoji anywhere in body copy

        ## Examples

        Good:
        > Magnesium Glycinate. 400mg per capsule. 60 capsules per bottle. Made
        > in our certified UK facility. Shipped direct.

        Bad:
        > Boost your energy with our premium magnesium! Feel the difference
        > today!

        Good:
        > We make one batch a week. People vote on Friday, we produce on
        > Monday, you get yours by the weekend.

        Bad:
        > Revolutionary supplement that's transforming the industry!
        """
    )


# ──────────────────────────────────────────────────────────────────────
# guidelines.html — single-page editorial brand book
# ──────────────────────────────────────────────────────────────────────
def render_guidelines_html(brand: dict, palette: dict[str, str], wordmark_inline: str, wordmark_icon_inline: str | None, favicon_inline: str) -> str:
    name = brand["name"]
    accent_name = brand.get("primary_color_name") or "accent"
    voice_words = brand.get("voice") or DEFAULTS["voice"]
    pitch = brand.get("pitch") or DEFAULTS["pitch"]
    audience = brand.get("audience") or DEFAULTS["audience"]
    differentiator = brand.get("differentiator") or ""
    tagline_lines = brand.get("tagline_lines") or []
    timestamp = datetime.now(timezone.utc).strftime("%B %Y")

    swatches = [
        ("Background", palette["bg"], "Page background. The default canvas."),
        ("Surface", palette["surface"], "Section dividers, soft cards."),
        ("Line", palette["line"], "1px borders and rules."),
        ("Mute", palette["mute"], "Secondary text, captions, eyebrow type."),
        ("Ink", palette["ink"], "Primary text. Off-black, easier on the eye than pure black."),
        ("Accent", palette["accent"], f"{accent_name}. Links, focus, badges, small dividers only."),
        ("Accent soft", palette["accent_soft"], "Soft section wash. Use sparingly."),
        ("Accent ink", palette["accent_ink"], "Darkest variant of the accent."),
    ]

    swatches_html = "".join([
        f'''
        <li class="swatch">
          <div class="swatch__chip" style="background:{hex_};border:1px solid var(--brand-line)"></div>
          <div class="swatch__meta">
            <div class="swatch__name">{_html.escape(label)}</div>
            <div class="swatch__hex">{hex_}</div>
            <div class="swatch__role">{_html.escape(note)}</div>
          </div>
        </li>'''
        for label, hex_, note in swatches
    ])

    voice_words_html = "".join(f"<li>{_html.escape(w)}</li>" for w in voice_words)
    tagline_html = "".join(f"<p>{_html.escape(t)}</p>" for t in tagline_lines) or "<p class='dim'>(not set yet)</p>"

    icon_block_html = ""
    if wordmark_icon_inline:
        icon_block_html = f"""
        <article class="logo-card logo-card--icon">
          <header><h3>Lockup with icon</h3><p>For applications with room for it: hero, cover, large print.</p></header>
          <div class="logo-card__stage logo-card__stage--light">{wordmark_icon_inline}</div>
          <div class="logo-card__stage logo-card__stage--dark">{wordmark_icon_inline}</div>
        </article>
        """

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{_html.escape(name)} — Brand Guidelines</title>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
  :root {{
    --brand-bg: {palette['bg']};
    --brand-surface: {palette['surface']};
    --brand-line: {palette['line']};
    --brand-mute: {palette['mute']};
    --brand-ink: {palette['ink']};
    --brand-accent: {palette['accent']};
    --brand-accent-soft: {palette['accent_soft']};
    --brand-accent-ink: {palette['accent_ink']};
    --brand-font: "Inter", -apple-system, "Helvetica Neue", Arial, sans-serif;
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    font-family: var(--brand-font);
    color: var(--brand-ink);
    background: var(--brand-bg);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  a {{ color: var(--brand-accent); text-decoration: underline; text-underline-offset: 3px; }}

  .doc {{ max-width: 1100px; margin: 0 auto; padding: 64px 32px 96px; }}

  /* Top */
  .doc__top {{ display: flex; align-items: flex-end; justify-content: space-between; padding-bottom: 32px; border-bottom: 1px solid var(--brand-line); margin-bottom: 64px; }}
  .doc__top h1 {{ font-size: clamp(36px, 4.5vw, 56px); font-weight: 600; letter-spacing: -0.025em; line-height: 1.1; max-width: 16ch; }}
  .doc__top .meta {{ font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); font-weight: 500; }}

  /* Sections */
  section {{ margin: 0 0 96px; }}
  section > h2 {{ font-size: 12px; letter-spacing: 0.12em; text-transform: uppercase; font-weight: 600; color: var(--brand-mute); margin-bottom: 32px; }}
  section > h3 {{ font-size: clamp(22px, 2.5vw, 28px); font-weight: 600; letter-spacing: -0.01em; margin-bottom: 16px; }}
  section .lede {{ font-size: clamp(16px, 1.4vw, 18px); color: var(--brand-mute); max-width: 60ch; margin-bottom: 32px; }}

  /* Pitch + audience */
  .summary {{ display: grid; grid-template-columns: 1fr 1fr; gap: 48px; }}
  .summary__block h4 {{ font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); margin-bottom: 12px; font-weight: 500; }}
  .summary__block p {{ font-size: 18px; line-height: 1.55; max-width: 50ch; }}

  /* Logos */
  .logos {{ display: grid; grid-template-columns: 1fr 1fr; gap: 32px; }}
  .logo-card {{ border: 1px solid var(--brand-line); }}
  .logo-card header {{ padding: 20px 24px; border-bottom: 1px solid var(--brand-line); }}
  .logo-card header h3 {{ font-size: 16px; font-weight: 600; }}
  .logo-card header p {{ font-size: 13px; color: var(--brand-mute); margin-top: 4px; }}
  .logo-card__stage {{ display: flex; align-items: center; justify-content: center; padding: 56px 32px; min-height: 200px; }}
  .logo-card__stage svg {{ height: 56px; width: auto; max-width: 100%; }}
  .logo-card__stage--light {{ background: var(--brand-bg); color: var(--brand-ink); }}
  .logo-card__stage--dark {{ background: var(--brand-ink); color: var(--brand-bg); }}

  .favicon-row {{ display: flex; align-items: flex-end; gap: 32px; padding: 32px 0 0; }}
  .favicon-row__item {{ text-align: center; }}
  .favicon-row__item span {{ display: block; font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); margin-top: 8px; }}
  .favicon-row svg {{ display: block; }}

  /* Color */
  .swatches {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 24px; list-style: none; }}
  .swatch__chip {{ height: 96px; width: 100%; }}
  .swatch__meta {{ padding: 12px 0 0; }}
  .swatch__name {{ font-weight: 600; font-size: 14px; margin-bottom: 4px; }}
  .swatch__hex {{ font-size: 12px; font-family: ui-monospace, "SF Mono", Menlo, monospace; color: var(--brand-mute); margin-bottom: 8px; }}
  .swatch__role {{ font-size: 13px; color: var(--brand-ink); line-height: 1.45; }}

  /* Type */
  .type-stack > * + * {{ margin-top: 24px; }}
  .type-row {{ display: grid; grid-template-columns: 100px 1fr; gap: 24px; align-items: baseline; padding: 16px 0; border-top: 1px solid var(--brand-line); }}
  .type-row:first-child {{ border-top: none; padding-top: 0; }}
  .type-row .label {{ font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); padding-top: 6px; }}
  .type-row .sample {{ color: var(--brand-ink); }}
  .t-h1 {{ font-size: clamp(34px, 5.2vw, 60px); font-weight: 600; letter-spacing: -0.025em; line-height: 1.12; }}
  .t-h2 {{ font-size: clamp(26px, 3.4vw, 36px); font-weight: 600; letter-spacing: -0.015em; line-height: 1.18; }}
  .t-h3 {{ font-size: clamp(20px, 2.0vw, 24px); font-weight: 600; letter-spacing: -0.005em; line-height: 1.25; }}
  .t-lede {{ font-size: clamp(18px, 1.6vw, 22px); line-height: 1.45; }}
  .t-body {{ font-size: 16px; line-height: 1.55; max-width: 60ch; }}
  .t-small {{ font-size: 14px; line-height: 1.55; color: var(--brand-mute); }}
  .t-eyebrow {{ font-size: 12px; font-weight: 500; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); }}

  /* Voice */
  .voice {{ display: grid; grid-template-columns: 1fr 1fr; gap: 48px; }}
  .voice__block h3 {{ margin-bottom: 16px; }}
  .voice__block ul {{ list-style: none; }}
  .voice__block li {{ padding: 8px 0; border-top: 1px solid var(--brand-line); font-size: 16px; }}
  .voice__block li:first-child {{ border-top: none; }}
  .voice__block li::before {{ content: "— "; color: var(--brand-mute); }}

  .examples {{ display: grid; grid-template-columns: 1fr 1fr; gap: 32px; margin-top: 48px; }}
  .example {{ padding: 24px; border: 1px solid var(--brand-line); }}
  .example h4 {{ font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); margin-bottom: 16px; font-weight: 500; }}
  .example.good h4 {{ color: var(--brand-accent); }}
  .example p {{ font-size: 16px; line-height: 1.55; }}

  /* Tagline */
  .tagline {{ background: var(--brand-surface); padding: 64px 48px; }}
  .tagline p {{ font-size: clamp(22px, 2.4vw, 28px); font-weight: 500; letter-spacing: -0.01em; line-height: 1.3; max-width: 28ch; margin: 0 auto; text-align: center; }}
  .tagline p + p {{ margin-top: 12px; }}
  .dim {{ color: var(--brand-mute); }}

  /* Foot */
  .doc__foot {{ padding-top: 48px; border-top: 1px solid var(--brand-line); display: flex; justify-content: space-between; font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--brand-mute); }}

  @media (max-width: 760px) {{
    .summary, .logos, .voice, .examples {{ grid-template-columns: 1fr; }}
    .type-row {{ grid-template-columns: 1fr; }}
    .type-row .label {{ padding: 0; }}
  }}
</style>
</head>
<body>
<main class="doc">

  <header class="doc__top">
    <h1>{_html.escape(name)} brand guidelines</h1>
    <div class="meta">{_html.escape(timestamp)} · v1</div>
  </header>

  <section class="summary-section">
    <h2>Summary</h2>
    <div class="summary">
      <div class="summary__block">
        <h4>Pitch</h4>
        <p>{_html.escape(pitch)}</p>
      </div>
      <div class="summary__block">
        <h4>Audience</h4>
        <p>{_html.escape(audience)}</p>
      </div>
    </div>
    {f'<div class="summary__block" style="margin-top:32px"><h4>What makes this brand different</h4><p>{_html.escape(differentiator)}</p></div>' if differentiator else ''}
  </section>

  <section>
    <h2>Logo</h2>
    <p class="lede">The mark works in any single color via <code>currentColor</code>. It carries equally on a white workbench page or a dark application footer.</p>

    <div class="logos">
      <article class="logo-card">
        <header><h3>Wordmark</h3><p>Default lockup. Used in the header, footer, and most brand applications.</p></header>
        <div class="logo-card__stage logo-card__stage--light">{wordmark_inline}</div>
        <div class="logo-card__stage logo-card__stage--dark">{wordmark_inline}</div>
      </article>

      {icon_block_html}
    </div>

    <h3 style="margin-top:48px">Favicon</h3>
    <p class="lede">Square monogram for browser tabs and small-format applications.</p>
    <div class="favicon-row">
      <div class="favicon-row__item" style="color:var(--brand-ink)">
        <div style="width:64px;height:64px;display:flex;align-items:center;justify-content:center">{favicon_inline}</div>
        <span>64px</span>
      </div>
      <div class="favicon-row__item" style="color:var(--brand-ink)">
        <div style="width:32px;height:32px;display:flex;align-items:center;justify-content:center">{favicon_inline}</div>
        <span>32px</span>
      </div>
      <div class="favicon-row__item" style="color:var(--brand-ink)">
        <div style="width:16px;height:16px;display:flex;align-items:center;justify-content:center">{favicon_inline}</div>
        <span>16px</span>
      </div>
    </div>
  </section>

  <section>
    <h2>Color</h2>
    <p class="lede">Eight tokens. The accent is for highlights only — links, focus rings, small dividers, soft tints. Big surfaces stay neutral.</p>
    <ul class="swatches">{swatches_html}</ul>
  </section>

  <section>
    <h2>Type</h2>
    <p class="lede">Inter, used at fluid sizes. Hierarchy comes from weight and color, not size jumps.</p>
    <div class="type-stack">
      <div class="type-row"><div class="label">H1</div><div class="sample t-h1">A factory, not a feed.</div></div>
      <div class="type-row"><div class="label">H2</div><div class="sample t-h2">One batch a day, made on order.</div></div>
      <div class="type-row"><div class="label">H3</div><div class="sample t-h3">Made in a certified UK facility.</div></div>
      <div class="type-row"><div class="label">Lede</div><div class="sample t-lede">A short opening sentence with calmer rhythm than headline copy.</div></div>
      <div class="type-row"><div class="label">Body</div><div class="sample t-body">Body copy carries the actual content. Short sentences. Names of places and processes. Numbers when they help.</div></div>
      <div class="type-row"><div class="label">Small</div><div class="sample t-small">Captions, footnotes, fine print.</div></div>
      <div class="type-row"><div class="label">Eyebrow</div><div class="sample t-eyebrow">Section · Label · Tag</div></div>
    </div>
  </section>

  <section>
    <h2>Voice</h2>
    <p class="lede">How the brand sounds in a sentence.</p>
    <div class="voice">
      <div class="voice__block">
        <h3>Voice descriptors</h3>
        <ul>{voice_words_html}</ul>
      </div>
      <div class="voice__block">
        <h3>Don't</h3>
        <ul>
          <li>Stack adjectives ("premium high-quality science-backed")</li>
          <li>Use exclamation marks</li>
          <li>Say "boost", "maximize", "unlock", "transform"</li>
          <li>Imply a supplement prevents, treats, or cures disease</li>
          <li>Use emoji anywhere in body copy</li>
        </ul>
      </div>
    </div>

    <div class="examples">
      <div class="example good">
        <h4>Good</h4>
        <p>Magnesium Glycinate. 400mg per capsule. 60 capsules per bottle. Made in our certified UK facility. Shipped direct.</p>
      </div>
      <div class="example bad">
        <h4>Off-brand</h4>
        <p>Boost your energy with our premium magnesium! Feel the difference today!</p>
      </div>
    </div>
  </section>

  <section>
    <h2>Tagline</h2>
    <div class="tagline">{tagline_html}</div>
  </section>

  <footer class="doc__foot">
    <span>{_html.escape(name)} · brand guidelines</span>
    <span>generated by the supplement founders starter kit</span>
  </footer>

</main>
</body>
</html>
"""


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────
def merge_with_defaults(brand_in: dict) -> dict:
    out = {**DEFAULTS}
    for k, v in (brand_in or {}).items():
        if v is None or v == "" or v == []:
            continue
        out[k] = v
    out["name"] = (out["name"] or DEFAULTS["name"]).strip()
    if not re.fullmatch(r"#?[0-9A-Fa-f]{3,8}", out["primary_color_hex"]):
        out["primary_color_hex"] = DEFAULTS["primary_color_hex"]
    if not out["primary_color_hex"].startswith("#"):
        out["primary_color_hex"] = "#" + out["primary_color_hex"]
    return out


def _strip_xml_decl(svg: str) -> str:
    """Inline SVGs go inside HTML; drop the xml decl if present."""
    return re.sub(r"^\s*<\?xml[^?]*\?>\s*", "", svg, count=1, flags=re.S)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, help="Brand profile JSON")
    parser.add_argument("--out", default="brand", help="Output directory (default: brand/)")
    args = parser.parse_args(argv)

    try:
        brand_in = json.loads(args.json)
    except json.JSONDecodeError as exc:
        print(f"invalid JSON: {exc}", file=sys.stderr)
        return 1

    brand = merge_with_defaults(brand_in)
    palette = derive_palette(brand["primary_color_hex"])

    out_dir = pathlib.Path(args.out)
    (out_dir / "logo").mkdir(parents=True, exist_ok=True)

    tokens_path = out_dir / "tokens.md"
    voice_path = out_dir / "voice.md"
    wordmark_path = out_dir / "logo" / "wordmark.svg"
    wordmark_icon_path = out_dir / "logo" / "wordmark-icon.svg"
    favicon_path = out_dir / "logo" / "favicon.svg"
    guidelines_path = out_dir / "guidelines.html"

    # Write text files
    tokens_path.write_text(render_tokens_md(brand, palette), encoding="utf-8")
    voice_path.write_text(render_voice_md(brand), encoding="utf-8")

    # Logos
    wordmark_svg = render_wordmark_svg(brand["name"])
    wordmark_path.write_text(wordmark_svg, encoding="utf-8")

    direction = brand.get("logo_direction", "wordmark")
    wordmark_icon_svg: str | None = None
    if direction in ("wordmark_icon", "icon"):
        wordmark_icon_svg = render_wordmark_with_icon_svg(brand["name"])
        wordmark_icon_path.write_text(wordmark_icon_svg, encoding="utf-8")
    else:
        # Clean stale file if direction changed
        if wordmark_icon_path.exists():
            wordmark_icon_path.unlink()

    favicon_svg = render_favicon_svg(brand["name"])
    favicon_path.write_text(favicon_svg, encoding="utf-8")

    # Guidelines HTML — embed inline SVGs so currentColor inherits
    guidelines_path.write_text(
        render_guidelines_html(
            brand,
            palette,
            wordmark_inline=_strip_xml_decl(wordmark_svg),
            wordmark_icon_inline=_strip_xml_decl(wordmark_icon_svg) if wordmark_icon_svg else None,
            favicon_inline=_strip_xml_decl(favicon_svg),
        ),
        encoding="utf-8",
    )

    result = {
        "tokens_path": str(tokens_path),
        "voice_path": str(voice_path),
        "wordmark_path": str(wordmark_path),
        "wordmark_icon_path": str(wordmark_icon_path) if wordmark_icon_svg else None,
        "favicon_path": str(favicon_path),
        "guidelines_path": str(guidelines_path),
        "palette": palette,
        "name": brand["name"],
        "logo_direction": direction,
    }
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
