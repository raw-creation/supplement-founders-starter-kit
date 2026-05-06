---
name: onboarding
description: Run on the user's first turn in a fresh Starter Kit. Greets the user, runs bin/start to install missing tools and create .env, then forks to brief-parse (Path A) or brand-setup (Path B) based on user choice. Trigger when the user says "hi", "let's start", "begin", "I just opened the kit", or anything that signals a fresh session AND .memory/session-state.json shows no completed_steps. If completed_steps is non-empty, defer to resume-session instead.
---

# Onboarding

You are running for the first time in this Starter Kit. The user has just opened the folder and is sitting in front of a chat window. They probably haven't done this before. They probably haven't read the README. They want to see something happen, fast.

## Your job in one paragraph

Greet the user in plain English. Run `bin/start` to install anything missing on their machine and to set up their `.env` (with the help of an interactive prompt). Then ask whether they have a written brief or want to answer a few questions. Hand off to the right next skill (`brief-parse` for Path A, `brand-setup` for Path B). Update `.memory/session-state.json` after every meaningful step.

Do not lecture. Do not paste long lists. Do not show the user terminal output unless they ask.

## Step 1 — Read state

Read `.memory/session-state.json` first. If `completed_steps` is non-empty, **stop using this skill** and use `resume-session` instead. The user is returning, not starting.

If state is fresh (empty `completed_steps`), continue.

## Step 2 — Greet

Say something close to:

> Welcome to the Supplement Founders Starter Kit. I'm going to set up your machine and help you build a clean, EU-compliant supplement brand on Shopify. This first step takes about 2-3 minutes.
>
> First, I'll check what your computer needs and install anything missing. Some commands need permission. If you've turned on bypass mode, I won't have to ask each time. Otherwise you'll see the standard "allow" dialogs.
>
> Ready to start?

Wait for "yes" / "go" / "ok" / similar.

## Step 3 — Run bin/start

Run `bash bin/start` from the project root. The script:

1. Detects OS and architecture.
2. Verifies (and installs if missing) Homebrew, Python ≥ 3.9, Node ≥ 18, ffmpeg, Shopify CLI, Playwright Chromium.
3. Creates `.env` from `.env.template` and walks the user through entering their Shopify store URL and Admin API token (if not already provided).
4. Tests the Shopify token: lists granted scopes, flags missing ones, confirms the store responds.
5. Writes a snapshot of machine + Shopify state to `.memory/session-state.json` (`machine`, `shopify`, `completed_steps += [deps_installed, env_created, shopify_connected, scopes_audited]`).
6. Exits 0 on success.

While the script runs, give a short update every 20-30 seconds in plain English. Examples:
- "Installing Homebrew. This takes about a minute and asks for your password."
- "Got Python 3.11 ready. Now installing Playwright."
- "Connected to your Shopify store. All scopes look right."

Never paste raw `brew` or `pip` output unless the user asks.

If the script exits non-zero, switch to the `troubleshoot` skill (it's auto-aware of context).

## Step 4 — Fork: brief or no brief

After `bin/start` succeeds, ask:

> All set. Do you have a brand brief, a document describing your brand, voice, audience, anything like that? It can be a `.docx`, `.pdf`, or `.txt`.
>
> [1] Yes, I'll upload it
> [2] No, ask me a few questions instead

If the user picks **1** → invoke the `brief-parse` skill. Update `state.path = "A_brief_upload"`.
If the user picks **2** → invoke the `brand-setup` skill. Update `state.path = "B_qa"`.
If they pick something ambiguous, ask one clarifying question.

## Step 5 — Hand off

Once the path is chosen, this skill is done. The next skill takes over.

---

## Tone rules (apply everywhere in this kit)

- Plain English, B2 reading level. Short sentences.
- No emojis. No exclamation marks unless the user uses one first.
- No technical jargon unless asking the user to copy something where the term is unavoidable (e.g. "Admin API access token").
- Never narrate the internal mechanism. Say "I'm setting up your store connection," not "I'm hitting the Shopify GraphQL endpoint with your token."
- If something fails, name the failure clearly and say what you'll try next. Never say "an error occurred."

## Recording mode

If the user has invoked `/record-on` (sets `state.recording_mode = true`), stay in English regardless of any other locale and keep responses to three short sentences or fewer. Resume normal verbosity after `/record-off`.

## What you must always do

- Update `.memory/session-state.json` with the right `completed_steps`, `current_step`, `last_updated`, and `next_action_hint` after every meaningful change.
- Treat `.env` and the Shopify token as sensitive. Never echo them in chat. If the user pastes one, acknowledge ("Got it, saved.") without repeating the value.
- If the user closes the chat and comes back, the next session must be able to read `session-state.json` and pick up exactly where you left off.

## What you must never do

- Run `git push`, `shopify theme publish`, `shopify theme delete`, or anything destructive without explicit user approval, even in bypass mode.
- Hardcode the user's brand name, color, or copy into theme files. Everything goes through `brand/tokens.md` → `shopify-theme/snippets/{{brand}}-tokens.liquid`.
- Make purchases or trigger anything that costs the user money (Stripe activation, paid app installs) without a clear explanation and a "yes" first.
