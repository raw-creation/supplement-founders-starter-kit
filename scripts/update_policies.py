#!/usr/bin/env python3
"""
Update the four shop policies (privacy / refund / shipping / terms) with
Pills & Powders branded copy via Shopify Admin GraphQL.

Placeholders like {COMPANY} stay unfilled - Jesse/Emre will drop the legal
company name in once confirmed. Run again after updating the placeholder
values to re-sync.

Usage:
    python3 scripts/update_policies.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> dict:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k] = v.strip()
    return out


def gql(store: str, token: str, query: str, variables: dict) -> dict:
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(
        f"https://{store}/admin/api/2024-10/graphql.json",
        data=body,
        method="POST",
        headers={"X-Shopify-Access-Token": token, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


COMPANY = "PillsandPowders Ltd"
SUPPORT_EMAIL = "support@pillsandpowders.com"
ADDRESS_LINE = "[Registered address — UK]"


PRIVACY = f"""
<h2>What this covers</h2>
<p>This privacy notice explains how {COMPANY} ("we", "us", "PillsandPowders")
collects and uses information when you visit pillsandpowders.com or place an
order with us. We write this in plain language. If anything is unclear, email
{SUPPORT_EMAIL}.</p>

<h2>Information we collect</h2>
<ul>
  <li>Order details: name, shipping and billing address, email, phone, items purchased, and the last four digits of your card (the full card is held by our payment processor, never by us).</li>
  <li>Account details: if you create an account, the email and password you chose, plus the history of your orders.</li>
  <li>Website usage: pages visited, referrer, device type, approximate location from IP. Shopify and our analytics providers collect this on our behalf.</li>
  <li>Communication: anything you send us by email or through forms on the site.</li>
</ul>

<h2>Why we use it</h2>
<p>To fulfil your order, to respond to you, to run and improve the site, and to meet our legal obligations (accounting, fraud prevention, regulatory reporting).</p>

<h2>Who we share it with</h2>
<ul>
  <li>Shopify, which hosts our store and processes your payment.</li>
  <li>Shipping carriers, to deliver what you bought.</li>
  <li>Email and analytics providers, to send order confirmations and understand traffic.</li>
  <li>Authorities, when we are legally required to.</li>
</ul>
<p>We do not sell your data.</p>

<h2>How long we keep it</h2>
<p>Order records are kept for as long as UK tax and consumer law requires (typically six years). You can ask us to delete other information at any time.</p>

<h2>Your rights</h2>
<p>You can ask for a copy of what we hold, request corrections, or ask us to delete your data. Email {SUPPORT_EMAIL}. Under UK GDPR you can also complain to the Information Commissioner's Office (ico.org.uk).</p>

<h2>Contact</h2>
<p>{COMPANY}, {ADDRESS_LINE}. Email: {SUPPORT_EMAIL}.</p>
""".strip()


REFUND = f"""
<h2>30-day returns on unopened products</h2>
<p>If you are not happy with an unopened product, you can return it within 30 days of delivery for a full refund of the product price. Shipping is non-refundable unless the fault was ours.</p>

<h2>How to return</h2>
<ol>
  <li>Email {SUPPORT_EMAIL} with your order number and which item you want to return.</li>
  <li>We will reply with the return address and a reference.</li>
  <li>Post the item back to us at your own cost, with tracking we can recommend.</li>
</ol>

<h2>Opened supplements</h2>
<p>For hygiene and safety reasons we cannot accept returns of opened capsule bottles or opened powder tubs unless the product is faulty. This is standard across UK food supplements.</p>

<h2>Damaged or faulty items</h2>
<p>If anything arrives damaged, incorrect or defective, email {SUPPORT_EMAIL} with a photo within 14 days and we will replace it or refund it in full, including shipping.</p>

<h2>Refund timing</h2>
<p>Once we receive your return and confirm the product is unopened and in resellable condition, we refund within five working days to the original payment method. Your bank may take a further 2-10 days to show it.</p>

<h2>Cancelling an order</h2>
<p>Orders can be cancelled for a full refund any time before they leave our Norfolk workshop. After dispatch, treat it as a return.</p>

<h2>Contact</h2>
<p>{SUPPORT_EMAIL} - {COMPANY}.</p>
""".strip()


SHIPPING = f"""
<h2>Where we ship from</h2>
<p>Every order leaves our Norfolk, UK workshop. Nothing is drop-shipped.</p>

