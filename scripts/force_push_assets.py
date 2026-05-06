#!/usr/bin/env python3
"""
force_push_assets.py — overwrite Shopify theme JSON/Liquid assets via Admin API.

Why this exists: `shopify theme push` performs a smart merge for templates
and section-group JSON — once a theme is deployed and admin has any state on
it, the CLI no longer overwrites those files cleanly. Section-group changes,
template-level wiring, and settings_data updates need a hard PUT against
the Admin REST asset endpoint to take effect.

Usage:
    python3 scripts/force_push_assets.py [--theme-id ID] [--paths PATH ...]

Without --paths, force-pushes the standard set of high-impact JSON files:
    config/settings_data.json
    sections/header-group.json
    sections/footer-group.json
    templates/index.json
    templates/product.json
    templates/cart.json
    templates/404.json
    templates/page.about.json
    templates/page.how-it-works.json
    templates/page.vote.json
    templates/page.contact.json
    templates/collection.json
    templates/password.json

With --paths, only those files are pushed.

Reads SHOPIFY_STORE_URL and SHOPIFY_ADMIN_TOKEN from .env.

Without --theme-id, picks the theme with role=main (or first unpublished).

Re-runnable. Reports per-file success/fail.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request


DEFAULT_PATHS = [
    "config/settings_data.json",
    "sections/header-group.json",
    "sections/footer-group.json",
    "templates/index.json",
    "templates/product.json",
    "templates/cart.json",
    "templates/404.json",
    "templates/page.about.json",
    "templates/page.how-it-works.json",
    "templates/page.vote.json",
    "templates/page.contact.json",
    "templates/collection.json",
    "templates/password.json",
]

API_VERSION = "2024-10"


def load_env(env_path: pathlib.Path) -> dict[str, str]:
    if not env_path.exists():
        return {}
    out: dict[str, str] = {}
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def api_call(store: str, token: str, method: str, path: str, body: dict | None = None) -> dict:
    url = f"https://{store}/admin/api/{API_VERSION}/{path}"
    data = json.dumps(body).encode("utf-8") if body else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "X-Shopify-Access-Token": token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read()
            if not raw:
                return {}
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"raw": raw.decode("utf-8", errors="replace")}
        raise RuntimeError(
            f"HTTP {exc.code} on {method} {path}: {json.dumps(payload)[:400]}"
        ) from exc


def find_theme(store: str, token: str, want_id: str | None) -> dict:
    themes = api_call(store, token, "GET", "themes.json").get("themes", [])
    if not themes:
        raise RuntimeError("no themes on this store")
    if want_id:
        for t in themes:
            if str(t["id"]) == str(want_id):
                return t
        raise RuntimeError(f"theme id {want_id} not found")
    # Prefer main; otherwise the first unpublished; otherwise the first.
    for t in themes:
        if t.get("role") == "main":
            return t
    for t in themes:
        if t.get("role") == "unpublished":
            return t
    return themes[0]


def push_one(store: str, token: str, theme_id: int, theme_dir: pathlib.Path, rel_path: str) -> tuple[str, str]:
    src = theme_dir / rel_path
    if not src.exists():
        return ("skip", f"not in source: {rel_path}")
    body = {
        "asset": {
            "key": rel_path,
            "value": src.read_text(encoding="utf-8"),
        }
    }
    api_call(store, token, "PUT", f"themes/{theme_id}/assets.json", body)
    return ("ok", rel_path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme-id", help="target theme id (defaults to main)")
    parser.add_argument(
        "--theme-dir",
        default="shopify-theme",
        help="local theme source directory (default: shopify-theme)",
    )
    parser.add_argument(
        "--paths",
        nargs="*",
        help="specific theme paths to push (defaults to high-impact JSON set)",
    )
    parser.add_argument("--env", default=".env", help="env file path")
    args = parser.parse_args(argv)

    env_path = pathlib.Path(args.env)
    env = {**os.environ, **load_env(env_path)}
    store = env.get("SHOPIFY_STORE_URL")
    token = env.get("SHOPIFY_ADMIN_TOKEN")
    if not store or not token:
        print("missing SHOPIFY_STORE_URL or SHOPIFY_ADMIN_TOKEN in .env", file=sys.stderr)
        return 1

    theme_dir = pathlib.Path(args.theme_dir)
    if not theme_dir.is_dir():
        print(f"theme dir not found: {theme_dir}", file=sys.stderr)
        return 1

    try:
        theme = find_theme(store, token, args.theme_id)
    except RuntimeError as exc:
        print(f"theme lookup failed: {exc}", file=sys.stderr)
        return 1

    paths = args.paths or DEFAULT_PATHS
    results: list[tuple[str, str]] = []
    for rel in paths:
        try:
            results.append(push_one(store, token, theme["id"], theme_dir, rel))
        except RuntimeError as exc:
            results.append(("fail", f"{rel}: {exc}"))

    ok = sum(1 for s, _ in results if s == "ok")
    skip = sum(1 for s, _ in results if s == "skip")
    fail = sum(1 for s, _ in results if s == "fail")

    print(json.dumps({
        "theme_id": theme["id"],
        "theme_name": theme.get("name"),
        "theme_role": theme.get("role"),
        "ok": ok,
        "skip": skip,
        "fail": fail,
        "results": [{"status": s, "info": i} for s, i in results],
    }, indent=2))

    return 0 if fail == 0 else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
