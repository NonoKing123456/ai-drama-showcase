#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 全片 29 镜 v4（11 项硬门禁全绿版）一键上云、增量回传与自动关机脚本
"""
import argparse
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path
import paramiko

ROOT = Path(r"D:\WorkSpace\Video-Generation")
PROJ = ROOT / "projects" / "02_反骨小师妹"
CFG_JSON = PROJ / "prompts" / "反骨小师妹_MiniMaxH3_Ref2VA_Wave1配置.json"


def ssh_connect(host: str, port: int, pw: str) -> paramiko.SSHClient:
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(host, port=port, username="root", password=pw, timeout=25)
    return cli


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--base-seed", type=int, default=505001)
    ap.add_argument("--tag", default="v4_cqa1_full")
    ap.add_argument("--remote-base", default="/root/autodl-tmp/p02_h3_v4_full")
    args = ap.parse_args()

    # 1. Run 11-gate builder first
    subprocess.run([sys.executable, str(PROJ / "scripts" / "build_h3_wave1_config.py")], check=True)
    cfg = json.loads(CFG_JSON.read_text(encoding="utf-8"))
    total = len(cfg["scenes"])
    print(f"[{args.tag}] Verified {total} scenes (11-Gate ALL GREEN).", flush=True)

    out_local = PROJ / "outputs" / "videos" / "h3_r2v_ep01" / args.tag
    out_local.mkdir(parents=True, exist_ok=True)

    # 2. Pack inputs + rewritten remote JSON
    pack_path = out_local / "_pack_v4.tgz"
    remote_cfg = dict(cfg)
    remote_scenes = []
    added = set()
    with tarfile.open(pack_path, "w:gz") as tf:
        for s in cfg["scenes"]:
            rs = dict(s)
            rs["ref_images"] = []
            for img in s["ref_images"]:
                p = ROOT / img
                arc = f"inputs/{p.name}"
                if arc not in added:
                    tf.add(p, arcname=arc)
                    added.add(arc)
                rs["ref_images"].append(arc)
            rs["ref_audios"] = []
            for aud in s["ref_audios"]:
                p = ROOT / aud
                arc = f"inputs/{p.name}"
                if arc not in added:
                    tf.add(p, arcname=arc)
                    added.add(arc)
                rs["ref_audios"].append(arc)
            remote_scenes.append(rs)
        remote_cfg["scenes"] = remote_scenes
        tmp_json = out_local / "_remote_v4.json"
        tmp_json.write_text(json.dumps(remote_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        tf.add(tmp_json, arcname="wave_v4.json")
        tf.add(ROOT / "shared_scripts" / "cloud_batch_minimax_h3_r2v.py", arcname="cloud_batch_minimax_h3_r2v.py")
    print(f"[{args.tag}] Packed {len(added)} assets -> {pack_path.stat().st_size/1024/1024:.2f} MB", flush=True)

    # 3. Upload & extract (with retry)
    rb = args.remote_base
    cli = ssh_connect(args.host, args.port, args.password)
    _, o, _ = cli.exec_command(f"mkdir -p {rb}/out_mp4 && rm -f {rb}/DONE.flag {rb}/run.log")
    o.read()
    for attempt in range(1, 4):
        try:
            sftp = cli.open_sftp()
            sftp.put(str(pack_path), f"{rb}/pack.tgz")
            sftp.close()
            break
        except Exception as e:
            print(f"[{args.tag}] SFTP retry {attempt}: {e}", flush=True)
            cli.close()
            time.sleep(3)
            cli = ssh_connect(args.host, args.port, args.password)

    _, o, e = cli.exec_command(f"cd {rb} && tar -xzf pack.tgz && ls -lh {rb}/wave_v4.json")
    print(o.read().decode("utf-8", "ignore").strip(), flush=True)

    # 4. Launch detached cloud worker (+ 15 min failsafe shutdown after DONE.flag)
    inner = (
        f"export PATH=/root/miniconda3/bin:/opt/conda/bin:/usr/local/bin:$PATH && "
        f"python3 -u {rb}/cloud_batch_minimax_h3_r2v.py "
        f"--server http://127.0.0.1:6006 "
        f"--config {rb}/wave_v4.json "
        f"--work-root {rb} "
        f"--out-dir {rb}/out_mp4 "
        f"--width 704 --height 1248 --no-turbo --steps 20 --scheduler simple "
        f"--rounds 1 --base-seed {args.base_seed} --resume && "
        f"touch {rb}/DONE.flag && (sleep 900 && shutdown -h now) &"
    )
    launch = (
        "python3 -c \"import subprocess; "
        f"subprocess.Popen(['bash', '-lc', {inner!r}], "
        f"stdin=subprocess.DEVNULL, stdout=open('{rb}/run.log', 'wb'), "
        "stderr=subprocess.STDOUT, start_new_session=True)\""
    )
    _, _, err = cli.exec_command(launch)
    e_txt = err.read().decode("utf-8", "ignore").strip()
    if e_txt:
        print(f"[{args.tag}] launch stderr: {e_txt}", flush=True)

    time.sleep(6)
    _, o2, _ = cli.exec_command(f"cat {rb}/run.log")
    print(o2.read().decode("utf-8", "ignore"), flush=True)

    # 5. Incremental pull + immediate auto-shutdown upon 29/29 completion
    pulled = {p.name for p in out_local.glob("*.mp4")}
    last_hb = 0.0
    while True:
        time.sleep(20)
        try:
            sftp = cli.open_sftp()
            files = sorted(f for f in sftp.listdir(f"{rb}/out_mp4") if f.endswith(".mp4"))
            for fn in files:
                if fn not in pulled:
                    lp = out_local / fn
                    sftp.get(f"{rb}/out_mp4/{fn}", str(lp))
                    pulled.add(fn)
                    print(f"[{args.tag} PULLED {len(pulled)}/{total}] {fn} ({lp.stat().st_size//1024}KB)", flush=True)
            done = False
            try:
                sftp.stat(f"{rb}/DONE.flag")
                done = True
            except IOError:
                pass
            sftp.close()

            now = time.time()
            if now - last_hb >= 300:
                _, tail, _ = cli.exec_command(f"tail -n 3 {rb}/run.log")
                t_txt = tail.read().decode("utf-8", "ignore").strip().replace("\n", " | ")
                print(f"[{args.tag} {time.strftime('%H:%M:%S')}] pulled={len(pulled)}/{total} done={done} | {t_txt}", flush=True)
                last_hb = now

            if done and len(pulled) >= total:
                print(f"[{args.tag}] ALL {len(pulled)}/{total} CLIPS PULLED! Sending shutdown -h now...", flush=True)
                cli.exec_command("shutdown -h now")
                break
        except Exception as ex:
            print(f"[{args.tag}] reconnect note: {ex}", flush=True)
            try:
                cli.close()
            except Exception:
                pass
            time.sleep(5)
            cli = ssh_connect(args.host, args.port, args.password)

    try:
        cli.close()
    except Exception:
        pass
    pack_path.unlink(missing_ok=True)
    print(f"[{args.tag}] FINISHED & CLOUD SHUT DOWN CLEANLY!", flush=True)


if __name__ == "__main__":
    main()
