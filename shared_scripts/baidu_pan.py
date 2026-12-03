#!/usr/bin/env python3
"""Official Baidu Netdisk Open API helper (OAuth 2.0 + xpan/file + xpan/multimedia)."""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT_DIR / ".baidu_pan_token.json"
UA = "pan.baidu.com"


def http_get_json(url: str, params: dict) -> dict:
    query = urllib.parse.urlencode(params)
    full_url = f"{url}?{query}"
    req = urllib.request.Request(full_url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def save_token(data: dict, app_key: str, secret_key: str):
    data["app_key"] = app_key
    data["secret_key"] = secret_key
    data["saved_at"] = int(time.time())
    TOKEN_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_token() -> dict:
    if not TOKEN_FILE.exists():
        raise SystemExit(f"Token file not found: {TOKEN_FILE}")
    return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))


def exchange_code(code: str, app_key: str, secret_key: str):
    data = http_get_json(
        "https://openapi.baidu.com/oauth/2.0/token",
        {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": app_key,
            "client_secret": secret_key,
            "redirect_uri": "oob",
        },
    )
    if "access_token" not in data:
        print("TOKEN_ERROR:", json.dumps(data, ensure_ascii=False))
        sys.exit(1)
    save_token(data, app_key, secret_key)
    print(f"TOKEN_OK: expires_in={data.get('expires_in')} scope={data.get('scope')}")


def list_dir(token: str, remote_dir: str, limit: int = 1000) -> list:
    items = []
    start = 0
    while True:
        res = http_get_json(
            "https://pan.baidu.com/rest/2.0/xpan/file",
            {
                "method": "list",
                "access_token": token,
                "dir": remote_dir,
                "start": start,
                "limit": limit,
                "order": "name",
            },
        )
        errno = res.get("errno")
        if errno != 0:
            raise RuntimeError(f"list_dir({remote_dir}) failed: errno={errno}, res={res}")
        batch = res.get("list", [])
        items.extend(batch)
        if len(batch) < limit:
            break
        start += len(batch)
    return items


def walk_dir(token: str, remote_dir: str, max_depth: int = 3, depth: int = 0):
    items = list_dir(token, remote_dir)
    indent = "  " * depth
    for it in items:
        is_dir = bool(it.get("isdir"))
        tag = "DIR " if is_dir else "FILE"
        size_mb = it.get("size", 0) / (1024 * 1024)
        size_str = f"{size_mb:.2f}MB" if not is_dir else "-"
        print(f"{indent}[{tag}] {it.get('server_filename')} | fs_id={it.get('fs_id')} | {size_str} | {it.get('path')}")
        if is_dir and depth < max_depth:
            try:
                walk_dir(token, it["path"], max_depth=max_depth, depth=depth + 1)
            except Exception as e:
                print(f"{indent}  [ERR] {e}")


def get_dlinks(token: str, fsids: list[int]) -> list[dict]:
    res = http_get_json(
        "https://pan.baidu.com/rest/2.0/xpan/multimedia",
        {
            "method": "filemetas",
            "access_token": token,
            "fsids": json.dumps(fsids),
            "dlink": 1,
        },
    )
    if res.get("errno") != 0:
        raise RuntimeError(f"filemetas failed: {res}")
    return res.get("list", [])


def download_file(token: str, dlink: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"{dlink}&access_token={urllib.parse.quote(token)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as f:
        total = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            f.write(chunk)
            total += len(chunk)
    return total


def main():
    if len(sys.argv) < 2:
        print("Usage: baidu_pan.py <auth|ls|tree|dl> ...")
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "auth":
        code, app_key, secret_key = sys.argv[2], sys.argv[3], sys.argv[4]
        exchange_code(code, app_key, secret_key)
    elif cmd == "ls":
        token = load_token()["access_token"]
        remote_dir = sys.argv[2] if len(sys.argv) > 2 else "/"
        for it in list_dir(token, remote_dir):
            tag = "DIR " if it.get("isdir") else "FILE"
            print(f"[{tag}] {it.get('server_filename')} | fs_id={it.get('fs_id')} | size={it.get('size')} | {it.get('path')}")
    elif cmd == "tree":
        token = load_token()["access_token"]
        remote_dir = sys.argv[2]
        max_depth = int(sys.argv[3]) if len(sys.argv) > 3 else 2
        walk_dir(token, remote_dir, max_depth=max_depth)
    elif cmd == "search":
        token = load_token()["access_token"]
        kw = sys.argv[2]
        remote_dir = sys.argv[3] if len(sys.argv) > 3 else "/"
        res = http_get_json(
            "https://pan.baidu.com/rest/2.0/xpan/file",
            {
                "method": "search",
                "access_token": token,
                "key": kw,
                "dir": remote_dir,
                "recursion": 1,
            },
        )
        if res.get("errno") != 0:
            raise RuntimeError(f"search failed: {res}")
        items = res.get("list", [])
        print(f"SEARCH '{kw}' in '{remote_dir}': {len(items)} results")
        for it in items[:100]:
            tag = "DIR " if it.get("isdir") else "FILE"
            size_mb = it.get("size", 0) / (1024 * 1024)
            size_str = f"{size_mb:.2f}MB" if not it.get("isdir") else "-"
            print(f"[{tag}] {it.get('server_filename')} | fs_id={it.get('fs_id')} | {size_str} | {it.get('path')}")
    elif cmd == "dl":
        token = load_token()["access_token"]
        fs_id = int(sys.argv[2])
        dest = Path(sys.argv[3])
        metas = get_dlinks(token, [fs_id])
        if not metas or not metas[0].get("dlink"):
            raise RuntimeError(f"No dlink returned for fs_id={fs_id}: {metas}")
        n = download_file(token, metas[0]["dlink"], dest)
        print(f"DOWNLOADED {dest} ({n} bytes)")
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
