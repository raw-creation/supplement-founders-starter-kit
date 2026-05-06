#!/usr/bin/env python3
"""
Update product status (draft / active / archived) for one or more Shopify products.

Usage:
  python3 scripts/set_product_status.py --ids 15855033286981,15855033975109 --status active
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
    ap.add_argument("--status", required=True, choices=["draft", "active", "archived"])
    args = ap.parse_args()

    env = load_env()
    token = env.get("SHOPIFY_ADMIN_TOKEN")
    store_url = (env.get("SHOPIFY_STORE_URL") or "").replace("https://", "").replace("http://", "").rstrip("/")
    if not token or not store_url:
        print("Missing SHOPIFY_ADMIN_TOKEN or SHOPIFY_STORE_URL in .env", file=sys.stderr)
        sys.exit(1)

    ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    print(f"Setting {len(ids)} product(s) to status='{args.status}' on {store_url}.")
    fail = 0
    for pid in ids:
        s, r = shopify_request(
            "PUT",
            f"/products/{pid}.json",
            token,
            store_url,
            {"product": {"id": int(pid), "status": args.status}},
        )
        if s in (200, 201):
            title = r.get("product", {}).get("title", "?")
            print(f"  ✓ {pid}  {title}")
        else:
            fail += 1
            print(f"  ✗ {pid}  HTTP {s}: {str(r.get('error', r))[:200]}")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
