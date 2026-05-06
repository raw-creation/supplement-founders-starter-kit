#!/usr/bin/env python3
"""
parse_brief.py — read a brand brief and emit structured JSON.

Usage:
    python3 scripts/parse_brief.py <path-to-brief>

Supported file types: .docx, .pdf, .txt, .md

Output: JSON to stdout with two top-level keys:
    {
        "raw_text": "<the full extracted text>",
        "first_pass": {
            "name_candidates": [...],
            "color_mentions":  [...],
            "mission_candidates": [...],
            "audience_descriptors": [...],
            "tagline_candidates": [...],
            "voice_words":     [...],
            "product_types":   [...],
            "differentiator_candidates": [...]
        },
        "raw_path": "<path>",
        "extracted_to": ".work/brief-raw.txt"
    }

The first_pass is a *hint*. The skill (brief-parse.md) reads raw_text and applies
its own judgement; first_pass exists only to seed obvious matches and surface
them for confirmation.

Errors are written to stderr; exit code is 0 on success, 1 on file errors,
2 on extraction errors.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Iterable


# ──────────────────────────────────────────────────────────────────────
# Extractors per file type
# ──────────────────────────────────────────────────────────────────────
def extract_text(path: pathlib.Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return _extract_docx(path)
    if suffix == ".pdf":
        return _extract_pdf(path)
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="replace")
    raise ValueError(
        f"Unsupported file type: {suffix}. Use .docx, .pdf, .txt, or .md."
    )


def _extract_docx(path: pathlib.Path) -> str:
    try:
        import docx  # python-docx
    except ImportError:
        raise RuntimeError(
            "python-docx is not installed. Run: pip install python-docx"
        )
    document = docx.Document(str(path))
    parts: list[str] = []
    for p in document.paragraphs:
        text = p.text.strip()
        if text:
            parts.append(text)
    # Also pull table cells, briefs sometimes use them.
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                t = cell.text.strip()
                if t:
                    parts.append(t)
    return "\n".join(parts)


def _extract_pdf(path: pathlib.Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RuntimeError("pypdf is not installed. Run: pip install pypdf")
    reader = PdfReader(str(path))
    chunks: list[str] = []
    for page in reader.pages:
        try:
            chunks.append(page.extract_text() or "")
        except Exception as exc:  # noqa: BLE001
            chunks.append(f"[page extraction failed: {exc}]")
    return "\n".join(chunks)


# ──────────────────────────────────────────────────────────────────────
# First-pass field guesses
# ──────────────────────────────────────────────────────────────────────
HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
NAMED_COLOR_RE = re.compile(
    r"\b(?:apothecary green|sage|olive|forest|bottle green|navy|charcoal|"
    r"clay|terracotta|beige|cream|stone|black|off-white|warm white|"
    r"deep navy|deep green|muted green|earth|earthy)\b",
    re.IGNORECASE,
)
VOICE_WORDS = {
    "calm", "bold", "clinical", "playful", "warm", "industrial",
    "minimal", "minimalist", "anti-hype", "honest", "factual",
    "understated", "premium", "raw", "transparent", "direct",
    "no-nonsense", "scientific", "human", "bright", "soft",
    "grounded", "quiet", "confident", "modern", "editorial",
}
PRODUCT_TYPES = {
    "capsules": ["capsule", "pill", "tablet"],
    "powders":  ["powder", "blend", "mix", "drink mix"],
    "liquids":  ["liquid", "tincture", "drops", "shot"],
    "gummies":  ["gummy", "gummies", "chew"],
}
AUDIENCE_KEYWORDS = (
    "customers", "audience", "target", "for people",
    "who", "buyers", "consumers", "men", "women",
)
DIFFERENTIATOR_KEYWORDS = (
    "no middleman", "no influencer", "no bs", "no hype",
    "factory", "in-house", "we make", "we own", "made in",
    "direct", "transparent", "vote", "voting", "weekly batch",
    "small batch", "certified", "iso", "gmp", "efsa",
)


def first_pass(text: str) -> dict:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    lower = text.lower()

    # Name candidates: short capitalised lines (3-40 chars, < 6 words),
    # appearing in the first 25 lines.
    name_candidates: list[str] = []
    for ln in lines[:25]:
        if 3 <= len(ln) <= 40 and len(ln.split()) <= 6 and any(c.isupper() for c in ln):
            # Skip lines that look like sentences with terminal punctuation.
            if not ln.endswith((".", "?", "!", ":", ",", ";")):
                name_candidates.append(ln)
    name_candidates = _dedupe(name_candidates)[:5]

    # Colors: hex codes + named colors
    color_mentions = _dedupe(
        [m.group(0) for m in HEX_RE.finditer(text)]
        + [m.group(0).lower() for m in NAMED_COLOR_RE.finditer(text)]
    )

    # Mission: sentences containing "we", "our", "the brand" with a verb-of-purpose
    mission_candidates: list[str] = []
    for sentence in _split_sentences(text):
        s = sentence.strip()
        if 30 < len(s) < 220 and re.search(
            r"\b(we|our|the brand|this brand)\b.*\b(make|produce|deliver|ship|build|help|stand|exist|believe)\b",
            s,
            re.IGNORECASE,
        ):
            mission_candidates.append(s)
    mission_candidates = mission_candidates[:5]

    # Audience: sentences mentioning audience keywords
    audience_descriptors: list[str] = []
    for sentence in _split_sentences(text):
        s = sentence.strip()
        if 20 < len(s) < 220 and any(k in s.lower() for k in AUDIENCE_KEYWORDS):
            audience_descriptors.append(s)
    audience_descriptors = audience_descriptors[:5]

    # Tagline: short standalone lines < 70 chars, often near the top or grouped
    tagline_candidates: list[str] = [
        ln for ln in lines
        if 6 <= len(ln) <= 70 and ln not in name_candidates
        and not ln.endswith((":", "?"))
        and len(ln.split()) <= 12
    ][:10]

    # Voice words: explicit mentions
    voice_words = sorted({
        w for w in VOICE_WORDS if re.search(rf"\b{re.escape(w)}\b", lower)
    })

    # Product types: detect from keywords
    product_types: list[str] = []
    for category, keywords in PRODUCT_TYPES.items():
        if any(k in lower for k in keywords):
            product_types.append(category)

    # Differentiators
    differentiator_candidates: list[str] = []
    for sentence in _split_sentences(text):
        s = sentence.strip()
        if 15 < len(s) < 220 and any(k in s.lower() for k in DIFFERENTIATOR_KEYWORDS):
            differentiator_candidates.append(s)
    differentiator_candidates = differentiator_candidates[:5]

    return {
        "name_candidates": name_candidates,
        "color_mentions": color_mentions,
        "mission_candidates": mission_candidates,
        "audience_descriptors": audience_descriptors,
        "tagline_candidates": tagline_candidates,
        "voice_words": voice_words,
        "product_types": product_types,
        "differentiator_candidates": differentiator_candidates,
    }


def _split_sentences(text: str) -> Iterable[str]:
    # Lightweight sentence splitter, no NLTK dep needed.
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", text.replace("\n", " "))
    for p in parts:
        if p:
            yield p


def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        key = it.lower()
        if key not in seen:
            seen.add(key)
            out.append(it)
    return out


# ──────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────
def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: parse_brief.py <path-to-brief>", file=sys.stderr)
        return 1

    raw_path = pathlib.Path(argv[1]).expanduser().resolve()
    if not raw_path.exists():
        print(f"file not found: {raw_path}", file=sys.stderr)
        return 1

    try:
        text = extract_text(raw_path)
    except (RuntimeError, ValueError) as exc:
        print(f"extract failed: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"unexpected extract error: {exc}", file=sys.stderr)
        return 2

    if not text.strip():
        print("no text extracted from file (might be a scanned PDF or empty doc)", file=sys.stderr)
        return 2

    # Cache raw text for the skill to re-read.
    work_dir = pathlib.Path(".work")
    work_dir.mkdir(exist_ok=True)
    raw_dump = work_dir / "brief-raw.txt"
    raw_dump.write_text(text, encoding="utf-8")

    payload = {
        "raw_path": str(raw_path),
        "extracted_to": str(raw_dump),
        "raw_text": text,
        "first_pass": first_pass(text),
    }
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
