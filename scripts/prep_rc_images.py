#!/usr/bin/env python3
"""
prep_rc_images.py - batch-prepare Rawcreation white-label images for the
user's brand.

Reads brand-assets/rawcreation-image-marks.json (the per-image overlay
spec) and produces .work/branded/<slug>/<out>.png for every entry.

The spec is version-locked. The kit author writes it once during kit
development by inspecting each supplier image; the in-session Claude
runs this script and uploads the results. No per-image judgement is
asked of the in-session model.

Usage:
    python3 scripts/prep_rc_images.py
        [--brand-name "PillsandPowders"]    override the JSON's brand_name
        [--products longevity-master-for-men,creatine-monohydrate-300g]
        [--clean]                            wipe .work/branded first
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys

from PIL import Image

KIT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT_ROOT / "scripts"))

from apply_brand_overlay import (  # noqa: E402
    apply_brand_mark,
    apply_erase,
    parse_hex,
)


SPEC_PATH = KIT_ROOT / "brand-assets" / "rawcreation-image-marks.json"
STOCK_DIR = KIT_ROOT / "brand-assets" / "rawcreation-stock"
OUT_DIR = KIT_ROOT / ".work" / "branded"


def process_image(img_spec: dict, *, supplier_folder: pathlib.Path,
                  out_dir: pathlib.Path, brand_name: str,
                  default_lockup_pct: float) -> pathlib.Path:
    src = supplier_folder / img_spec["src"]
    if not src.exists():
        raise FileNotFoundError(f"supplier image not found: {src}")

    img = Image.open(src).convert("RGBA")
    W, H = img.size

    for erase in img_spec.get("erases", []):
        x = int(erase["x_pct"] * W)
        y = int(erase["y_pct"] * H)
        w = int(erase["w_pct"] * W)
        h = int(erase["h_pct"] * H)
        bg_mode = erase.get("bg_mode", "median-ring")
        erase_bg = parse_hex(erase["erase_bg"]) if "erase_bg" in erase else None
        apply_erase(img, x, y, w, h, bg_mode=bg_mode, erase_bg=erase_bg)

    brand = img_spec.get("brand")
    if brand is not None:
        ink = parse_hex(brand.get("ink", "#111111"))
        align = brand.get("align", "center")
        lockup_pct = brand.get("lockup_height_pct", default_lockup_pct)
        lockup_h = max(8, int(lockup_pct * H))
        bx = int(brand["x_pct"] * W)
        by = int(brand["y_pct"] * H)
        style = brand.get("style", "wordmark_icon")
        apply_brand_mark(img, brand_name, bx, by, lockup_h, ink,
                         style=style, align=align)

    out_path = out_dir / img_spec["out"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in (".jpg", ".jpeg"):
        img.convert("RGB").save(out_path, quality=92)
    else:
        img.save(out_path)
    return out_path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--brand-name", default=None,
                   help="override brand name (defaults to spec's brand_name)")
    p.add_argument("--products", default=None,
                   help="comma-separated list of product slugs to process "
                        "(default: all)")
    p.add_argument("--clean", action="store_true",
                   help="wipe .work/branded before processing")
    args = p.parse_args()

    if not SPEC_PATH.exists():
        print(f"spec not found: {SPEC_PATH}", file=sys.stderr)
        return 1

    with open(SPEC_PATH) as f:
        spec = json.load(f)

    brand_name = args.brand_name or spec.get("brand_name") or "PillsandPowders"
    default_lockup_pct = spec.get("lockup_height_pct", 0.05)

    if args.clean and OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    selected_slugs = (
        set(s.strip() for s in args.products.split(","))
        if args.products else None
    )

    products = spec.get("products", {})
    total = 0
    for slug, prod in products.items():
        if selected_slugs and slug not in selected_slugs:
            continue
        supplier_folder = STOCK_DIR / prod["supplier_folder"]
        if not supplier_folder.exists():
            print(f"  SKIP {slug}: supplier folder missing "
                  f"({prod['supplier_folder']!r})", file=sys.stderr)
            continue

        out_dir = OUT_DIR / slug
        if args.clean and out_dir.exists():
            shutil.rmtree(out_dir)

        print(f"\n  {slug}  ({len(prod.get('images', []))} images, "
              f"{len(prod.get('dropped', []))} dropped)")
        for img_spec in prod.get("images", []):
            try:
                out_path = process_image(
                    img_spec,
                    supplier_folder=supplier_folder,
                    out_dir=out_dir,
                    brand_name=brand_name,
                    default_lockup_pct=default_lockup_pct,
                )
                rel = out_path.relative_to(KIT_ROOT)
                erase_n = len(img_spec.get("erases", []))
                print(f"    OK  {rel}  (erases={erase_n})")
                total += 1
            except Exception as e:
                print(f"    FAIL  {img_spec.get('out')}: {e}", file=sys.stderr)
                return 2

    print(f"\nDone. {total} images written to .work/branded/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
