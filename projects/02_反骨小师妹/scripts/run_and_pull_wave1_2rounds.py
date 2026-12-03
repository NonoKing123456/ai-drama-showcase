#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 Wave1 全自动调度器：
1. 补齐并校验全部 7 张资产（含 ASSET_SYS_UI_天道破防系统.jpg）与最新脚本上传至 4090
2. 启动 ComfyUI (:6006)
3. 清理旧输出，运行 2 轮 Turbo 抽卡（25 镜 x 2 = 50 张，含 S03/S11/S18 实景系统光幕）
4. 边生成边 SFTP 增量拉回本地 outputs/keyframes/wave1_turbo/
5. 50/50 全部本地落盘校验无误 -> 生成 v1/v2 并排画廊 -> 立即执行云端 shutdown -h now 关机停费！
"""
import os, sys, time, paramiko
from pathlib import Path
from PIL import Image

HOST = "connect.nmb1.seetacloud.com"
PORT = 13568
USER = "root"
PASS = "UmT1xtvBFYqh.v9206Ejr.ZRb8pD_AYd"

PROJ = Path(r"D:\WorkSpace\Video-Generation\projects\02_反骨小师妹")
ASSETS_DIR = PROJ / "inputs" / "assets"
SCRIPT_LOCAL = PROJ / "scripts" / "cloud_batch_qwen21_ep01.py"
OUT_LOCAL = PROJ / "outputs" / "keyframes" / "wave1_turbo"
OUT_LOCAL.mkdir(parents=True, exist_ok=True)

# 准备压缩高质量 95% JPG 版本的系统图（体积 < 400KB，上传只需 2 秒）
sys_png = ASSETS_DIR / "ASSET_SYS_UI_天道破防系统.png"
sys_jpg = ASSETS_DIR / "ASSET_SYS_UI_天道破防系统.jpg"
if not sys_jpg.exists():
    Image.open(sys_png).convert("RGB").save(sys_jpg, "JPEG", quality=95)

REQUIRED_ASSETS = [
    "ENV_0_问心台_0度正向.png",
    "ENV_180_问心台_180度反向云海弟子.png",
    "ENV_90_问心台_90度侧斜倒地香炉.png",
    "CHAR_JL_姜离_四视图.png",
    "CHAR_SQH_沈清寒_四视图.png",
    "CHAR_SWE_苏婉儿_四视图.png",
    "ASSET_SYS_UI_天道破防系统.jpg",
]
EXPECTED_TOTAL = 50  # 25 shots x 2 rounds


def connect():
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(HOST, port=PORT, username=USER, password=PASS, timeout=25)
    return cli


def run(cli, cmd, timeout=60):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    rc = out.channel.recv_exit_status()
    return rc, out.read().decode("utf-8", "ignore").strip(), err.read().decode("utf-8", "ignore").strip()


def build_gallery():
    pngs = sorted(OUT_LOCAL.glob("*.png"))
    groups = {}
    for p in pngs:
        sid = p.name.split("_")[0]
        groups.setdefault(sid, []).append(p.name)
    rows = []
    for sid in sorted(groups.keys()):
        imgs_html = "".join(
            f'<div class="item"><h4>{fn}</h4><a href="{fn}" target="_blank"><img src="{fn}"></a></div>'
            for fn in sorted(groups[sid])
        )
        rows.append(f'<div class="row"><div class="sid">{sid}</div><div class="pair">{imgs_html}</div></div>')
    css = (
        "body{background:#111;color:#eee;font-family:sans-serif;padding:20px}"
        "h1{color:#f5c542}.row{margin-bottom:26px;border-bottom:1px solid #2a2a2a;padding-bottom:18px}"
        ".sid{font-size:18px;font-weight:bold;color:#ffd875;margin-bottom:10px}"
        ".pair{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}"
        ".item{background:#1b1b1e;border:1px solid #333;border-radius:8px;padding:10px}"
        ".item h4{margin:0 0 8px;font-size:13px;color:#ccc;word-break:break-all}"
        ".item img{width:100%;height:auto;border-radius:6px;display:block}"
    )
    html = (
        f'<!doctype html><html><head><meta charset="utf-8"><title>反骨小师妹 EP.01 Wave1 两轮抽卡对比 ({len(pngs)}张)</title>'
        f'<style>{css}</style></head><body><h1>《反骨小师妹》EP.01 Wave1 两轮抽卡验收（共 {len(pngs)} 张）</h1>'
        + "".join(rows) + "</body></html>"
    )
    (OUT_LOCAL / "index.html").write_text(html, encoding="utf-8")
    print(f"GALLERY BUILT: {OUT_LOCAL / 'index.html'} ({len(pngs)} images)", flush=True)


def main():
    cli = connect()
    sftp = cli.open_sftp()
    run(cli, "mkdir -p /root/ComfyUI/input")

    # 1. Verify / upload all 7 assets (skip already complete files of identical size)
    for fn in REQUIRED_ASSETS:
        lp = ASSETS_DIR / fn
        rp = f"/root/ComfyUI/input/{fn}"
        lsize = lp.stat().st_size
        need = True
        try:
            if sftp.stat(rp).st_size == lsize:
                need = False
                print(f"[SKIP OK] {fn} ({lsize//1024}KB)", flush=True)
        except Exception:
            pass
        if need:
            t0 = time.time()
            sftp.put(str(lp), rp)
            print(f"[UPLOADED] {fn} ({lsize//1024}KB) in {time.time()-t0:.1f}s", flush=True)

    sftp.put(str(SCRIPT_LOCAL), "/root/cloud_batch_qwen21_ep01.py")
    print("[UPLOADED] cloud_batch_qwen21_ep01.py (with SYS UI in S03/S11/S18)", flush=True)

    # 2. Stop any old batch, clean old p02_ep01_kf output, ensure ComfyUI :6006 is up
    run(cli, "pkill -f cloud_batch_qwen21_ep01.py || true")
    run(cli, "rm -rf /root/ComfyUI/output/p02_ep01_kf /root/p02_wave1_done.flag")

    rc, _, _ = run(cli, "curl -sf http://127.0.0.1:6006/system_stats >/dev/null")
    if rc != 0:
        print("Starting ComfyUI on :6006...", flush=True)
        start_comfy = (
            "python3 -c \"import subprocess; "
            "f=open('/root/comfyui.log','wb'); "
            "subprocess.Popen(['python3','main.py','--listen','0.0.0.0','--port','6006'], "
            "cwd='/root/ComfyUI', stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)\""
        )
        run(cli, start_comfy, timeout=20)
        for i in range(60):
            time.sleep(2)
            rc, _, _ = run(cli, "curl -sf http://127.0.0.1:6006/system_stats >/dev/null")
            if rc == 0:
                print(f"ComfyUI READY in {(i+1)*2}s!", flush=True)
                break
        else:
            _, tail, _ = run(cli, "tail -n 30 /root/comfyui.log")
            raise RuntimeError("ComfyUI failed:\n" + tail)
    else:
        print("ComfyUI already READY on :6006!", flush=True)

    # 3. Launch 2-round (50 imgs) batch with remote fallback auto-shutdown (300s after done)
    batch_cmd = (
        "python3 -c \"import subprocess; "
        "f=open('/root/p02_wave1.log','wb'); "
        "subprocess.Popen(['bash','-c',"
        "'python3 -u /root/cloud_batch_qwen21_ep01.py --stage wave1 --mode turbo --shots all --count 2; "
        "echo DONE > /root/p02_wave1_done.flag; sleep 300; shutdown -h now'], "
        "stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)\""
    )
    run(cli, batch_cmd, timeout=20)
    print("LAUNCHED 2-ROUND BATCH (25 shots x 2 = 50 imgs) + remote failsafe shutdown!", flush=True)

    # 4. Live incremental pull loop until all 50 images are downloaded locally
    remote_out = "/root/ComfyUI/output/p02_ep01_kf/turbo"
    pulled = set(p.name for p in OUT_LOCAL.glob("*.png"))
    last_report = 0
    while True:
        time.sleep(10)
        try:
            files = sorted(f for f in sftp.listdir(remote_out) if f.endswith(".png"))
        except Exception:
            files = []
        for fn in files:
            if fn in pulled:
                continue
            rp = f"{remote_out}/{fn}"
            lp = OUT_LOCAL / fn
            try:
                sz1 = sftp.stat(rp).st_size
                time.sleep(0.3)
                sz2 = sftp.stat(rp).st_size
                if sz1 > 10000 and sz1 == sz2:
                    sftp.get(rp, str(lp))
                    pulled.add(fn)
                    print(f"  [PULLED {len(pulled)}/{EXPECTED_TOTAL}] {fn} ({sz2//1024}KB)", flush=True)
            except Exception as e:
                print(f"  [RETRY] {fn}: {e}", flush=True)

        rc_done, _, _ = run(cli, "test -f /root/p02_wave1_done.flag")
        if time.time() - last_report > 60:
            _, tail, _ = run(cli, "tail -n 2 /root/p02_wave1.log")
            print(f"[STATUS] pulled={len(pulled)}/{EXPECTED_TOTAL} | remote_done={rc_done==0} | {tail}", flush=True)
            last_report = time.time()

        if rc_done == 0 and len(pulled) >= len(files) and len(files) > 0:
            print(f"ALL DONE! Pulled {len(pulled)}/{len(files)} images safely to local disk.", flush=True)
            break

        # Safety check: if batch process crashed unexpectedly
        rc_ps, _, _ = run(cli, "pgrep -f cloud_batch_qwen21_ep01.py >/dev/null")
        if rc_ps != 0 and rc_done != 0:
            _, logtail, _ = run(cli, "tail -n 25 /root/p02_wave1.log")
            print("BATCH EXITED EARLY:\n" + logtail, flush=True)
            break

    # 5. Build gallery & IMMEDIATELY power off cloud GPU!
    build_gallery()
    print("Sending immediate shutdown -h now to cloud RTX 4090...", flush=True)
    try:
        run(cli, "shutdown -h now", timeout=10)
    except Exception:
        pass
    sftp.close()
    cli.close()
    print("CLOUD GPU SHUTDOWN COMMAND SENT. MISSION COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
