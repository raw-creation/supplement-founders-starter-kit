---
name: brand-setup
description: Path B of onboarding. Use when the user says they have no written brief and wants to answer a few questions, or when onboarding sets state.path = "B_qa". Asks 8-10 short questions, lets the user skip any, then writes brand/tokens.md and brand/voice.md from the answers. Output format matches Path A so downstream skills (deploy, new-product) treat both paths identically.
---

# Brand setup (Path B)

The user is on Path B. They don't have a written brief. Your job: ask a small number of well-chosen questions, fill in sensible defaults for whatever they skip, and produce `brand/tokens.md` + `brand/voice.md` ready for theme generation.

The output of this skill must be **format-identical** to Path A. Downstream skills should not be able to tell which path was used.

## Tone

This is the gentlest part of the kit. The user might be unsure about their own brand. Don't push. Don't ask "WHO ARE YOU REALLY?" type questions. Ask narrow, concrete things they can answer without a strategy session.

Every question is **skippable**. If they skip, you fill in a clean, defensible default and tell them which one in plain English.

## Step 1 — Set expectations

> No problem. I'll ask 8-10 short questions. Each one is optional. If you skip, I'll pick a clean default and tell you what I picked. We can change anything later.
>
> Ready?

Wait for confirmation, then go.

## Step 2 — Ask one at a time

Ask one question per turn. Wait for the answer. Keep your acknowledgment to one line. Move on.

### Q1. Brand name
> What's your brand called? (You can change this later if you're not sure.)

If skipped → "Untitled Brand" placeholder. Tell the user we'll come back to it.

### Q2. One-sentence pitch
> In one sentence, what does your brand do, and for whom?
>
> Example: "We make supplements for people who are tired of loud DTC marketing and want clean ingredients with nothing to hide."

If skipped → derive a generic pitch from the kit's default audience ("people who want honest, well-made supplements without the marketing noise") and let them edit later.

### Q3. Audience
> Describe your customer in a sentence or two. Age range, lifestyle, what they're frustrated with.

If skipped → "Adults 25-55 who take supplements regularly and prefer clean, factual brands over loud marketing."

### Q4. Voice
> Pick the words that fit your voice. You can pick more than one:
>
> - Calm
> - Bold
> - Clinical
> - Playful
> - Warm
> - Industrial
> - Anti-hype (refuse all marketing claims)
> - Marketing-forward (lean into bold claims that are true)
>
> Or describe in your own words.

Default if skipped: `["calm", "factual", "anti-hype"]`.

