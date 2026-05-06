# Shopify product page template

Canonical mapping from Miljan's source documents to Shopify product page fields, with character limits, formatting rules, and compliance checkpoints.

This is the contract the `new-product` skill obeys. To change what the product page looks like across the kit, change this file — the skill consumes it.

---

## 1. Input

The skill expects one or more of the following per product, in this priority order:

1. **Miljan's "Product Overview" document** (`.docx`) — contains the 22-Step marketing structure (Product Name through Authorised Health Claims).
2. **Miljan's "Legal Marketing Instruction Document"** (`.docx`) — contains the 10-section legal compliance framework (claims table, forbidden language, brand story).
3. **Catalog entry** in `brand-assets/starter-catalog.json` — pre-validated equivalent of (1) + (2) for the seven shipped starter products.

If both (1) and (2) are present, (2) is the **legal authority** — every claim used must be in its Section 2 table; every phrase used must clear its Section 5 forbidden list. (1) supplies the marketing structure. (3) is the fallback when neither doc is available; it has both layers fused.

The skill never invents content. If a section's source field is empty, the section is **omitted** from the output, not faked.

---

## 2. Source-doc field map

The 22 Steps of Miljan's Product Overview map to canonical fields:

| Step | Miljan name | Canonical field | Notes |
| --- | --- | --- | --- |
| 1 | Product Name | `title` | Becomes Shopify product title verbatim |
| 2 | Heading | `subtitle` | Hero subtitle on the product page |
| 3 | Size / Servings / Daily Amount | `format_descriptor` | Single line, " | " separator |
| 4 | 4 Short Benefit Bullet Points | `top_benefits[]` | Exactly 4, used in hero |
| 5 | Single Testimonial | `hero_testimonial` | One quote with name |
| 6 | Description (≤150 words) | `description_body` | Body main paragraph |
| 7 | Ingredients (No Dosages) | `ingredients_short` | Comma-separated names |
| 8 | How to Use | `directions` | Single short paragraph |
| 9 | USP Headline | `usp_headline` | Short phrase |
| 10 | 4 USP Bullets | `usp_bullets[]` | Exactly 4 |
| 11 | "This Is [Brand] [Product]" | `brand_intro_line` | Single line |
| 12 | Real Customers, Real Experiences | `testimonials_block_a[]` | 4 items with star + quote + name |
| 13 | Every Daily Serving Contains | `serving_contents[]` | Up to 8 short items |
| 14 | Science-backed nutrition headline | `science_headline` | Use Step 14 verbatim |
| 15 | Every [serving] of [Product] Delivers | `nutrient_breakdown` | Vitamins / actives / macros |
| 16 | Real Stories, Real Experiences | `testimonials_block_b[]` | 3 longer testimonials |
| 17 | Compare Your Routine | `compare_routine_block` | Optional sub-headline + CTA |
| 18 | The Science Behind [Product] | `science_block` | Bullet points; each must match an authorised claim verbatim |
| 19 | Recipes (powders / coffee only) | `recipes[]` | 3 recipes; powder/coffee products only |
| 20 | Got Questions? | `faq[]` | 9–10 Q&A pairs |
| 21 | Make [Product] Part of Your Daily Routine | `final_cta_block` | Sub-headline + CTA |
| 22 | Authorised Health Claims | `authorized_health_claims[]` | The wall — every claim in the body must be on this list |

LMI Document feeds:

| LMI Section | Canonical field | Notes |
| --- | --- | --- |
| 1 | `legal_summary` | 2-3 neutral sentences |
| 2 | `authorized_health_claims[]` (overrides Step 22 if both present) | Source of truth for claims |
| 3 | `botanical_soft_positioning[]` | What may be said about each botanical |
| 4 | `nutritional_per_100g`, `nutritional_per_serving`, `mandatory_safety_text` | Plus "source of" / "high in" determinations |
| 5 | `non_authorized_phrases_to_avoid[]` | The wall |
| 6 | `compliant_brand_story` | 3-4 sentences |
| 7 | `non_compliant_example_for_training` | Internal training only — never published |
| 8 | `campaign_concepts[]` | 5 lifestyle angles |
| 9 | `compliant_headlines[]` | 5 ad-safe hooks |
| 10 | `compliance_checklist` | The pre-publish gate |

---

## 3. Output: Shopify product page

The skill produces one markdown file per product at `.work/product-pages/<slug>.md`. The file is the **paste-ready brief** the user takes into Shopify admin manually. Each section is fenced and labelled so it's clear which Shopify field to drop it into.

The output structure:

### 3.1 Header block (paste into Shopify admin "General" panel)

