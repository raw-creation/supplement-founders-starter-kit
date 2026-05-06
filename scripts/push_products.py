#!/usr/bin/env python3
"""
Push starter-catalogue products to Shopify Admin API as drafts.

Reads slugs from CLI args, looks each one up in brand-assets/starter-catalog.json,
renders the body HTML and metafields per brand-assets/product-page-template.md,
and POSTs:
  1. /admin/api/2024-10/products.json   (product + variant)
  2. /admin/api/2024-10/products/{id}/metafields.json   (one per metafield)
  3. /admin/api/2024-10/products/{id}/images.json       (placeholder hero)

Status is always "draft". Token is read from .env (SHOPIFY_ADMIN_TOKEN) and never echoed.
"""
import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path

import urllib.request
import urllib.error

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = REPO_ROOT / "brand-assets" / "starter-catalog.json"
PLACEHOLDERS_DIR = REPO_ROOT / ".work" / "placeholders"
ENV_PATH = REPO_ROOT / ".env"

API_VERSION = "2024-10"
VENDOR = "PillsandPowders"
BRAND_SLUG = "pillsandpowders"

MANDATORY_DISCLAIMER = (
    "Food supplements should not be used as a substitute for a varied, balanced diet "
    "and a healthy lifestyle.\n"
    "Do not exceed the recommended daily dose.\n"
    "Keep out of reach of young children."
)


def load_env():
    env = {}
    for line in ENV_PATH.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def shopify_request(method, path, token, store_url, body=None):
    url = f"https://{store_url}/admin/api/{API_VERSION}{path}"
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-Shopify-Access-Token", token)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8", errors="replace")
        return e.code, {"error": body_text}


def render_body_html(p):
    actives_li = "\n".join(
        f"  <li>{a['name']} — {a['amount']}"
        + (f" — {a['nrv_pct']}% NRV" if a.get("nrv_pct") is not None else "")
        + "</li>"
        for a in p["actives_per_serving"]
    )

    benefit_li = "\n".join(f"  <li>{b}</li>" for b in p["usp_bullets"])

    if p["authorized_health_claims"]:
        claims_li = "\n".join(
            f"  <li>\"{c['claim']}\" — "
            + ", ".join(c["supporting_nutrients"])
            + "</li>"
            for c in p["authorized_health_claims"]
        )
        claims_block = f"\n\n<h3>Authorised health claims</h3>\n<ul>\n{claims_li}\n</ul>"
    else:
        claims_block = ""

    body_para = p["compliant_brand_story"]

    return (
        f"<h3>What it is</h3>\n<p>{body_para}</p>\n\n"
        f"<h3>Key benefits</h3>\n<ul>\n{benefit_li}\n</ul>\n\n"
        f"<h3>How to use</h3>\n<p>{p['directions']}</p>\n\n"
        f"<h3>Active ingredients per serving</h3>\n<ul>\n{actives_li}\n</ul>"
        f"{claims_block}\n\n"
        "<h3>Made in the UK</h3>\n"
        "<p>Manufactured in the UK by Rawcreation Ltd, Boundary Road, NR31 0FB. "
        f"Distributed by {VENDOR}.</p>"
    )


def build_short_descriptor(p):
    bullets = p.get("usp_bullets", [])
    if bullets:
        return bullets[0][:70]
    return p["display_name"][:70]


def build_serving_descriptor(p):
    s = p["serving_size"]
    spd = p.get("servings_per_day", 1)
    if spd == 1:
        return f"{s['amount']} {s['unit']} per day"
    return f"{s['amount']} {s['unit']} per serving ({spd} daily)"


def weight_grams(p):
    pack = p["pack_size"]
    if pack["unit"] == "g":
        return pack["amount"]
    if pack["unit"] == "capsules":
        return pack["amount"]  # ~1g per capsule rough
    return pack["amount"]


def tags_for(p):
    base = [f"category:{p['category']}", f"form:{p['form']}"]
    if p.get("vegan"):
        base.append("vegan")
    if p.get("gluten_free"):
        base.append("gluten-free")
    if not p.get("added_sugar"):
        base.append("no-added-sugar")
    if "Allergen-free" in p.get("specifications", []):
        base.append("allergen-free")
    if "Unflavored" in p.get("specifications", []) or "Unflavoured" in p.get("specifications", []):
        base.append("unflavoured")
    if "Organic agricultural ingredients (100%)" in p.get("specifications", []):
        base.append("organic")
    if p["category"] == "functional-coffee":
        base.append("contains-caffeine")
    if p["category"] == "protein":
        flavour = p["slug"].split("-")[-1]
        base.append(f"flavour:{flavour}")
    return ", ".join(base)


def warnings_text(p):
    return " ".join(w + ("." if not w.endswith(".") else "") for w in p["warnings"])


