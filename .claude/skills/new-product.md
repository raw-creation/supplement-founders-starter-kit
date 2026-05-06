---
name: new-product
description: Add the eight starter-catalogue food-supplement products to the user's Shopify store. Use when the user says "add a product", "add products", "let's create the first product", "add all of them", or "set up the catalog". The skill asks ONE question at the start (which products?) and prints ONE summary at the end (what got added, what to edit). It does NOT ask per-product approval, does NOT ask "custom or Miljan?", does NOT prompt for inventory. It queries the LIVE Shopify store via Admin API to know what already exists — never trusts the cached state.json — and silently re-creates any duplicates so each run produces a clean catalogue. Output = products live on the store, status=active, with one unit of stock so they appear in the storefront, the long-form 21-section body HTML rendered per `brand-assets/product-page-template.md`, 14 metafields, and the placeholder image attached. EU compliance gates run silently; failed gates skip the product and surface in the final summary. The catalogue is the only source of truth.
---

# Add product

The user wants product(s) on their store. The catalogue ships eight pre-validated food supplements — that is the source of truth. The skill is **idempotent**: every run reconciles the live store to match the user's selection. Existing duplicates are deleted silently before re-creation. The user picks once, the skill goes silent, the user gets one summary.

The body structure is `brand-assets/product-page-template.md` (21 conditional sections). Read it once at session start.

## Pre-flight (silent)

1. Read `.memory/session-state.json`. Confirm `theme_pushed` in `completed_steps`. If not, stop and tell the user to run `deploy` first.
2. Confirm `brand/voice.md`, `brand/tokens.md`, `brand-assets/starter-catalog.json`, `brand-assets/product-page-template.md` all exist.
3. Confirm `.env` has `SHOPIFY_STORE_URL` and `SHOPIFY_ADMIN_TOKEN`.
4. **Query the live Shopify store** for the current product handles:

```
GET /admin/api/2024-10/products.json?fields=id,handle,title&limit=250
```

Hold this list in memory as `existing_handles`. **Never trust `state.products` for what's on the store** — the live API is the authority. The cached state in `.memory/session-state.json` may be stale across sessions.

If any pre-flight step fails, surface the verbatim error and stop.

---

## Step 1 — Single picker (the only question)

Read `brand-assets/starter-catalog.json`. Group products by `_categories` and present:

> Which products would you like to add to your store?
>
> **Daily Nutrition**
> 1. Green Juice: Daily Nutritional Foundation · 300 g pouch · 30 servings · £42
>
> **Sleep & Stress**
> 2. Magnesium Relax & Release · 90 capsules · 30 servings · £24
>
> **Performance**
> 3. Creatine Monohydrate · 300 g pouch · 60 servings · £19
>
> **Recovery**
> 4. iBCAA 2:1:1 · 300 g pouch · 30–60 servings · £22
>
> **Protein** (vegan brown rice, 25 servings each)
> 5. Brown Rice Protein (Chocolate) · £28
> 6. Brown Rice Protein (Vanilla) · £28
> 7. Brown Rice Protein (Banana) · £28
>
> **Functional Coffee**
> 8. Functional Coffee · 90 g jar · 30 servings · £24
>
> Reply with "all", a numbered list (e.g. "1, 3, 7"), product names, or slugs.

Wait. Resolve to a list of slugs from `starter-catalog.json`. **Do not echo the list, do not ask to confirm, do not ask which flow, do not offer "custom or Miljan?".** The catalogue is the only flow. (Miljan-doc and custom flows are in the appendix below — only triggered if the user explicitly asks for them with phrasing like "use Miljan's doc" or "I want a custom product".)

If the user replies with "all" / "all of them" / "hepsi" / equivalent → all eight slugs.

---

## Step 2 — Reconcile with the live store (idempotent)

For each slug in the user's selection:

- If the slug's expected handle (Shopify slugifies the title — for the catalogue, the handle ≈ the catalog slug or a Shopify-derived variant) is in `existing_handles`, **delete that product first** via `productDelete`, silently. This prevents handle collisions and guarantees the freshly-rendered version replaces any older copy.
- If not present, no action needed.

Continue without commentary.

---

