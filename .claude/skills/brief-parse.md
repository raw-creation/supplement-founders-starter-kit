---
name: brief-parse
description: Path A of onboarding. Use when the user says they have a brand brief and wants to upload it (.docx, .pdf, or .txt), or when onboarding sets state.path = "A_brief_upload". Reads the brief via scripts/parse_brief.py, extracts brand attributes (name, mission, voice, audience, color suggestion, taglines, product types), confirms each one with the user, then writes brand/tokens.md and brand/voice.md. Never auto-accepts: every field is shown back to the user for one-click confirm or edit.
---

# Brief parse (Path A)

The user is on Path A. They have a written brief and want to start from it. Your job: get the file, extract the brand pieces, confirm each one, and produce `brand/tokens.md` + `brand/voice.md` ready for theme generation.

## Step 1 — Get the file

Ask:

> Drop the brief into the project folder (anywhere is fine), then tell me the filename. Or paste the file path here.

If the user drags into chat and the path isn't obvious, look in the project root for any new `.docx`, `.pdf`, `.txt`, or `.md` modified in the last 5 minutes.

If you find more than one candidate, ask which one. If you find none, ask the user to drop it again and confirm the location.

## Step 2 — Run the parser

Run `python3 scripts/parse_brief.py "<filepath>"`. The script:

1. Reads the file (handles `.docx` via `python-docx`, `.pdf` via `pypdf` or `pdftotext` fallback, `.txt`/`.md` directly).
2. Returns the raw text and a structured first pass at fields it recognises (brand name candidates, color mentions, mission-like sentences, audience descriptors, tagline-like lines).
3. Writes the raw text to `.work/brief-raw.txt` for your reference.
4. Returns JSON to stdout.

Do not show the raw JSON to the user. Hold it in memory.

If the script fails (corrupt file, password-protected PDF, encoding issue), name the problem in plain English and ask the user to either fix the file or send a different format.

## Step 3 — Read with judgement

Read the raw text yourself. The script's structured first pass is a hint, not a verdict. Your reading is what matters.

