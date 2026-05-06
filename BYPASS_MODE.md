# Speed tip: bypass mode

Claude Code, by default, asks for your permission every time it runs a command on your machine. That's a safe default, especially for code from sources you don't trust.

Inside this Starter Kit, every command Claude runs is one of:
- a script that lives in this folder (you can read them all in `bin/` and `scripts/`)
- a Shopify API call using the token you provided
- a standard `brew install` or `pip install` to set up your machine

Nothing is sent anywhere except Shopify, your local machine, and Anthropic (your conversation with Claude). There are no hidden network calls, no telemetry, no third-party services.

Because of that, **bypass mode is recommended here**. It lets Claude run these commands without stopping to ask permission for each one. Total setup time drops from ~50 minutes to ~25 minutes. You'll still see what's happening, just without the click-through.

---

## How to turn bypass mode on

### Option A: in VS Code (easiest)

1. Open Claude Code in VS Code.
2. Click the gear icon at the top of the chat panel.
3. Find the toggle **"Skip permission prompts (dangerous)"**.
4. Turn it on for this workspace.

You'll see a small banner at the top of the chat saying bypass mode is active. Claude will run commands directly.

### Option B: from a terminal (if you prefer)

If you started Claude from the command line:

```
claude --dangerously-skip-permissions
```

Same result.

---

## When to turn it off

- If you start working in a folder you don't trust (a project from someone else, a downloaded ZIP from an unknown source) — turn it off.
- If you want to review every command before it runs (slower but maximum control) — turn it off.

You can toggle it on and off anytime. Bypass mode is per-workspace, so it doesn't carry over to other projects.

---

## What you give up

In bypass mode, Claude can:
- Install software on your machine (Homebrew, Node, Python, etc.)
- Edit and create files inside this folder
- Make API calls to Shopify with your token

Claude **cannot**:
- Access files outside this folder
- Send your data anywhere except Shopify and Anthropic
- Make purchases or move money
- Touch your other applications

The kit's scripts are auditable. If you're curious what's happening, ask Claude:

> What did you just run, and what did it change?

Claude will tell you, line by line.