```
Title:        <title>                                 [≤ 70 chars, SEO]
Vendor:       <user brand>                            [from brand/tokens.md]
Product type: Supplement                              [fixed]
Status:       Draft                                   [always draft initially]
Tags:         category:<x>, form:<y>, vegan, gluten-free, ...
```

### 3.2 Variant block (paste into Shopify admin "Variants" panel)

```
Price:               £<suggested_price_gbp>
Compare-at price:    (blank)
SKU:                 <brand-slug>-<product-slug>
Inventory tracker:   Shopify
Inventory policy:    Continue selling when out of stock
Inventory quantity:  0
Weight:              <pack_size in g>
```

### 3.3 Body HTML (paste into Shopify admin "Description" rich-text field, source mode)

A long-form, scroll-heavy product page using only `<h2>`, `<h3>`, `<h4>`, `<p>`, `<ul>`, `<li>`, `<blockquote>`, `<table>`, `<strong>`. Render every block whose source data is present in the catalog entry; **omit** blocks whose source data is missing — no surrogate phrasing, no fabrication.

Section order (top to bottom):

```
1. Hero strip
   <p class="pp-eyebrow">{{format_descriptor}}</p>
   <h2>{{compliant_headlines[0]}}</h2>            [if compliant_headlines exists]
   <p>{{compliant_brand_story}}</p>               [the short ≤150 word body]

2. What it is — long form
   <h3>What it is</h3>
   <p>{{purpose_of_use}}</p>                      [A-E products]
   <p>{{compliant_brand_story}}</p>               [Step-doc products, fall back here]
   [if designed_for_bullets exists:]
     <p><strong>Designed for individuals looking to:</strong></p>
     <ul><li>{{bullet}}</li>...</ul>

3. Hero testimonial
   [if hero_testimonial exists:]
     <blockquote>"{{quote}}"
       <cite>— {{name}}</cite>
     </blockquote>

4. Why you'll love it
   [if why_youll_love_it exists:]
     <h3>Why you'll love it</h3>
     <p>{{why_youll_love_it}}</p>

5. Top benefits
   <h3>Key benefits</h3>
   [if top_benefits[] exists, render as 4 bullet list]
   [else if key_benefits[] exists, render each with <h4>{{label}}</h4> + <p>{{narrative}}</p>]

6. Key health benefits — multi-section
   [if key_health_benefits_long[] exists:]
     <h3>Key health benefits</h3>
     [for each benefit:]
       <h4>{{label}}</h4>
       <p>{{narrative}}</p>

7. USP block
   [if usp_headline + usp_bullets_detailed exist:]
     <h3>{{usp_headline}}</h3>
     [for each bullet:]
       <p><strong>{{label}}.</strong> {{body}}</p>

8. Every daily serving contains
   [if every_serving_contains[] exists, exactly one <ul>]
     <h3>Every daily serving contains</h3>
     <ul><li>{{bullet}}</li>...</ul>

9. How to use
   <h3>How to use</h3>
   <p>{{directions}}</p>

10. Active ingredients (per serving)
    <h3>Active ingredients per serving</h3>
    <ul>
      <li>{{name}} — {{amount}}{{ if nrv_pct: " — " + nrv_pct + "% NRV"}}</li>
      ...
    </ul>
    [if ingredient_narrative exists, append:]
      <p>{{ingredient_narrative}}</p>

11. Nutritional value table
    [if nutritional_per_100g and nutritional_per_serving both exist:]
      <h3>Nutritional value</h3>
      <table>
        <thead><tr><th>Per</th><th>100 g</th><th>1 serving</th></tr></thead>
        <tbody>
          <tr><td>Energy</td><td>{{kj}} kJ / {{kcal}} kcal</td><td>...</td></tr>
          [Fat, saturated, carbs, sugars, protein, fibre, salt — one row each]
        </tbody>
      </table>

12. Real customers, real experiences (block A)
    [if testimonials_block_a[] exists:]
      <h3>Real customers, real experiences</h3>
      [for each:]
        <blockquote>★★★★★ "{{quote}}"<cite>— {{name}}</cite></blockquote>

13. The science behind {{title}}
    [if science_block[] exists (Step-doc products):]
      <h3>The science behind {{title}}</h3>
      <ul><li>{{phrasing}}</li>...</ul>
    [else if scientific_evidence[] exists (A-E products):]
      <h3>Scientific evidence</h3>
      <p>Selected peer-reviewed references on the active ingredients used in this product.</p>
      <ul>
        [for each citation: render only the citation line + link — DO NOT include the {{summary}} field;
         summaries are sourced from journal abstracts and may contain disease/medical-context language
         (e.g. "anti-inflammatory", "patients with type 2 diabetes") that Gate 3 forbids in marketing copy.]
        <li><a href="{{url}}">{{citation}}</a></li>
      </ul>

14. Real stories, real experiences (block B)
    [if testimonials_block_b[] exists:]
      <h3>Real stories, real experiences</h3>
      [for each: same blockquote format as block A]

15. Compare your routine
    [if compare_routine.subhead exists:]
      <h3>Compare your routine</h3>
      <p>{{compare_routine.subhead}}</p>

16. Recipes — delicious ways to enjoy
    [if recipes[] exists (powders / coffee only):]
      <h3>Delicious ways to enjoy {{title}}</h3>
      [for each recipe:]
        <h4>{{name}}</h4>
        <p><em>{{tagline}}</em></p>
        <p>{{method}}</p>

17. Authorised health claims
    [if authorized_health_claims[] is non-empty:]
      <h3>Authorised health claims</h3>
      <ul>
        <li><strong>"{{claim verbatim}}"</strong> — {{supporting nutrients}}</li>
        ...
      </ul>
    [if authorized_health_claims[] is empty (iBCAA): OMIT this section entirely]

18. FAQ
    [if faq[] exists:]
      <h3>Got questions? We've got answers.</h3>
      [for each Q&A:]
        <h4>{{q}}</h4>
        <p>{{a}}</p>

19. Final CTA
    [if final_cta.subhead exists:]
      <h3>Make {{title}} part of your daily routine</h3>
      <p>{{final_cta.subhead}}</p>

20. Mandatory safety + warnings
    <h3>Important information</h3>
    <ul>
      <li>Food supplements should not be used as a substitute for a varied, balanced diet and a healthy lifestyle.</li>
      <li>Do not exceed the recommended daily dose.</li>
      <li>Keep out of reach of young children.</li>
      [for each warning in P.warnings:]
        <li>{{warning}}</li>
    </ul>

21. Made in the UK (always last)
    <h3>Made in the UK</h3>
    <p>Manufactured in the UK by Rawcreation Ltd, Boundary Road, NR31 0FB.
       Distributed by {{user brand}}.</p>
```

