#!/usr/bin/env python3
"""
Render a product's full long-form body HTML deterministically from a catalogue
entry. Replaces the previous Claude-judgment-based rendering, which was
silently dropping 15+ of the 21 sections.

Reads brand-assets/starter-catalog.json + brand/tokens.md (for the user's
brand name → manufacturer attribution line). Prints the rendered HTML to
stdout, or with --push pushes it directly to the live Shopify store via
Admin API (replacing the body_html on the existing product with that handle).

Usage:
    # Render to stdout for one product
    python3 scripts/render_product_body.py --slug magnesium-relax-and-release

    # Render all and push to the live store (updates body_html on each)
    python3 scripts/render_product_body.py --all --push

    # Render all to disk (for inspection)
    python3 scripts/render_product_body.py --all --out .work/rendered-bodies
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "brand-assets" / "starter-catalog.json"
TOKENS_PATH = ROOT / "brand" / "tokens.md"


# ─────────────────────────── helpers ───────────────────────────

def load_brand_name() -> str:
    """Read brand name from brand/tokens.md."""
    if not TOKENS_PATH.exists():
        return "[Your Brand]"
    text = TOKENS_PATH.read_text()
    m = re.search(r"(?im)^\s*(?:brand|name)\s*[:=]\s*(.+?)\s*$", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"^#\s+(.+?)\s*$", text, flags=re.MULTILINE)
    if m:
        return m.group(1).strip()
    return "[Your Brand]"


def load_env() -> dict:
    """Try a few env file locations, return store + token."""
    for candidate in [".env", ".env.new-store", "../.env.new-store"]:
        p = ROOT / candidate
        if p.exists():
            out = {}
            for line in p.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k] = v.strip()
            if "SHOPIFY_STORE_URL" in out and "SHOPIFY_ADMIN_TOKEN" in out:
                return out
    # Also try Pills and Powders project root
    pills_root = Path("/Users/emredag/Desktop/Pills and Powders")
    p = pills_root / ".env.new-store"
    if p.exists():
        out = {}
        for line in p.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k] = v.strip()
        return out
    sys.exit("No .env file with SHOPIFY_STORE_URL + SHOPIFY_ADMIN_TOKEN found")


# ─────────────────────────── rendering ───────────────────────────

def h(t: str) -> str:
    """HTML-escape, but preserve already-encoded HTML entities."""
    return escape(t or "", quote=False)


def render_body(P: dict, brand_name: str) -> str:
    """Render the 21-section long-form body. Conditional on data availability."""
    parts: list[str] = []

    # 1. Hero strip
    fmt = P.get("format_descriptor") or ""
    headlines = P.get("compliant_headlines") or []
    headline = headlines[0] if headlines else P.get("display_name", "")
    brand_story_short = P.get("compliant_brand_story") or ""
    if fmt or headline or brand_story_short:
        if fmt:
            parts.append(f'<p class="pp-eyebrow">{h(fmt)}</p>')
        if headline:
            parts.append(f"<h2>{h(headline)}</h2>")
        if brand_story_short:
            parts.append(f"<p>{h(brand_story_short)}</p>")

    # 2. What it is
    purpose = P.get("purpose_of_use") or ""
    designed_for = P.get("designed_for_bullets") or []
    if purpose or designed_for or brand_story_short:
        parts.append("<h3>What it is</h3>")
        if purpose:
            parts.append(f"<p>{h(purpose)}</p>")
        elif brand_story_short:
            # Step-doc products: re-use brand_story as long-form intro
            pass  # already in hero, don't duplicate
        if designed_for:
            parts.append("<p><strong>Designed for individuals looking to:</strong></p>")
            parts.append("<ul>")
            for b in designed_for:
                parts.append(f"<li>{h(b)}</li>")
            parts.append("</ul>")

    # 3. Hero testimonial
    ht = P.get("hero_testimonial")
    if ht and ht.get("quote"):
        parts.append("<blockquote>")
        parts.append(f'"{h(ht["quote"])}"')
        if ht.get("name"):
            parts.append(f'<cite>— {h(ht["name"])}</cite>')
        parts.append("</blockquote>")

    # 4. Why you'll love it
    why = P.get("why_youll_love_it")
    if why:
        parts.append("<h3>Why you'll love it</h3>")
        parts.append(f"<p>{h(why)}</p>")

    # 5. Top benefits
    top = P.get("top_benefits") or []
    key_benefits = P.get("key_benefits") or []
    if top:
        parts.append("<h3>Key benefits</h3>")
        parts.append("<ul>")
        for b in top:
            parts.append(f"<li>{h(b)}</li>")
        parts.append("</ul>")
    elif key_benefits:
        parts.append("<h3>Key benefits</h3>")
        for kb in key_benefits:
            label = kb.get("label", "")
            narr = kb.get("narrative", "")
            if label:
                parts.append(f"<h4>{h(label)}</h4>")
            if narr:
                parts.append(f"<p>{h(narr)}</p>")

    # 6. Key health benefits — multi-section
    khb = P.get("key_health_benefits_long") or []
    if khb:
        parts.append("<h3>Key health benefits</h3>")
        for b in khb:
            label = b.get("label", "")
            narr = b.get("narrative", "")
            if label:
                parts.append(f"<h4>{h(label)}</h4>")
            if narr:
                parts.append(f"<p>{h(narr)}</p>")

    # 7. USP block
    usp_headline = P.get("usp_headline") or ""
    usp_bullets = P.get("usp_bullets_detailed") or []
    if usp_headline and usp_bullets:
        parts.append(f"<h3>{h(usp_headline)}</h3>")
        for b in usp_bullets:
            label = b.get("label", "")
            body = b.get("body", "")
            if label and body:
                parts.append(f"<p><strong>{h(label)}.</strong> {h(body)}</p>")
            elif body:
                parts.append(f"<p>{h(body)}</p>")

    # 8. Every daily serving contains
    serv = P.get("every_serving_contains") or []
    if serv:
        parts.append("<h3>Every daily serving contains</h3>")
        parts.append("<ul>")
        for b in serv:
            parts.append(f"<li>{h(b)}</li>")
        parts.append("</ul>")

    # 9. How to use
    directions = P.get("directions") or ""
    if directions:
        parts.append("<h3>How to use</h3>")
        parts.append(f"<p>{h(directions)}</p>")

    # 10. Active ingredients per serving
    actives = P.get("actives_per_serving") or []
    ing_narr = P.get("ingredient_narrative")
    if actives or ing_narr:
        parts.append("<h3>Active ingredients per serving</h3>")
        if actives:
            parts.append("<ul>")
            for a in actives:
                name = a.get("name", "")
                amt = a.get("amount", "")
                nrv = a.get("nrv_pct")
                line = f"{h(name)} — {h(amt)}"
                if nrv is not None:
                    line += f" — {nrv}% NRV"
                parts.append(f"<li>{line}</li>")
            parts.append("</ul>")
        if ing_narr:
            parts.append(f"<p>{h(ing_narr)}</p>")

    # 11. Nutritional value table
    n100 = P.get("nutritional_per_100g")
    nserv = P.get("nutritional_per_serving")
    if n100 and nserv:
        parts.append("<h3>Nutritional value</h3>")
        parts.append("<table>")
        parts.append("<thead><tr><th>Per</th><th>100 g</th><th>1 serving</th></tr></thead>")
        parts.append("<tbody>")
        rows = [
            ("Energy",
             f"{n100.get('energy_kj','-')} kJ / {n100.get('energy_kcal','-')} kcal",
             f"{nserv.get('energy_kj','-')} kJ / {nserv.get('energy_kcal','-')} kcal"),
            ("Fat", f"{n100.get('fat_g','-')} g", f"{nserv.get('fat_g','-')} g"),
            ("of which saturates", f"{n100.get('saturated_fat_g','-')} g", f"{nserv.get('saturated_fat_g','-')} g"),
            ("Carbohydrate", f"{n100.get('carbohydrate_g','-')} g", f"{nserv.get('carbohydrate_g','-')} g"),
            ("of which sugars", f"{n100.get('sugars_g','-')} g", f"{nserv.get('sugars_g','-')} g"),
            ("Protein", f"{n100.get('protein_g','-')} g", f"{nserv.get('protein_g','-')} g"),
            ("Fibre", f"{n100.get('fibre_g','-')} g", f"{nserv.get('fibre_g','-')} g"),
            ("Salt", f"{n100.get('salt_g','-')} g", f"{nserv.get('salt_g','-')} g"),
        ]
        for r in rows:
            parts.append(f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td></tr>")
        parts.append("</tbody></table>")

    # 12. Real customers, real experiences (block A)
    ta = P.get("testimonials_block_a") or []
    if ta:
        parts.append("<h3>Real customers, real experiences</h3>")
        for t in ta:
            parts.append("<blockquote>")
            parts.append(f"★★★★★ \"{h(t.get('quote',''))}\"")
            if t.get("name"):
                parts.append(f"<cite>— {h(t['name'])}</cite>")
            parts.append("</blockquote>")

    # 13. Science behind / Scientific evidence
    sb = P.get("science_block") or []
    sci = P.get("scientific_evidence") or []
    if sb:
        parts.append(f"<h3>The science behind {h(P.get('display_name',''))}</h3>")
        parts.append("<ul>")
        for line in sb:
            parts.append(f"<li>{h(line)}</li>")
        parts.append("</ul>")
    elif sci:
        parts.append("<h3>Scientific evidence</h3>")
        parts.append("<p>Selected peer-reviewed references on the active ingredients used in this product.</p>")
        parts.append("<ul>")
        for c in sci:
            citation = c.get("citation", "")
            url = c.get("url", "")
            if url:
                parts.append(f'<li><a href="{h(url)}">{h(citation)}</a></li>')
            else:
                parts.append(f"<li>{h(citation)}</li>")
        parts.append("</ul>")

    # 14. Real stories, real experiences (block B)
    tb = P.get("testimonials_block_b") or []
    if tb:
        parts.append("<h3>Real stories, real experiences</h3>")
        for t in tb:
            parts.append("<blockquote>")
            parts.append(f"★★★★★ \"{h(t.get('quote',''))}\"")
            if t.get("name"):
                parts.append(f"<cite>— {h(t['name'])}</cite>")
            parts.append("</blockquote>")

    # 15. Compare your routine
    cr = P.get("compare_routine")
    if cr and (cr.get("subhead") or cr.get("cta")):
        parts.append("<h3>Compare your routine</h3>")
        if cr.get("subhead"):
            parts.append(f"<p>{h(cr['subhead'])}</p>")

    # 16. Recipes
    recipes = P.get("recipes") or []
    if recipes:
        parts.append(f"<h3>Delicious ways to enjoy {h(P.get('display_name',''))}</h3>")
        for r in recipes:
            if r.get("name"):
                parts.append(f"<h4>{h(r['name'])}</h4>")
            if r.get("tagline"):
                parts.append(f"<p><em>{h(r['tagline'])}</em></p>")
            if r.get("method"):
                parts.append(f"<p>{h(r['method'])}</p>")

    # 17. Authorised health claims (omit if empty)
    claims = P.get("authorized_health_claims") or []
    if claims:
        parts.append("<h3>Authorised health claims</h3>")
        parts.append("<ul>")
        for c in claims:
            claim = c.get("claim", "")
            sup = c.get("supporting_nutrients") or []
            line = f'<strong>"{h(claim)}"</strong>'
            if sup:
                line += f" — {h(', '.join(sup))}"
            parts.append(f"<li>{line}</li>")
        parts.append("</ul>")

    # 18. FAQ
    faq = P.get("faq") or []
    if faq:
        parts.append("<h3>Got questions? We've got answers.</h3>")
        for qa in faq:
            q = qa.get("q", "")
            a = qa.get("a", "")
            if q:
                parts.append(f"<h4>{h(q)}</h4>")
            if a:
                parts.append(f"<p>{h(a)}</p>")

    # 19. Final CTA
    fc = P.get("final_cta")
    if fc and fc.get("subhead"):
        parts.append(f"<h3>Make {h(P.get('display_name',''))} part of your daily routine</h3>")
        parts.append(f"<p>{h(fc['subhead'])}</p>")

    # 20. Important information (mandatory safety + warnings)
    warnings = P.get("warnings") or []
    parts.append("<h3>Important information</h3>")
    parts.append("<ul>")
    parts.append("<li>Food supplements should not be used as a substitute for a varied, balanced diet and a healthy lifestyle.</li>")
    parts.append("<li>Do not exceed the recommended daily dose.</li>")
    parts.append("<li>Keep out of reach of young children.</li>")
    for w in warnings:
        parts.append(f"<li>{h(w)}</li>")
    parts.append("</ul>")

    # 21. Made in the UK
    parts.append("<h3>Made in the UK</h3>")
    parts.append(
        f'<p>Manufactured in the UK by Rawcreation Ltd, Boundary Road, NR31 0FB. '
        f'Distributed by {h(brand_name)}.</p>'
    )

    return "\n".join(parts)


# ─────────────────────────── push helpers ───────────────────────────

def shopify_get_products(store: str, token: str) -> list[dict]:
    req = urllib.request.Request(
        f"https://{store}/admin/api/2024-10/products.json?fields=id,handle,title&limit=250",
        headers={"X-Shopify-Access-Token": token},
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())["products"]


def shopify_update_body(store: str, token: str, product_id: int, body_html: str) -> tuple[bool, str]:
    body = json.dumps({"product": {"id": product_id, "body_html": body_html}}).encode()
    req = urllib.request.Request(
        f"https://{store}/admin/api/2024-10/products/{product_id}.json",
        data=body,
        method="PUT",
        headers={"X-Shopify-Access-Token": token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as r:
            json.loads(r.read())
            return True, ""
    except urllib.error.HTTPError as e:
        return False, f"{e.code} {e.read().decode(errors='replace')[:300]}"


# ─────────────────────────── main ───────────────────────────

def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--slug", help="single product slug to render")
    g.add_argument("--all", action="store_true", help="render all catalogue products")
    ap.add_argument("--push", action="store_true", help="PUT body_html to live Shopify product (matched by handle = slug)")
    ap.add_argument("--out", help="write rendered HTML to .work/<dir>/<slug>.html instead of stdout")
    args = ap.parse_args()

    catalog = json.loads(CATALOG_PATH.read_text())
    products = catalog["products"]
    if args.slug:
        products = [p for p in products if p["slug"] == args.slug]
        if not products:
            sys.exit(f"No product with slug '{args.slug}'")

    brand_name = load_brand_name()

    if args.push:
        env = load_env()
        store = env["SHOPIFY_STORE_URL"]
        token = env["SHOPIFY_ADMIN_TOKEN"]
        live = {p["handle"]: p for p in shopify_get_products(store, token)}
        print(f"Pushing rendered bodies to {store}")
        for P in products:
            slug = P["slug"]
            html = render_body(P, brand_name)
            live_p = live.get(slug)
            if not live_p:
                print(f"  ⚠ {slug}: no live product with this handle, skip")
                continue
            ok, err = shopify_update_body(store, token, live_p["id"], html)
            mark = "✓" if ok else "✗"
            n_h3 = html.count("<h3>")
            n_h4 = html.count("<h4>")
            n_bq = html.count("<blockquote>")
            print(f"  {mark} {slug}: {len(html)} chars, h3={n_h3} h4={n_h4} bq={n_bq}{' — ' + err if err else ''}")
        return

    if args.out:
        out_dir = ROOT / ".work" / args.out
        out_dir.mkdir(parents=True, exist_ok=True)
        for P in products:
            html = render_body(P, brand_name)
            (out_dir / f"{P['slug']}.html").write_text(html)
            n_h3 = html.count("<h3>")
            n_h4 = html.count("<h4>")
            n_bq = html.count("<blockquote>")
            print(f"  ✓ {P['slug']}: {len(html)} chars, h3={n_h3} h4={n_h4} bq={n_bq}")
        return

    # Default: print to stdout (single product expected)
    for P in products:
        print(render_body(P, brand_name))


if __name__ == "__main__":
    main()