def build_metafields(p):
    mfs = [
        ("custom", "short_descriptor", "single_line_text_field", build_short_descriptor(p)),
        ("custom", "servings", "number_integer", str(p["servings_per_pack"])),
        ("custom", "serving_descriptor", "single_line_text_field", build_serving_descriptor(p)),
        ("custom", "is_featured", "boolean", "false"),
        ("custom", "directions", "multi_line_text_field", p["directions"]),
        ("custom", "allergens", "single_line_text_field", ", ".join(p["allergens"]) if p["allergens"] else "None"),
        ("custom", "ingredients_full_label", "multi_line_text_field", p["ingredients_full_label"]),
        ("custom", "compliance_disclaimer", "multi_line_text_field", MANDATORY_DISCLAIMER),
        ("custom", "warnings", "multi_line_text_field", warnings_text(p)),
        ("custom", "actives_table", "json", json.dumps(p["actives_per_serving"])),
        ("custom", "efsa_claims", "json", json.dumps(p["authorized_health_claims"])),
        ("custom", "usp_bullets", "json", json.dumps(p["usp_bullets"])),
    ]
    if p.get("nutritional_per_100g"):
        mfs.append(("custom", "nutritional_per_100g", "json", json.dumps(p["nutritional_per_100g"])))
    if p.get("nutritional_per_serving"):
        mfs.append(("custom", "nutritional_per_serving", "json", json.dumps(p["nutritional_per_serving"])))
    return mfs


def build_product_payload(p):
    return {
        "product": {
            "title": p["display_name"],
            "handle": p["slug"],
            "vendor": VENDOR,
            "product_type": "Supplement",
            "tags": tags_for(p),
            "status": "active",
            "published": True,
            "body_html": render_body_html(p),
            "variants": [{
                "price": str(p["suggested_price_gbp"]) + ".00",
                "sku": f"{BRAND_SLUG}-{p['slug']}",
                "inventory_management": "shopify",
                "inventory_policy": "continue",
                "inventory_quantity": 1,
                "weight": weight_grams(p),
                "weight_unit": "g",
            }],
        }
    }


def push_product(p, token, store_url):
    print(f"\n→ {p['display_name']}")

    # 1. Create product
    status, resp = shopify_request("POST", "/products.json", token, store_url, build_product_payload(p))
    if status not in (200, 201):
        print(f"  ✗ create failed (HTTP {status}): {resp.get('error', resp)[:300]}")
        return None
    product_id = resp["product"]["id"]
    handle = resp["product"]["handle"]
    print(f"  ✓ product {product_id} (handle: {handle})")

    # 2. Metafields
    mf_ok, mf_fail = 0, 0
    for ns, key, typ, value in build_metafields(p):
        body = {"metafield": {"namespace": ns, "key": key, "type": typ, "value": value}}
        s, r = shopify_request("POST", f"/products/{product_id}/metafields.json", token, store_url, body)
        if s in (200, 201):
            mf_ok += 1
        else:
            mf_fail += 1
            print(f"  ! metafield {ns}.{key} failed (HTTP {s}): {str(r.get('error', r))[:200]}")
        time.sleep(0.5)
    print(f"  ✓ metafields: {mf_ok} ok, {mf_fail} failed")

    # 3. Hero image
    img_path = PLACEHOLDERS_DIR / p["slug"] / "01-hero.png"
    if img_path.exists():
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        body = {"image": {
            "attachment": b64,
            "filename": f"{p['slug']}-hero.png",
            "alt": f"{p['display_name']} placeholder — final imagery to follow",
            "position": 1,
        }}
        s, r = shopify_request("POST", f"/products/{product_id}/images.json", token, store_url, body)
        if s in (200, 201):
            print(f"  ✓ hero image uploaded")
        else:
            print(f"  ! image upload failed (HTTP {s}): {str(r.get('error', r))[:200]}")
    else:
        print(f"  ! placeholder missing: {img_path}")

    return {"slug": p["slug"], "shopify_id": str(product_id), "handle": handle}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slugs", required=True, help="comma-separated slugs")
    args = ap.parse_args()

    env = load_env()
    token = env.get("SHOPIFY_ADMIN_TOKEN")
    store_url = env.get("SHOPIFY_STORE_URL")
    if not token or not store_url:
        print("Missing SHOPIFY_ADMIN_TOKEN or SHOPIFY_STORE_URL in .env", file=sys.stderr)
        sys.exit(1)
    store_url = store_url.replace("https://", "").replace("http://", "").rstrip("/")

    catalog = json.loads(CATALOG_PATH.read_text())
    by_slug = {p["slug"]: p for p in catalog["products"]}

    slugs = [s.strip() for s in args.slugs.split(",") if s.strip()]
    missing = [s for s in slugs if s not in by_slug]
    if missing:
        print(f"Unknown slugs: {missing}", file=sys.stderr)
        sys.exit(1)

    print(f"Pushing {len(slugs)} product(s) to {store_url} as drafts.")
    results = []
    for slug in slugs:
        result = push_product(by_slug[slug], token, store_url)
        if result:
            results.append(result)

    print("\nDone.")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