If `authorized_health_claims` is empty (e.g. iBCAA), section 17 is **omitted entirely**. No surrogate phrasing. The body must use neutral, factual language only — no health-effect verbs (supports, helps, promotes, boosts, calms, reduces, prevents) anywhere.

The result is a 1,500–3,500-word product page (depending on how rich the source material is per product) — comparable in depth to an established DTC supplement brand product page, NOT a thin 6-section MVP page.

### 3.4 Metafields table (paste into Shopify admin "Metafields" panel one row at a time)

| Key | Type | Value | Source |
| --- | --- | --- | --- |
| `custom.short_descriptor` | single_line_text_field | one-line summary, ≤ 70 chars | derived from Step 4 / 6 |
| `custom.servings` | number_integer | servings_per_pack | catalog / overview |
| `custom.serving_descriptor` | single_line_text_field | "10 g per day" | format_descriptor |
| `custom.is_featured` | boolean | true on first product, false otherwise | manual |
| `custom.directions` | multi_line_text_field | Step 8 | overview |
| `custom.allergens` | single_line_text_field | comma-joined or "None" | catalog / label |
| `custom.ingredients_full_label` | multi_line_text_field | full ingredient list with %ages | catalog / label |
| `custom.compliance_disclaimer` | multi_line_text_field | the three mandatory safety lines | LMI Section 4 |
| `custom.warnings` | multi_line_text_field | warnings list joined | catalog |
| `custom.actives_table` | json | actives_per_serving array | overview Step 15 |
| `custom.efsa_claims` | json | authorized_health_claims array | LMI Section 2 |
| `custom.nutritional_per_100g` | json | nutritional table | overview Step 15 |
| `custom.nutritional_per_serving` | json | nutritional table | overview Step 15 |
| `custom.usp_bullets` | json | usp_bullets array | overview Step 10 |

### 3.5 Image block

```
Use:        .work/placeholders/<slug>/01-hero.png
Position:   1
Alt text:   "{{title}} placeholder — final imagery to follow"
```

---

## 4. Character / format limits

These are enforced by the skill. If a generated section exceeds its limit, the skill warns and trims to the nearest sentence boundary.