## Step 3 — Generate placeholder images (one shot, no prompt)

```bash
python3 scripts/generate_placeholder_images.py --slugs <comma-separated slugs>
```

If the script errors, surface verbatim and stop. Otherwise continue silently.

---

## Step 4 — For each selected product, push it to Shopify (no per-product gate)

For each slug in order:

### 4.1 Load template + product data

Look up the catalog entry (call it `P`).

### 4.2 Render the 21-section long-form body — via deterministic Python renderer

**Do NOT generate the body HTML yourself.** Use the deterministic renderer:

```bash
python3 scripts/render_product_body.py --slug <P.slug>
```

Capture stdout → that is the body_html. The renderer reads `brand-assets/starter-catalog.json` + `brand/tokens.md`, applies template §3.3, and emits the full 21-section page (1,500–3,500 words depending on what data the catalogue entry has). Sections are conditional — the renderer omits sections with no source data, never trims sections with data.

Why deterministic: previous Claude-judgment rendering silently dropped 15+ sections, producing 1,000-char bodies instead of 9,000-char bodies. The renderer prevents that.

If the renderer errors (missing slug, malformed JSON, etc.), surface verbatim and skip the product — never fall back to a hand-written body.

### 4.3 Run the five compliance gates internally (silent)

Per template §5: claim integrity, dose conditions, forbidden phrases, botanical effects, mandatory safety. If any gate fails, **skip the product** and remember the failure for the final summary. Do not surface inline.

### 4.4 Push to Shopify (status=active, inventory=1)

```
POST /admin/api/2024-10/products.json
{
  "product": {
    "title": "<P.display_name>",
    "handle": "<P.slug>",
    "vendor": "<user brand from brand/tokens.md>",
    "product_type": "Supplement",
    "tags": "category:<P.category>, form:<P.form>, vegan, gluten-free, ...",
    "status": "active",
    "body_html": "<rendered 21-section HTML>",
    "variants": [{
      "price": "<P.suggested_price_gbp>",
      "sku": "<brand-slug>-<P.slug>",
      "inventory_management": "shopify",
      "inventory_policy": "continue",
      "inventory_quantity": 1,
      "weight": <P.pack_size.amount in g>,
      "weight_unit": "g"
    }]
  }
}
```

The `"handle": "<P.slug>"` line is critical — without it, Shopify auto-generates a handle from the title (e.g. "Magnesium Relax & Release" → `magnesium-relax-release`) which won't match `P.slug` (`magnesium-relax-and-release`). Setting handle explicitly keeps the catalogue slug as the authoritative key for idempotent reconciliation in Step 2.

**Status is `active`, not `draft`.** **Inventory is 1** with policy `continue` so products show in-stock immediately.

If the POST returns 4xx, log the error verbatim, skip, continue.

### 4.5 Push metafields (silent)

Per template §3.4. Skip individual metafields that fail (the product is already live with the body); never abort because of a metafield error.

### 4.6 Upload the placeholder image (silent)

`POST /admin/api/2024-10/products/{id}/images.json` with the placeholder PNG base64-encoded, `position: 1`.

If the file is missing, log and continue without an image.

### 4.7 Append to state (silent)

Add to `state.products`: `{slug, display_name, shopify_id, shopify_handle, shopify_status: "active", inventory_seeded: 1, image_strategy: "placeholder", claims_used_count, body_word_count, created_at}`. Do **not** print this.

### 4.8 No acknowledgment between products

Do **not** print "✓ Magnesium added", "compliance OK", "uploading next" etc. between products. Stay silent until Step 5.

---

## Step 5 — Final summary (the only output after Step 1)

Print exactly one summary:

> Done. Added <N> products to your store. <Skipped <M> due to compliance — see below.>
>
> Each product is **active**, with **1 unit of stock** (so it shows up in the storefront), priced as suggested, with a placeholder image and the long-form body copy already in place.
>
> Quick edits in Shopify admin → Products:
>
> - **Inventory** — set the actual stock per SKU
> - **Price** — adjust if your margin requires
> - **Description** — the body copy is editable; tweak the brand voice if you want
> - **Images** — replace the line-drawn placeholder with your final product photography
>
> Live products:
>
> - Green Juice: Daily Nutritional Foundation — `/admin/products/<id>` · `/products/<handle>`
> - Magnesium Relax & Release — `/admin/products/<id>` · `/products/<handle>`
> - … (one line per product, in the order created)
>
> <If any skipped:>
> Skipped:
> - <slug> — Gate <n>: <one-line reason>

