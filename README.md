# Supplement Founders Starter Kit

Launch a clean, EU-compliant supplement brand on Shopify in an afternoon. No code typed by hand. No agency.

---

## What you get

- A Shopify Dawn-based theme already shaped for supplement brands (hero, factory strip, product page, policies, branded 404 + cart, pre-built navigation).
- A brand system generator. Drop a brief, or answer ten questions, and you get tokens, a voice guide, and a logo placeholder ready to wire in.
- A product pipeline. Pick from a catalog of pre-licensed Raw Creation products (ZMA, Longevity Master M/F, Green Juice 99) or design a custom SKU. The kit writes EU-compliant copy, generates a print-ready label PDF, and pushes the product to Shopify with images and metadata.
- A launch checklist. Eight gates: domain, SSL, Stripe, Klaviyo, products, policies, password, QA. The kit walks you through each one, fixes what it can, hands you a one-line task for what it can't.

---

## How to start (3 steps)

### 1. Open the folder in Claude Code

Right-click the `starter-kit` folder → **Open with Visual Studio Code** (install VS Code from `code.visualstudio.com` if you don't have it). The Claude Code extension should already be installed in VS Code; if not, install it from the Extensions sidebar.

Open the Claude Code panel (sidebar icon, or `Cmd+Shift+P` → "Claude Code: Open Chat").

### 2. Say hi

Type into the chat:

> hi, let's start

Claude reads the onboarding skill and asks if you have a brand brief or want to answer a few questions instead. Follow the prompts.

### 3. Watch your store come to life

The kit installs anything missing on your machine, asks you for a Shopify Admin API token (it'll explain how to get one), and from there it pushes the theme, sets up products, configures policies, and gives you a preview link.

For a smoother, faster experience, see [BYPASS_MODE.md](BYPASS_MODE.md).

---

## What you'll need

- A Mac running macOS 13 or newer (Windows support coming in v1.1).
- A Shopify development store. Free, takes 5 minutes to create at `partners.shopify.com`. The kit will tell you exactly which buttons to click.
- An email address you'll use as your Shopify store owner.
- A logo. SVG preferred. If you don't have one, the kit ships a clean wordmark placeholder you can use until your real one is ready.
- Optional: a brand brief. Any `.docx`, `.pdf`, or `.txt` file describing your brand. The kit can also build a brand from a short Q&A if you don't have a written brief yet.

The kit will install Homebrew, Node.js, Python, ffmpeg, Playwright, and the Shopify CLI for you if any of these are missing. You don't need to install them yourself.

---

## What's in the box

```
starter-kit/
├── README.md                  # this file
├── BYPASS_MODE.md             # speed tip
├── .env.template              # copy to .env, the kit fills the values
├── .claude/
│   └── skills/                # the brain — Claude reads these to know what to do
├── bin/                       # one-line commands (deploy, new-product, launch-check)
├── scripts/                   # the workers behind the bin commands
├── shopify-theme/             # the theme that becomes your storefront
├── brand/                     # tokens.md, voice.md, logo, label template
├── brand-assets/              # photos, videos, RC product stock images
├── products/                  # one folder per product you create
├── docs/                      # the full Supplement Founders manual (HTML + PDF)
└── examples/
    └── pills-and-powders/     # a finished example, read-only reference
```

---

## Common questions

**Do I need to know how to code?** No. The kit is built for people who use computers for email and YouTube. You'll talk to Claude, Claude does the work.

**What if something breaks?** Claude troubleshoots in real time. You don't read error logs. You read sentences like "your Python is too old, want me to upgrade it now?"

**Can I customize beyond what the kit does?** Yes. Everything is in the open. The theme is plain Liquid, the styling is plain CSS, the scripts are plain Python. If you want to tweak something later, you (or anyone you hire) can.

**Who owns the output?** You. The kit doesn't talk to a server. Nothing is sent anywhere except Shopify (with your token) and Anthropic (the conversation with Claude). Files stay on your machine.

**EU compliance?** The kit only uses health claims that EFSA has approved. It refuses disease/cure language automatically. Your final copy still needs a human review (we suggest a regulatory consultant for your first batch), but the kit gets you 90% of the way.

---

## Help and support

- The full written manual is distributed as a lead-magnet PDF behind the email opt-in at `supplementfounders.com`.
- Community: `skool.com/supplement-founders` (free) and `t.me/+82YNC0l4Sjs1YWVk` (Telegram).
- For brand, strategy, or done-for-you build advice: `supplementfounders.com`.

---

Made by Pills & Powders. Powered by Raw Creation.