| Field | Limit | Rationale |
| --- | --- | --- |
| `title` | ≤ 70 chars | Shopify SEO + Google snippet |
| `subtitle` | ≤ 120 chars | Hero subhead readability |
| `format_descriptor` | ≤ 80 chars | Single-line buy-box display |
| `top_benefits[]` each item | ≤ 100 chars | Hero card readability |
| `hero_testimonial.quote` | ≤ 200 chars | Card-friendly |
| `description_body` | ≤ 150 words | Per Miljan Step 6 (hard cap) |
| `usp_headline` | ≤ 60 chars | Section heading |
| `usp_bullets[]` each item | ≤ 120 chars | Bullet readability |
| `serving_contents[]` each item | ≤ 80 chars | Compact list |
| `testimonials_block_a[]` quote | ≤ 300 chars | Card-friendly |
| `testimonials_block_b[]` quote | ≤ 350 chars | Long-form testimonial |
| `faq[]` answer | ≤ 350 chars | Accordion fits without scroll |
| `short_descriptor` (metafield) | ≤ 70 chars | Search results / cards |

---

## 5. Compliance validation gates

The skill **must** run all five gates before writing the output file. If any gate fails, the skill stops and surfaces the failure to the user.

### Gate 1 — Claim list integrity

Every claim that appears in body HTML, metafields, or testimonials must be exact-match to an entry in `authorized_health_claims[]` (LMI Section 2 if available, otherwise Step 22). No paraphrasing. No partial matches. No "supports" if the EU register says "contributes to".

### Gate 2 — Dose-condition check

For each claim with a `dose_condition`, confirm that `actives_per_serving` × `servings_per_day` meets the condition. Examples:

- Creatine "increases physical performance in successive bursts of short-term, high intensity exercise" — condition: ≥ 3 g/day. Catalog ships 5 g/day → met.
- Vitamin claims — supporting nutrient ≥ 15% NRV per serving (or ≥ 30% for "high in" claims).

If the condition is not met, the claim is **dropped silently** before generation; the user is told which claims were dropped and why.

### Gate 3 — Forbidden-phrase scan

The output text is scanned against `non_authorized_phrases_to_avoid[]` (LMI Section 5 + product-specific list in catalog). Any match → fail. Common offenders:

`detox`, `cleanse`, `boosts immunity`, `prevents disease`, `cures bloating`, `anti-inflammatory`, `reduces inflammation`, `treats stress`, `cures anxiety`, `repairs cartilage`, `relieves pain`, `fat burner`, `weight loss aid`, `anabolic`, `anti-catabolic`, `nootropic`, `adaptogen`, `smart coffee`, `improves memory`, `boosts cognition`.

Plus product-specific phrases listed in the catalog or LMI doc.

### Gate 4 — Botanical effects scan

Botanicals (probiotics, Lion's Mane, Cordyceps, Rhodiola, Bacopa, L-theanine, spirulina, chlorella, wheatgrass, barleygrass, moringa, turmeric, ginger, ashwagandha, cacao, lucuma, banana powder, vanilla extract) may appear only with **soft positioning** allowed by `botanical_soft_positioning[]`. Effects language about any botanical = fail.

### Gate 5 — Mandatory safety text

The body or a metafield must include the three mandatory safety lines:

1. "Food supplements should not be used as a substitute for a varied, balanced diet and a healthy lifestyle."
2. "Do not exceed the recommended daily dose."
3. "Keep out of reach of young children."

These typically live in `custom.compliance_disclaimer` (multi-line metafield), not the body. The skill refuses to write the output file if the metafield is absent.

### Re-validation

The skill runs Gates 1–5 **twice**: once after generation, once after any user-requested edit (CF-2.4 in the skill flow). Either failure stops the file from being written.

---

## 6. Empty-claim products

For products whose `authorized_health_claims[]` is empty (e.g. iBCAA — BCAAs have no authorised EU claims), the template adapts:

- The "Authorised health claims" `<h3>` block is omitted from the body
- The body's "What it is" paragraph uses **only** factual descriptors (composition, source, processing) — no benefit language
- `custom.efsa_claims` metafield value is `[]`
- `custom.compliance_disclaimer` is still mandatory
- `non_authorized_phrases_to_avoid` is enforced especially aggressively (any health-effect phrase = fail)

The user is shown a banner during CF-2.4 review: *"This product has no authorised EU health claims — copy uses neutral, factual language only."*

---

## 7. Manual paste flow (this is the default — automation is opt-in)

Per Jesse's guidance: do not auto-push to Shopify by default. The user opens the generated `.work/product-pages/<slug>.md` file, opens Shopify admin → Products → Add product, and pastes section by section:

1. Title → Shopify Title field
2. Vendor / Type / Status / Tags → Shopify "General" panel + tags
3. Body HTML → Description rich-text editor, switch to source view, paste
4. Image → upload from `.work/placeholders/<slug>/01-hero.png`
5. Variant → Price, SKU, inventory policy
6. Metafields → one at a time

Total time per product: ~5 minutes manual paste vs. fighting with Admin API permission edge cases.

The skill optionally offers `--push-to-shopify` after the file is written, which uses the Admin API path. This is the same code that existed before, kept as a convenience but never the default.
