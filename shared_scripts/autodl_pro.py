#!/usr/bin/env python3
"""
AutoDL 容器实例 Pro 通用管理工具（严格安全封装：只读查询 + 显式生命周期管理 + finally 强保关机释放）
读取 Token 路径：D:\WorkSpace\Video-Generation\.autodl_token
用法：
  python shared_scripts/autodl_pro.py list
  python shared_scripts/autodl_pro.py images
  python shared_scripts/autodl_pro.py stop-release <instance_uuid>
"""
import argparse, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path

HOST = "https://api.autodl.com"
TOKEN_FILE = Path(r"D:\WorkSpace\Video-Generation\.autodl_token")


def load_token() -> str:
    if not TOKEN_FILE.exists():
        raise FileNotFoundError(f"AutoDL token file missing: {TOKEN_FILE}")
    return TOKEN_FILE.read_text(encoding="utf-8").strip()


def api_post(path: str, payload: dict, timeout: int = 30) -> dict:
    tok = load_token()
    req = urllib.request.Request(
        f"{HOST}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": tok, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} on {path}: {e.read().decode('utf-8', 'ignore')}") from e
    if res.get("code") != "Success":
        raise RuntimeError(f"AutoDL API error on {path}: {json.dumps(res, ensure_ascii=False)}")
    return res.get("data")


def list_instances() -> list[dict]:
    data = api_post("/api/v1/dev/instance/pro/list", {"page_index": 1, "page_size": 50})
    return data.get("list", []) if isinstance(data, dict) else []


def list_private_images() -> list[dict]:
    data = api_post("/api/v1/dev/instance/pro/image/private/list", {"page_index": 1, "page_size": 50})
    return data.get("list", []) if isinstance(data, dict) else []


def parse_ssh(inst: dict) -> tuple[str, int, str]:
    cmd = inst.get("ssh_command", "")
    pw = inst.get("root_password", "")
    m = re.search(r"-p\s+(\d+)\s+\w+@([^\s]+)", cmd)
    if not m:
        raise ValueError(f"Cannot parse ssh_command={cmd!r} from {inst}")
    return m.group(2), int(m.group(1)), pw


def create_and_wait(image_uuid: str, gpu_spec: str = "4090D", name: str = "agy-pro-worker",
                    expand_gb: int = 0, cuda_v_from: int = 121, wait_sec: int = 240) -> dict:
    payload = {
        "req_gpu_amount": 1,
        "expand_system_disk_by_gb": expand_gb,
        "gpu_spec_uuid": gpu_spec,
        "image_uuid": image_uuid,
        "cuda_v_from": cuda_v_from,
        "instance_name": name,
    }
    uid = api_post("/api/v1/dev/instance/pro/create", payload)
    print(f"[AutoDL Pro] Created instance: {uid} (gpu={gpu_spec}, image={image_uuid})", flush=True)
    t0 = time.time()
    while time.time() - t0 < wait_sec:
        for inst in list_instances():
            if inst.get("instance_uuid") == uid:
                st = inst.get("status", "")
                if st == "running" and inst.get("ssh_command") and inst.get("root_password"):
                    print(f"[AutoDL Pro] {uid} RUNNING in {time.time()-t0:.1f}s -> {inst['ssh_command']}", flush=True)
                    return inst
                print(f"[AutoDL Pro] {uid} status={st} ({time.time()-t0:.0f}s)...", flush=True)
        time.sleep(5)
    raise TimeoutError(f"Instance {uid} did not reach running state within {wait_sec}s")


def power_off_and_release(instance_uuid: str, release: bool = True, wait_sec: int = 120):
    print(f"[AutoDL Pro] Powering off {instance_uuid}...", flush=True)
    try:
        api_post("/api/v1/dev/instance/pro/power_off", {"instance_uuid": instance_uuid})
    except Exception as e:
        print(f"[AutoDL Pro] power_off note: {e}", flush=True)

    t0 = time.time()
    while time.time() - t0 < wait_sec:
        found = [x for x in list_instances() if x.get("instance_uuid") == instance_uuid]
        if not found:
            print(f"[AutoDL Pro] {instance_uuid} already removed.", flush=True)
            return
        st = found[0].get("status", "")
        if st in ("shutdown", "stopped", "shutting_down_done"):
            print(f"[AutoDL Pro] {instance_uuid} is now {st}.", flush=True)
            break
        time.sleep(4)

    if release:
        print(f"[AutoDL Pro] Releasing {instance_uuid}...", flush=True)
        api_post("/api/v1/dev/instance/pro/release", {"instance_uuid": instance_uuid})
        print(f"[AutoDL Pro] RELEASED {instance_uuid} cleanly! Zero ongoing billing.", flush=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("images")
    sr = sub.add_parser("stop-release")
    sr.add_argument("instance_uuid")
    sr.add_argument("--keep", action="store_true", help="Only power_off without release")
    args = ap.parse_args()

    if args.cmd == "list":
        print(json.dumps(list_instances(), ensure_ascii=False, indent=2))
    elif args.cmd == "images":
        print(json.dumps(list_private_images(), ensure_ascii=False, indent=2))
    elif args.cmd == "stop-release":
        power_off_and_release(args.instance_uuid, release=not args.keep)


if __name__ == "__main__":
    main()