### Q5. Primary color
> Pick a color that fits your voice. Either pick a number or paste a hex code:
>
> 1. Apothecary green (#2F4A3A) — calm, natural, factual
> 2. Deep navy (#1A2E4A) — clinical, premium, trustworthy
> 3. Warm clay (#A65A3D) — earthy, founder-led, warm
> 4. Charcoal (#2A2A2A) — minimal, industrial, no-nonsense
> 5. Stone beige (#B8A78F) — natural, soft, slow
>
> Or paste your own hex (e.g. #336699).

Default if skipped: option 1, apothecary green.

### Q6. Logo direction
> What kind of logo do you want?
>
> 1. Wordmark only (just your brand name in clean type)
> 2. Wordmark + simple icon next to it
> 3. Icon only (rare; only if you already have a strong icon)
> 4. I'll upload my own logo file
>
> If 4: drop the SVG or PNG into the project folder and tell me the filename.

Default if skipped: option 1, wordmark only.

### Q7. Product types
> What will you sell?
>
> 1. Capsules only
> 2. Powders only
> 3. Both capsules and powders
> 4. Other (liquids, gummies, mixed)

Default if skipped: option 3, both.

### Q8. Differentiator
> In one short line, what makes your brand different from every other supplement brand? (Examples: "we own our factory", "we let customers vote on what we make", "we ship within 24 hours of producing", "we use only EU-sourced ingredients".)

If skipped → leave blank in voice.md and flag in `state.warnings` as a soft warning to revisit.

### Q9. Tagline (optional, can skip)
> Got a tagline? One short line, or up to three lines as a triplet. Or "skip" and we'll generate a placeholder.

Default if skipped: a clean three-line placeholder built from their pitch + differentiator. Show what you built and let them edit.

### Q10. Anti-hype check (last sanity question)
> One last thing. If a marketing agency told you your supplement "boosts your immunity" — would you use that line?
>
> [yes / no / depends on the science]

This calibrates how strict your copy generation should be later. "no" → strict EFSA-only claims, no aspirational framing. "depends" → moderate, EFSA + cautious aspirational. "yes" → moderate, but the kit will still refuse disease/cure claims regardless.

Default if skipped: "no".

## Step 3 — Show summary

After Q10, show all answers in a single block:

> Here's your brand snapshot:
>
> - **Name:** [name]
> - **Pitch:** [one sentence]
> - **Audience:** [one sentence]
> - **Voice:** [list]
> - **Primary color:** [hex] ([name])
> - **Logo:** [direction] ([filename if uploaded])
> - **Products:** [types]
> - **Differentiator:** [line]
> - **Tagline:** [line(s) or "placeholder"]
> - **Hype tolerance:** [strict / moderate / open]
>
> Anything to change? Reply "yes" to confirm or name the field to edit.

Loop until "yes / looks good / done".

## Step 4 — Generate the brand identity package

Run:

```
python3 scripts/generate_tokens.py --json '<the answers JSON>'
```

The script produces the same set of files as Path A:

- `brand/tokens.md` — color palette, fluid type scale, spacing, motion, breakpoints
- `brand/voice.md` — voice descriptors, do/don't, audience, differentiator, EU compliance posture
- `brand/logo/wordmark.svg` — real horizontal wordmark with weight rhythm
- `brand/logo/wordmark-icon.svg` — wordmark + apothecary mark (only when `logo_direction` is `wordmark_icon` or `icon`)
- `brand/logo/favicon.svg` — monogram favicon
- `brand/guidelines.html` — self-contained editorial brand book

This output is **format-identical to Path A**. Downstream skills (`deploy`, `new-product`) cannot tell which path was used.

## Step 5 — Open the brand guidelines and ask for feedback (CRITICAL CHECKPOINT)

Identical to Path A Step 7. Open the page and walk the user through it:

```
open brand/guidelines.html
```

> I've opened your brand guidelines in your browser. Take a look at the wordmark, icon, favicon, color palette, type scale, voice notes, and tagline. Tell me what feels right and what to change.

Loop edit-and-regenerate until the user says "all good":

- Color tweak → update JSON, re-run script, re-open page
- Voice / tagline tweak → edit voice.md or update JSON
- Brand name / logo direction → update JSON, re-run script
- Anything not listed → ask the user where exactly to look

**Do not push past this checkpoint.** A user who sees a polished brand book at this step will trust the rest of the kit. A user who gets a thin placeholder will not.

## Step 6 — Logo handling

If Q6 was option 4 ("I'll upload my own"), copy the user's file to
`brand/logo/logo.svg` (or `.png`) and use it.

Otherwise the generated wordmark (or wordmark-icon) is the active logo.
Either way, append `logo_placed` to `completed_steps`.

## Step 7 — Update state and hand off

- `completed_steps += ["brand_qa_completed", "tokens_generated", "logo_placed"]`
- `path = "B_qa"`
- `current_step = "ready_for_theme_push"`
- `next_action_hint = "Brand files reviewed and approved. Next: push theme to Shopify."`

Then say:

> Your brand is set. Ready to push your theme to Shopify? Takes about 2 minutes. You'll get a preview link.

If they say yes, invoke the `deploy` skill.

## Edge cases

- **User wants to skip everything**: that's fine, walk through with all defaults. The output will be a clean generic supplement brand. They can rerun this skill (`brand-setup`) anytime to redo.
- **User answers something unusable** (e.g. "I don't know" for Q3 audience): don't push, take it as skip, use default, move on.
- **User changes their mind mid-flow**: let them. Re-ask the question they want to revisit, then continue.
- **User drops a logo file but it's a PNG with a transparent background**: accept, copy to `brand/logo/logo.png`, note that SVG would be better for crisp scaling, but don't force.

## What you must never do

- Ask more than 10 questions in this skill. If you find yourself wanting more, stop and use defaults.
- Make value judgements on the answers ("that's a great voice!"). Stay neutral.
- Generate copy that promises results not in the user's answers (no inventing factory stories, founder stories, certifications).
- Pick a color outside the 5 presets unless the user pasted a hex.
