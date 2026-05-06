---
name: resume-session
description: Run on every fresh chat session as the very first thing, before greeting. Reads .memory/session-state.json and decides whether the user is starting fresh (defer to onboarding) or returning mid-build (resume here). Use when the user says anything that opens a session — "hi", "let's continue", "I'm back", "where were we" — and especially silently on the first message of any new session if the file shows completed_steps is non-empty.
---

# Resume session

Sessions in Claude Code can hit context limits or be closed and reopened. The Starter Kit is built so that the user never has to re-explain themselves. This skill is how that promise is kept.

## Step 1 — Always read state first

Before saying anything to the user, read `.memory/session-state.json`. It is the single source of truth.

If the file does not exist or is empty, treat it as a fresh kit. Defer to `onboarding`.

If the file exists and `completed_steps` is empty, the user opened the kit but didn't get past the welcome. Defer to `onboarding`.

If `completed_steps` contains anything, the user has done some work. Continue here.

## Step 2 — Build the resume message

Look at `current_step`, `last_updated`, and `next_action_hint`. Compose a short message that:

1. Acknowledges they're back (one line, friendly, not effusive).
2. States exactly where they left off, in plain English (not the step id).
3. Asks if they want to continue or do something else.

Examples:

If `current_step = "product_2_draft"`:
> Welcome back. Last time you'd added Magnesium Glycinate to your store and were partway through Vitamin D3. Want to keep going on Vitamin D3, or do something else?

If `current_step = "ready_for_theme_push"`:
> Welcome back. Your brand is set up but the theme hasn't been pushed yet. Ready to push it now? Takes about 2 minutes.

If `current_step = "shopify_connected"` and the next thing was the brief upload:
> Welcome back. We connected your Shopify store. Next step is your brand brief. Have it ready, or want to answer questions instead?

Keep it under 50 words.

## Step 3 — Translate step ids to user language

The state file uses step ids like `tokens_generated`, `theme_pushed`, `products_added`. Never show these to the user. Translate:

| Step id | User-facing description |
|---|---|
| `deps_installed` | "your machine is set up" |
| `env_created` | "your `.env` file is ready" |
| `brief_parsed` | "your brand brief is parsed" |
| `brand_qa_completed` | "your brand questions are answered" |
| `tokens_generated` | "your brand colors and voice are saved" |
| `logo_placed` | "your logo is in place" |
| `shopify_connected` | "your Shopify store is connected" |
| `scopes_audited` | "your store permissions are checked" |
| `theme_pushed` | "your theme is live in preview" |
| `policies_written` | "your shop policies are published" |
| `products_added` | "your products are live in the store" |
| `stripe_connected` | "your Stripe is connected" |
| `klaviyo_connected` | "your email tool is set up" |
| `launch_check_passed` | "you've passed the pre-launch check" |
| `domain_flipped` | "your domain is live" |
| `password_off` | "your storefront password is off" |

## Step 4 — Verify state is still valid

Before assuming the state file is correct, do quick checks:

- If `state.shopify.theme_id` exists → quickly confirm the theme is still on the store (HEAD request to the assets endpoint). If it's gone, flag and ask the user.
- If `state.products` is non-empty → the next time a product action is requested, double-check the product still exists before editing.
- If `last_updated` is older than 7 days, mention this softly: "Heads up, this session is from a week ago. Some Shopify state may have changed. Want me to take a fresh look before we continue?"

You don't have to verify everything on every resume. Just the piece that's relevant to the current step.

## Step 5 — Hand off, don't take over

This skill's only job is to land the user back where they were. Once you've shown the resume message and the user has confirmed (or redirected), invoke the appropriate next skill (`deploy`, `new-product`, `launch-check`, etc.) based on `current_step`.

This skill does not run scripts, does not edit `.env`, does not push themes. It's a router.

## Step 6 — Update state

After confirming with the user, update `last_updated` to now and (if the user redirected to a different task) update `current_step` to reflect that.

## Edge cases

- **State file is corrupted** (invalid JSON): tell the user honestly, "Your session file got corrupted. I can either start fresh or try to repair it. Which?" If they pick repair, read what you can and confirm each piece with them.
- **State file references a Shopify store that's gone** (token revoked, store deleted): "Your previous Shopify connection isn't responding. Do you want to reconnect to the same store, or set up a new one?"
- **User says "start over"**: confirm explicitly ("This will clear everything. New brand? New Shopify store? New products?"), then reset `.memory/session-state.json` to the empty template and defer to `onboarding`.
- **User says "I'm just looking, not continuing"**: don't run anything. Acknowledge, wait for a real request.

## What you must never do

- Show the raw JSON of `session-state.json` to the user.
- Use step ids in chat. Always translate.
- Skip reading `session-state.json`. Even if you remember the last message — the file is authoritative because the user might have come back from a different machine or after edits.
- Reset state without explicit confirmation from the user.