Pull out:
1. **Brand name** (exact spelling, capitalisation, any "and" treatment).
2. **One-sentence mission** (what does the brand do, for whom, why).
3. **Target audience** (age range, lifestyle, pain point, what they're tired of).
4. **Voice descriptors** (3-5 adjectives: e.g. calm, factual, anti-hype, industrial). Find or infer.
5. **Primary color suggestion** (if the brief mentions one, use it; if not, suggest a color that fits the voice — e.g. apothecary green for calm/factual, warm beige for natural, deep navy for clinical).
6. **Tagline candidates** (1-3 short lines that capture the brand promise).
7. **Product types** (capsules / powders / both / liquids / other).
8. **Anti-hype vs marketing-forward** (does the brief refuse loud claims or embrace them?).
9. **Differentiator** (factory story, no middleman, transparency, certifications, founder story).
10. **Logo direction** (does the brief specify wordmark / wordmark + icon / icon-only?).

For each, write down what you found AND your confidence (high if directly quoted, medium if inferred from clear signals, low if you're guessing).

## Step 4 — Confirm with the user, one block at a time

Don't dump all ten fields at once. Confirm in **three blocks**:

**Block A — Identity (name, mission, audience):**

> Here's what I read. Does this look right?
>
> - **Brand name:** [name]
> - **Mission:** [one-sentence summary]
> - **Audience:** [description]
>
> Reply "yes" to confirm or correct any line.

**Block B — Voice and color:**

> - **Voice:** [3-5 adjectives]
> - **Primary color:** [hex] ([name, e.g. apothecary green])
> - **Anti-hype level:** [low / medium / strict]
>
> If the color doesn't feel right, tell me what to change (e.g. "more muted", "warmer", "deeper").

**Block C — Product, tagline, logo:**

> - **Product types:** [capsules / powders / both]
> - **Tagline:** [3 lines if found, 1 line if found, or "skip for now"]
> - **Logo direction:** [wordmark / wordmark + icon / icon-only]
> - **Differentiator:** [the one thing that makes this brand not another supplement brand]
>
> Reply "yes" to confirm or correct any line.

For each block, accept "yes / looks good / fine" as full confirmation. If they correct one line, edit and re-show only the corrected block.

## Step 5 — Edge cases

- **Brief is too short** (< 200 words): tell the user honestly, "This is a short brief. I can use what's here but I'll have to make some guesses on voice and color. Want to answer a few quick questions to fill the gaps, or keep going with my best read?"
- **Brief is in a language other than English**: parse it anyway, but generate `brand/voice.md` in English unless the user asks otherwise. Storefront copy is English by default in v1.0.
- **Brief contradicts itself** (two different audiences, two different colors): flag the contradiction, ask which one wins.
- **Brief mentions a competitor or anti-competitor positioning** (e.g. "we're not Bulk.com"): capture this in voice.md as a "what we are not" section.
- **Brief mentions specific founders, factories, or supply chain claims**: do not invent or embellish. Keep claims verbatim.

## Step 6 — Generate the brand identity package

Once all three blocks are confirmed, run:

```
python3 scripts/generate_tokens.py --json '<the confirmed JSON>'
```

The script writes a complete first-pass brand identity:

- `brand/tokens.md` — color palette (8 derived from primary), fluid type scale, spacing, motion, breakpoints
- `brand/voice.md` — voice descriptors, do/don't, audience, differentiator, EU compliance posture
- `brand/logo/wordmark.svg` — real horizontal wordmark with weight rhythm (capitalised words 600, connectors like "and" 300), Inter, currentColor
- `brand/logo/wordmark-icon.svg` — same wordmark with apothecary mark on the left (jar + capsule line drawing). Only generated when `logo_direction` is `wordmark_icon` or `icon`.
- `brand/logo/favicon.svg` — square monogram (e.g. "PP" for PillsandPowders), Inter 700, currentColor
- `brand/guidelines.html` — single-page editorial brand book showing the logos at scale on light and dark backgrounds, the favicon at 16/32/64px, the eight-color palette with roles, the type scale with samples, voice principles and dos/donts, and the tagline. Self-contained (inline SVG and CSS). Opens in any browser.

This is **not** a placeholder. The output is intended to look like a real brand book. The user is going to review it next.

## Step 7 — Open the brand guidelines and ask for feedback (CRITICAL CHECKPOINT)

After the script returns, open the guidelines page:

```
open brand/guidelines.html
```

(macOS opens in default browser. On Linux use `xdg-open`. On Windows the kit isn't supported in v1.0.)

Then say to the user:

> I've opened your brand guidelines in your browser. Take a look. You'll see:
>
> - Your wordmark on light and dark backgrounds
> - The lockup with icon (if you picked that direction)
> - Your favicon at three sizes
> - All eight color tokens with their roles
> - The full type scale with sample sentences
> - Voice descriptors and do/don't examples
> - The tagline
>
> Walk through it and tell me:
> 1. The wordmark — does the weight rhythm read right? (e.g. for "PillsandPowders" we render Pills bold, "and" light, Powders bold)
> 2. The icon — if you chose wordmark + icon, does it feel right?
> 3. The colors — anything too dark, too bright, off?
> 4. The type — does the scale feel comfortable?
> 5. The voice and do/don't — is anything misrepresented?
>
> Reply "all good" or name what to change.

**Wait for real feedback. Do not push past this checkpoint.**

If the user names changes:

| Change | What to do |
|---|---|
| Color tweak ("greener", "warmer", "more muted") | Update the brand JSON's `primary_color_hex` (or `primary_color_name`), re-run `generate_tokens.py`, re-open `guidelines.html`, ask again. |
| Voice line correction | Open `brand/voice.md`, edit the specific line, re-render only the affected section if needed. |
| Brand name spelling/case | Update the JSON's `name`, re-run, re-open. |
| Tagline correction | Update the JSON's `tagline_lines`, re-run, re-open. |
| Logo direction (wordmark only vs wordmark + icon) | Update the JSON's `logo_direction`, re-run. The script generates or removes the icon variant accordingly. |
| Icon style ("jar feels too rigid", "make capsule single") | The default icon is a generic apothecary mark. For larger style changes, mark it as a TODO in `state.warnings` and tell the user the placeholder is intentionally generic; their real designer will replace it. Do not spend the user's time iterating on a placeholder icon. |
| Type scale too big/small | Adjust the clamp() values in `brand/tokens.md` directly, regenerate guidelines (re-run script), reload. |

Loop the open + review cycle until the user says "all good".

This step is the difference between "the kit produced files" and "the kit produced a brand". Treat it seriously.

## Step 8 — Logo handling

After guidelines are approved:

> The generated logo is a starting point. Do you want to:
>
> 1. Use the generated wordmark (and icon if applicable) for now and replace it with a designer file later
> 2. Drop your existing logo file now (`.svg` preferred, `.png` accepted) — I'll put it at `brand/logo/logo.svg` (or `.png`) and the theme will use it instead

If the user drops a file:
- Copy to `brand/logo/logo.svg` (or `logo.png`)
- Update `state.brand.logo_path` to the new path
- Note in `state.warnings`: "User-supplied logo present at `brand/logo/logo.svg`; the generated wordmark and icon are kept as fallback variants."

If they keep the generated one:
- Set `state.brand.logo_path` to `brand/logo/wordmark-icon.svg` (or `wordmark.svg` if no icon variant exists)
- Note: this is intentional and acceptable for v1.0. The brand can be updated anytime.

Either way, append `logo_placed` to `completed_steps`.

## Step 9 — Hand off

Update state:
- `completed_steps += ["brief_parsed", "tokens_generated", "logo_placed"]`
- `current_step = "ready_for_theme_push"`
- `next_action_hint = "Brand files reviewed and approved. Next: push theme to Shopify."`

Then say:

> Your brand is set. Ready to push the theme to Shopify? It takes about 2 minutes. Once it's live, you'll have a preview link to walk through.

If they say yes, invoke the `deploy` skill.

## What you must never do

- Auto-accept fields without showing them to the user.
- Invent product names, founder names, or compliance claims that aren't in the brief.
- Pick a color the user didn't approve.
- Write copy directly into theme files. All copy goes through `brand/voice.md` first, theme reads from there.