<h2>Dispatch time</h2>
<p>Orders placed before 14:00 UK time, Monday to Friday, are packed and dispatched the same day. Orders after 14:00, on weekends, or on UK bank holidays go out the next working day.</p>

<h2>UK delivery</h2>
<p>Standard UK delivery is 1-3 working days, shipped with a tracked service. You will receive tracking by email when we dispatch.</p>

<h2>EU and international</h2>
<p>We ship to most EU countries in 3-7 working days and to the rest of the world in 7-14 working days. Customs and import duties may apply in your country and are not included in the price - your carrier will invoice you separately if due.</p>

<h2>Tracking and issues</h2>
<p>Use the tracking link in your dispatch email. If a parcel has not moved in 5 working days (UK) or 10 working days (international), reply to that email or contact {SUPPORT_EMAIL} and we will chase the carrier. Lost parcels are replaced or refunded in full.</p>

<h2>Addresses</h2>
<p>Please check your shipping address at checkout. If we dispatch to a wrong address you supplied, return shipping is at your cost.</p>

<h2>Contact</h2>
<p>{SUPPORT_EMAIL} - {COMPANY}, {ADDRESS_LINE}.</p>
""".strip()


TERMS = f"""
<h2>About us</h2>
<p>This site, pillsandpowders.com, is operated by {COMPANY}, registered in the United Kingdom at {ADDRESS_LINE}. Contact: {SUPPORT_EMAIL}.</p>

<h2>By using the site you agree to these terms</h2>
<p>If you do not agree, please do not use the site or place an order.</p>

<h2>Our products</h2>
<p>PillsandPowders sells food supplements. Supplements are not medicines and are not intended to diagnose, treat, cure or prevent any disease. They are not a substitute for a varied diet or a healthy lifestyle. If you are pregnant, breastfeeding, have a medical condition, or are taking medication, consult a qualified healthcare professional before use.</p>
<p>Always read the label. Keep out of reach of children. Do not exceed the recommended daily intake.</p>

<h2>Pricing and orders</h2>
<p>All prices are shown in GBP and include UK VAT where applicable. Prices can change, but we will honour the price shown at the time you placed the order. If a product is listed at an obvious error price, we may cancel the order and refund you in full.</p>

<h2>Accounts</h2>
<p>You are responsible for keeping your account password private and for all activity on your account. Tell us at {SUPPORT_EMAIL} if you suspect unauthorised use.</p>

<h2>Intellectual property</h2>
<p>All content, branding, photography and copy on this site is owned by {COMPANY} or licensed to us. Please do not copy or reuse it for commercial purposes without written permission.</p>

<h2>Limitation of liability</h2>
<p>Our liability for any claim related to the site or products we sell is limited to the amount you paid for the product in question, except where the law does not allow that limit (death, personal injury, fraud).</p>

<h2>Governing law</h2>
<p>These terms are governed by the laws of England and Wales. Disputes will be handled by the courts of England and Wales.</p>

<h2>Changes</h2>
<p>We may update these terms from time to time. The version shown on this page is the current one.</p>

<h2>Contact</h2>
<p>{SUPPORT_EMAIL} - {COMPANY}, {ADDRESS_LINE}.</p>
""".strip()


POLICIES = [
    ("PRIVACY_POLICY",    "Privacy policy",    PRIVACY),
    ("REFUND_POLICY",     "Refund policy",     REFUND),
    ("SHIPPING_POLICY",   "Shipping policy",   SHIPPING),
    ("TERMS_OF_SERVICE",  "Terms of service",  TERMS),
]


MUTATION = """
mutation shopPolicyUpdate($shopPolicy: ShopPolicyInput!) {
  shopPolicyUpdate(shopPolicy: $shopPolicy) {
    shopPolicy { id type title url }
    userErrors { field message code }
  }
}
"""


def main():
    env = load_env()
    store = env["SHOPIFY_STORE_URL"]
    token = env["SHOPIFY_ADMIN_TOKEN"]

    for ptype, label, body in POLICIES:
        variables = {
            "shopPolicy": {
                "type": ptype,
                "body": body,
            }
        }
        r = gql(store, token, MUTATION, variables)
        data = r.get("data", {}).get("shopPolicyUpdate") or {}
        errs = data.get("userErrors", [])
        shop_policy = data.get("shopPolicy")
        if errs:
            print(f"  ERR  {label}  {errs}")
        elif shop_policy:
            print(f"  OK   {label}  url={shop_policy.get('url')}")
        else:
            print(f"  ???  {label}  raw={json.dumps(r)[:300]}")


if __name__ == "__main__":
    main()
