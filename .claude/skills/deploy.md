---
name: deploy
description: Push the kit's Shopify theme to the user's store and verify it loaded. Use when the user says "push the theme", "deploy", "publish theme", "go live in preview", or when brief-parse / brand-setup hand off with state.current_step = "ready_for_theme_push". Runs Shopify CLI theme push as an unpublished theme, then immediately follows up with scripts/force_push_assets.py to overwrite section-group and template JSON (which the CLI smart-merges by default), then opens a checkpoint with the user to review the preview link.
---

# Deploy theme

Push the kit's `shopify-theme/` to the user's connected store, **as an
unpublished theme** (never publish without explicit user approval), then
verify it landed correctly.

## Pre-flight

Read `.memory/session-state.json`. Verify:
- `state.shopify.store_url` is set (else: "Run `bash bin/start` first to connect your store.")
- `brand/tokens.md` exists (else: invoke `brief-parse` or `brand-setup`)
- `shopify-theme/` directory exists at the project root

If any pre-flight fails, name it plainly and stop.

## Step 1 — Confirm with the user

> Ready to push your theme to your Shopify store? It will land as an
> unpublished theme so you can preview it before it goes live. Takes about 2-3
> minutes.

Wait for "yes" / "go".

## Step 2 — Push via Shopify CLI

Run from the project root:

```
shopify theme push \
  --store="$SHOPIFY_STORE_URL" \
  --password="$SHOPIFY_ADMIN_TOKEN" \
  --path=shopify-theme \
  --unpublished \
  --theme="Starter Kit Theme" \
  --json
```

The `--json` flag gives you a parseable result with the new theme id.

If a theme named "Starter Kit Theme" already exists, the CLI will create a
new one with a numeric suffix; that's fine. Capture the new theme id.

While the upload runs (~90 seconds for ~400 files), tell the user:

> Uploading ~400 files. This is the slowest single step in the kit. Hang on.

## Step 3 — Force-push high-impact JSON

Shopify CLI smart-merges `templates/*.json` and `sections/*-group.json`. The
intent of those merges is to preserve admin-side edits, but for a fresh
deploy on a new store there are no admin edits to preserve, and the merge
behaves as a no-op for our changes. We need a hard PUT.

Run:

```
python3 scripts/force_push_assets.py --theme-id <new_theme_id>
```

Read the JSON output. Expect `ok` count == 13 (the default high-impact
list). Any `fail` is real and you must show it to the user and stop.

Tell the user:

> Theme is on the store. Locking in the section groups and templates now so
> what you see matches what's in the kit.

## Step 4 — Check theme presence

Hit the preview URL. The CLI's JSON output contains it; otherwise build it:

```
https://<store>.myshopify.com?preview_theme_id=<new_theme_id>
```

You don't need to load the URL programmatically. Just give it to the user.

## Step 5 — Update state

```json
{
  "completed_steps": [..., "theme_pushed"],
  "current_step": "theme_review",
  "shopify": {
    ...,
    "theme_id": "<new_theme_id>",
    "theme_role": "unpublished"
  }
}
```

## Step 6 — Checkpoint with the user

This is the most important checkpoint in the whole kit. Tell the user:

> Your theme is live in preview:
> **<preview_url>**
>
> Open it in a new tab. Walk through these pages and tell me what looks off
> (or "all good"):
>
> 1. Home
> 2. The product page (sample product if no products yet)
> 3. The about page
> 4. The cart (add a sample product, then visit /cart)
> 5. A made-up URL for the 404 page
>
> When you reply, name what you'd change (e.g. "the hero feels too big on
> mobile", "the green is too dark", "the manifesto is missing"), or say
> "looks good" to move on.

Wait. Listen. If the user names changes:

- **Color tweaks** → update `brand/tokens.md`, push only that file via
  `force_push_assets.py --paths shopify-theme/snippets/pp-tokens.liquid` (or
  the appropriate file), reload, re-checkpoint.
- **Copy tweaks** → update the relevant section JSON, force-push, reload.
- **Section reorder** → update the relevant template JSON, force-push, reload.
- **Big structural change** → ask "Are you sure? Remind me what story
  the home page is telling and I'll suggest 1-2 alternatives."

Loop until the user says "looks good".

## Step 7 — Hand off

> Theme is locked in. Next step is products. Ready to add some, or do
> something else?

If they say yes to products → invoke `new-product`.
If they want policies → invoke `policies`.
If they're done for now → save state and stop.

## Edge cases

- **CLI not installed**: shouldn't happen if `bin/start` ran. If it does,
  fall back to scripts/force_push_assets.py for everything (slower but
  works), and flag in `state.warnings`.
- **Token rejected**: invoke `troubleshoot`; cause is almost always a
  scope-add since the last bin/start (token rotated, .env stale).
- **Theme push partial fail**: the CLI's `--json` output names the failed
  files. Re-push just those: `shopify theme push --only file1 --only file2 ...`
  and follow up with force_push if any of them are template/section JSON.

## What you must never do

- Publish the theme (`shopify theme publish`) without an explicit user
  approval **and** a passing `launch-check`.
- Push to a theme other than the one you created (`--allow-live` is for
  later, only for an existing live theme that the user owns and re-confirms).
- Skip step 3 (force-push). Skipping it produces "I pushed but nothing
  changed" surprises later.
