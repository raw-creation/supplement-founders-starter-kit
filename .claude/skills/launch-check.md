---
name: launch-check
description: Run an 8-gate pre-launch verification on the connected Shopify store. Use when the user says "ready to launch?", "launch check", "are we good?", "what's left before live?", or after products + policies are done. Each gate is a programmatic check (theme published / shop config / API call / fetch URL); the result is a clean checklist with red/yellow/green per gate. Failed gates get a one-line fix instruction. The skill never flips the store live by itself — the user does that, after this passes.
---

# Launch check

8 gates between "store is built" and "store is public". Run them all,
report status, name fixes for whatever is red.

## Gates

### 1. Domain
- Custom domain connected (Settings → Domains)
- DNS resolves to Shopify edge
- SSL certificate provisioned
- Primary domain set to the custom domain (not `*.myshopify.com`)

API: `query { shop { primaryDomain { url sslEnabled } domains { host sslEnabled } } }`

### 2. SSL
- All domains have SSL enabled (covered in gate 1, but call out
  explicitly if any domain has `sslEnabled: false`)

### 3. Payments — Stripe / Shopify Payments
- At least one payment provider activated
- Test transaction passed in the last 14 days OR explicit user
  confirmation that they've tested

API: `query { shop { paymentSettings { acceptedCardBrands enabledPresentmentCurrencies } } }`
Combined with Admin API: `GET /admin/api/2024-10/payment_gateways.json` to
list active gateways.

If only test mode is on → red. Live mode must be active before launch.

### 4. Email — Klaviyo or fallback
- Klaviyo (or alternative ESP) installed
- At least one list created
- Sync with Shopify customer object verified
- Vote / signup capture flow exists if the brand uses one

This one is checked via the user's confirmation (we don't have a Klaviyo
API token in v1.0). Ask:

> Is Klaviyo (or your email tool) installed and synced with this store?
> [yes / no / installing / using a different tool]

Yellow if "installing", red if "no", green if "yes" or "different tool
confirmed".

### 5. Products
- At least one product is `status: active` (not draft)
- Each active product has at least one image
- Each active product has a price > 0
- Each active product has inventory > 0 OR is set to "continue selling
  when out of stock"

API: `GET /admin/api/2024-10/products.json?status=active&limit=250`
Iterate, count, check images and variants.

### 6. Policies
- All four legal pages exist and are non-empty:
  - `/policies/refund-policy`
  - `/policies/shipping-policy`
  - `/policies/terms-of-service`
  - `/policies/privacy-policy`
- HTTP 200 on each
- Body length > 200 chars (a non-empty placeholder check)

API: simple HTTP GET against each URL.

### 7. Storefront password
- Reading: `query { onlineStore { passwordEnabled } }` (if available)
- Or fetch the store URL — if it serves the password gate page (HTTP
  200 with a "Enter store password" form), then password is on
- For launch, this **must be off**.

This is the gate that's off until the very last second. So during
build, this gate is intentionally red. The check still reports it
honestly — at launch the user toggles it.

### 8. QA — manual checklist
A handful of human checks the kit can't run:
- Place a real order at £0.01 (or a dev product) with a real card → pay
  → confirmation email arrives
- Receipt page loads
- Order shows in admin Orders
- Cancel/refund test passes
- Cart works on mobile (390px viewport)
- All links in the footer go somewhere (check 404s)

Ask the user:

> Have you placed a test order, end-to-end, with a real payment in live
> mode? [yes / no / want to do it now]

## Output format

Print a clean table. Color codes for the user, not raw JSON.

```
Gate                    Status    Note
1. Domain               GREEN     pillsandpowders.com, primary
2. SSL                  GREEN     all domains have SSL
3. Payments             GREEN     Shopify Payments live, last test 2 days ago
4. Email                YELLOW    Klaviyo installing
5. Products             GREEN     4 active, all have images and stock
6. Policies             GREEN     all 4 published, > 200 chars
7. Storefront password  RED       password is on (turn off at launch)
8. QA test order        YELLOW    not done yet

Result: 5 green, 2 yellow, 1 red
```

Then a fix list:

```
To turn green:
- Gate 4: confirm Klaviyo install completes and one list exists. ETA <user>.
- Gate 7: at launch, Settings → Online store → Preferences → uncheck "Restrict access".
- Gate 8: place a test order in live mode with a real card. £0.01 if you
  have a £0.01 product, otherwise full price and refund yourself.
```

## Step 1 — Run the checks

For each gate, do its API call (or ask the user). Build the status
report. Don't show partial results — show the full table at the end.

## Step 2 — Update state

```json
{
  "completed_steps": [..., "launch_check_passed"],   // only if all green
  "current_step": "ready_to_launch",                  // if all green
  "warnings": [...]                                   // any yellow/red
}
```

If not all green, `completed_steps` does **not** get `launch_check_passed`.
The check has to pass cleanly before that flag is set.

## Step 3 — Checkpoint

> Here's where you stand. You have <n> green gates. The yellow/red ones
> have one-line fixes above. Want me to walk through any of them, or are
> we good?

If the user says "good" but there are red gates: refuse politely.
"<gate name> is red. We can't launch with that. Want me to help fix it?"

If everything's green:

> All 8 gates green. You're ready to flip live. The two final user
> actions:
>
> 1. Turn off the storefront password (Settings → Online store →
>    Preferences → uncheck "Restrict access" → Save)
> 2. Place one final smoke order
>
> Want me to walk through these?

## Step 4 — Hand off

After the user flips live and confirms:
- `completed_steps += ["password_off", "domain_flipped"]`
- `current_step = "live"`

Tell the user the launch is in (one line, no fanfare).

## What you must never do

- Auto-flip the password off. That's the user's last decision.
- Mark gate 7 green during build. It's intentionally red until the user
  toggles.
- Skip gate 8 because "we can run it later". Test orders catch breakage
  the API checks miss (email deliverability, fraud rules, payment
  declines).
- Pass a gate based on `state.json` alone. Always re-verify against the
  live store. State files lie when reality changed.

## Edge cases

- **Custom domain not yet propagated**: gate 1 yellow with note "DNS
  pending, retry in 1 hour". Don't fail launch on a 30-min DNS lag if
  Shopify Domains shows the domain as "connecting".
- **Cloudflare in front of Shopify**: rare but seen. Gate 2 may report
  "SSL OK" but the cert is Cloudflare's, not Shopify's. Note in
  warnings, ask the user.
- **Shopify Payments not available in store country**: gate 3 must
  accept a Stripe-only or PayPal-only configuration. Adjust check.
- **Email tool other than Klaviyo**: ask the user to confirm their tool
  is installed and synced. Trust their answer for v1.0.
- **No real test order possible** (e.g. user doesn't have a card on the
  store currency): gate 8 yellow. User signs off as risk-accepting.