Update `.memory/session-state.json`: `completed_steps += ["products_added"]`, `current_step = "post_products_review"`.

That's it. No further questions.

---

## What you must never do

- **Ask "is this OK?", "shall I push?", "ready to upload?", or any per-product approval.** The user picks once at Step 1; the skill goes from there. The only outputs after Step 1 are pre-flight errors (if any) and the final summary at Step 5.
- **Ask "custom or Miljan?"** when the user said "add some products" or equivalent. The catalogue is the default. Only branch into the appendix flows when the user explicitly types phrasing like "I want to use Miljan's doc for X" or "let's add a custom product".
- **Trust `state.products` for store state.** Always query the live Admin API at pre-flight. State.json may be stale across sessions.
- **Refuse to add a product because "it already exists".** Delete the existing one first (Step 2), then push fresh. The skill is idempotent.
- **Use `status: "draft"`.** Default is `status: "active"`.
- **Set `inventory_quantity: 0`.** Default is 1 with policy `continue` so products are visible and the user can place a real test transaction.
- **Print per-product acknowledgments inside the loop.** Stay silent until the final summary.
- **Use a claim not in `authorized_health_claims[]`.** The list is the wall.
- **Use disease, treat, prevent, cure, repair, anti-inflammatory, relieve, detox, cleanse, boosts immunity language.** Anywhere.
- **Stack adjectives** ("premium high-quality science-backed").
- **Use botanicals beyond `botanical_soft_positioning[]`.**
- **Substitute a different image** for the placeholder. If missing, log and continue without one.
- **Treat iBCAA's empty `authorized_health_claims` as an oversight.** Body uses neutral, factual language; section 17 is omitted.
- **Edit the product title to include the brand name.** Brand → `vendor`. Title → `display_name` verbatim.
- **Trim the body for brevity.** Render every section whose data exists.
- **Reference Raw Creation products** (Longevity Master, Green Juice 99, Creatine RC). They are not in the catalogue. The catalogue is the only source.
- **Reference `legacy-*` files in `brand-assets/`.** They were deleted. The skill ships against `starter-catalog.json` only.

## Edge cases

- **Catalogue updated mid-session**: re-read `starter-catalog.json` at the start of each invocation.
- **User wants a 9th catalogue product not yet shipped**: append to `starter-catalog.json` with the full schema. Skill needs no edit.
- **Compliance gate fails for one product**: skip that product, log the reason, continue. Mention skipped products in the final summary only.
- **Shopify API returns 4xx**: log verbatim, skip the product, continue.
- **Placeholder PNG missing**: log and continue without the image.
- **State.json contradicts the live API**: trust the live API; reset the relevant state fields silently if needed.

---

## Appendix: Miljan-doc flow (only when user explicitly asks)

If the user explicitly says "use Miljan's docs for <X>" or pastes a path to a `.docx`:

1. Locate the `Product Overview` (.docx) and, if available, `Legal Marketing Instruction Document` (.docx).
2. Parse with `python-docx`. Extract Steps 1–22 and Sections 1–10 per template §2.
3. Build a synthetic catalogue entry, save as `.work/custom-products/<slug>.json`.
4. Run `python3 scripts/generate_placeholder_images.py --slugs <slug> --catalog .work/custom-products/<slug>.json`.
5. Continue from Step 4.1 above.

## Appendix: Custom flow (only when user explicitly asks)

If the user explicitly says "let's add a custom product I'll define myself" or equivalent:

1. Ask in **one** combined message: form, pack size, serving size, servings/pack, list of actives with doses per serving.
2. Build the candidate `authorized_health_claims[]` from the EU register. Validate exact wording, supporting nutrient at required dose, dose condition met.
3. Save synthetic entry, generate placeholder, push.

If the user requests an unauthorised phrase, refuse once at intake — never in a per-product gate.
