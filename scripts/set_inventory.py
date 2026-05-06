#!/usr/bin/env python3
"""
Set inventory level for one or more Shopify products at the primary location.

Usage:
  python3 scripts/set_inventory.py --ids 15855033286981,15855033975109 --available 10
"""
import argparse
import json
import sys
from pathlib import Path

import urllib.request
import urllib.error

REPO_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = REPO_ROOT / ".env"
API_VERSION = "2024-10"


def load_env():
    env = {}
    for line in ENV_PATH.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def shopify_request(method, path, token, store_url, body=None):
    url = f"https://{store_url}/admin/api/{API_VERSION}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-Shopify-Access-Token", token)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", errors="replace")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True, help="comma-separated product IDs")
    ap.add_argument("--available", type=int, required=True)
    args = ap.parse_args()

    env = load_env()
    token = env.get("SHOPIFY_ADMIN_TOKEN")
    store_url = (env.get("SHOPIFY_STORE_URL") or "").replace("https://", "").replace("http://", "").rstrip("/")
    if not token or not store_url:
        print("Missing SHOPIFY_ADMIN_TOKEN or SHOPIFY_STORE_URL in .env", file=sys.stderr)
        sys.exit(1)

    # Get primary location
    s, r = shopify_request("GET", "/locations.json", token, store_url)
    if s != 200:
        print(f"Could not list locations (HTTP {s}): {r}", file=sys.stderr)
        sys.exit(1)
    locations = r.get("locations", [])
    primary = next((l for l in locations if l.get("active")), locations[0] if locations else None)
    if not primary:
        print("No active location found.", file=sys.stderr)
        sys.exit(1)
    location_id = primary["id"]
    print(f"Primary location: {primary['name']} (id {location_id})")

    ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    print(f"Setting available={args.available} on {len(ids)} product(s).")
    fail = 0
    for pid in ids:
        s, r = shopify_request("GET", f"/products/{pid}.json?fields=id,title,variants", token, store_url)
        if s != 200:
            fail += 1
            print(f"  ✗ {pid}  fetch failed HTTP {s}")
            continue
        product = r["product"]
        title = product["title"]
        for v in product["variants"]:
            iid = v["inventory_item_id"]
            s2, r2 = shopify_request(
                "POST",
                "/inventory_levels/set.json",
                token,
                store_url,
                {"location_id": location_id, "inventory_item_id": iid, "available": args.available},
            )
            if s2 in (200, 201):
                print(f"  ✓ {pid}  {title}  variant {v['id']}  available={args.available}")
            else:
                fail += 1
                print(f"  ✗ {pid}  {title}  variant {v['id']}  HTTP {s2}: {str(r2.get('error', r2))[:200]}")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
