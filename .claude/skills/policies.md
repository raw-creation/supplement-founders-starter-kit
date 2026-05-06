---
name: policies
description: Write Refund, Shipping, Terms, and Privacy policies on the connected Shopify store. Use when the user says "write policies", "publish policies", "do my policies", or after deploy hands off and the user wants to fill the legal pages. Walks the user through one Shopify admin click (turn off auto-generated Privacy policy), then runs scripts/update_policies.py to write all four policies via shopPolicyUpdate, with placeholders for company name and registered address that the user fills in once.
---

# Write policies

Pages: Refund, Shipping, Terms of Service, Privacy.

## Pre-flight

Read `.memory/session-state.json`. Verify:
- `state.shopify.store_url` is set
- `state.shopify.scopes_granted` includes `write_legal_policies`
  (else: tell the user to add the scope, reinstall the Custom App, paste a
  fresh token, then re-run.)

## Step 1 — Privacy auto-toggle

This is the **one** manual step. Shopify auto-generates a default Privacy
policy and locks the GraphQL mutation while auto-management is on. We
need it off.

Tell the user:

> Quick one-click step: I need you to turn off Shopify's auto-generated
> Privacy policy. It blocks me from writing your own version.
>
> 1. Open: `https://<store>.myshopify.com/admin/settings/legal`
> 2. Find "Privacy policy"
> 3. Click "Manage" or the toggle marked "Auto-generated privacy policy"
> 4. Turn it OFF
> 5. Save
>
> Tell me when that's done.

Do not proceed until the user says it's off.

## Step 2 — Collect company info

Three placeholders need real values before policies are public-ready:

> I need three pieces of information for the policies:
>
> 1. **Legal company name** (the entity behind the brand, e.g.
>    "Bioprofile Limited"). This goes on Refund, Shipping, Terms.
> 2. **Support email address** (where customers send refund/shipping
>    questions). This goes on Refund, Shipping.
> 3. **Registered company address** (full registered address with
>    country). This goes on Terms, Privacy.
>
> If you don't have all three yet, I can use placeholders ("[Legal
> company name]" etc.) and you fill them in by re-running this skill once
> you do.

Capture answers. If user defers, use placeholder strings.

## Step 3 — Run update_policies.py

The script lives in `scripts/update_policies.py`. It uses the
`shopPolicyUpdate` GraphQL mutation for the four ShopPolicyType enums:

- `REFUND_POLICY`
- `SHIPPING_POLICY`
- `TERMS_OF_SERVICE`
- `PRIVACY_POLICY`

Edit the three constants at the top of the script (or pass them as
environment variables) before running:

```
COMPANY_NAME="Bioprofile Limited"
SUPPORT_EMAIL="support@..."
COMPANY_ADDRESS="..., Norfolk, UK"
```

(In v1.1 this becomes a CLI flag and an interactive prompt; for v1.0,
edit-and-run is fine because it's the kit's own script.)

Run:

```
python3 scripts/update_policies.py
```

Read the output. It should report 4 successful updates. If Privacy fails
with "Automatic management for Privacy Policy must be turned off", go
back to Step 1; the user didn't actually toggle.

## Step 4 — Update state

```json
{
  "completed_steps": [..., "policies_written"],
  "current_step": "policies_review"
}
```

## Step 5 — Checkpoint

> Policies are published. Open these URLs and skim:
>
> - `https://<store>.myshopify.com/policies/refund-policy`
> - `https://<store>.myshopify.com/policies/shipping-policy`
> - `https://<store>.myshopify.com/policies/terms-of-service`
> - `https://<store>.myshopify.com/policies/privacy-policy`
>
> The voice should sound like your brand, not Shopify's. The placeholders
> for company name and address should look right (or be obvious
> placeholders if you deferred). What's off?

If the user names changes, edit the relevant section of
`update_policies.py` (each policy is a literal HTML string in the file)
and re-run.

If the user says "looks good", move on.

## Step 6 — Hand off

> Policies are in. What's next? More products, the launch check, or
> something else?

## Edge cases

- **Privacy policy still locked**: the toggle is off but the mutation
  still rejects → wait 30 seconds and retry once. Shopify caches the
  setting briefly.
- **Custom legal text already in admin**: the script overwrites whatever
  is there. Confirm with the user before running if `state.warnings`
  contains `policies_existing`.
- **User wants a policy in non-English**: v1.0 is English-only. Note in
  state and let the user paste a translated version into admin manually.
- **GDPR-specific Privacy clauses**: the kit's Privacy policy includes
  GDPR-aligned language (rights, lawful basis, data retention) by default
  for UK/EU stores. If the store country is outside UK/EU, the user
  should review and trim — note in state warnings.

## What you must never do

- Skip Step 1 (the toggle) and try to push Privacy first. It will fail and
  confuse the user.
- Hardcode the user's real company name into the kit's repository. The
  values live in `update_policies.py` constants only after the user has
  filled them in (and that file is part of the user's local kit, never
  re-distributed).
- Suggest a policy clause that contradicts the user's stated voice or
  business model.
