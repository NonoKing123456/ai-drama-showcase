#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 全自动 2 轮 MiniMax H3 Ref2VA 音画同出调度器：
- Wave 1: 25 镜 x 2 轮 = 50 条
- Wave 2 (云端自动截真实尾帧接力): S20(接S19) -> S21(接S20) & S27(接S26) x 2 轮 = 6 条
- 合计 56 条，边出边拉回本地 outputs/videos/h3_r2v_ep01/，全部落盘后立即云端 shutdown -h now！
"""
import argparse, json, shutil, tarfile, time, paramiko
from pathlib import Path
from PIL import Image

ROOT = Path(r"D:\WorkSpace\Video-Generation")
PROJ = ROOT / "projects" / "02_反骨小师妹"
WAVE1_CFG = PROJ / "prompts" / "反骨小师妹_MiniMaxH3_Ref2VA_Wave1配置.json"
BATCH_PY = ROOT / "shared_scripts" / "cloud_batch_minimax_h3_r2v.py"
OUT_LOCAL = PROJ / "outputs" / "videos" / "h3_r2v_ep01"
OUT_LOCAL.mkdir(parents=True, exist_ok=True)

CLOUD_RUNNER = r'''#!/usr/bin/env python3
import json, subprocess, sys, time
from pathlib import Path

BASE = Path(sys.argv[2])
OUT = BASE / "out_mp4"
OUT.mkdir(parents=True, exist_ok=True)
SERVER = sys.argv[1]
ROUNDS = int(sys.argv[3])
BASE_SEED = int(sys.argv[4])
BATCH = str(BASE / "cloud_batch_minimax_h3_r2v.py")

def run_h3(cfg_path, rounds=1, seed_offset=0):
    cmd = [
        "python3", "-u", BATCH,
        "--server", SERVER,
        "--config", str(cfg_path),
        "--work-root", str(BASE),
        "--out-dir", str(OUT),
        "--width", "704", "--height", "1248",
        "--no-turbo", "--scheduler", "simple",
        "--rounds", str(rounds), "--base-seed", str(BASE_SEED + seed_offset),
        "--max-minutes", "0", "--resume",
        "--restart-cmd", "bash /root/start.sh",
    ]
    print(">>> RUN:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)

def extract_last_frame(prefix, dst_png):
    cands = sorted(OUT.glob(f"{prefix}*_r1_*.mp4")) or sorted(OUT.glob(f"{prefix}*.mp4"))
    if not cands:
        raise FileNotFoundError(f"No video found for prefix {prefix}")
    src = cands[0]
    subprocess.run(
        ["ffmpeg", "-y", "-sseof", "-0.12", "-i", str(src), "-frames:v", "1", "-q:v", "2", str(dst_png)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    print(f"[TAIL-FRAME] {src.name} -> {dst_png.name}", flush=True)

# 1. Wave 1: 25 shots x ROUNDS
run_h3(BASE / "wave1.json", rounds=ROUNDS, seed_offset=0)

# 2. Wave 2A: S20 (relay from S19 tail frame) + S27 (relay from S26 tail frame)
s20_kf = BASE / "inputs" / "S20_from_S19tail.png"
s27_kf = BASE / "inputs" / "S27_from_S26tail.png"
extract_last_frame("S19_", s20_kf)
extract_last_frame("S26_", s27_kf)

w2a = {
    "project": "反骨小师妹_EP01_Wave2A",
    "scenes": [
        {
            "shot": "S20_尾帧接力_鱼眼天雷碎三冰剑",
            "length_frames": 73,
            "ref_images": ["inputs/S20_from_S19tail.png"],
            "ref_audios": [],
            "prompt": (
                "integrated_multimodal_description: Starting seamlessly from <Picture 1>, explosive dynamic anime sakuga climax breaking violently out of the opening frame, "
                "stylized 2.5D semi-impasto 3D Chinese donghua battle cinematography, 9:16 vertical framing, extreme 18mm fisheye wide-angle clash, blistering Time-Ramp acceleration and violent camera shake. "
                "Four-beat physical impact mechanics: immediately at 0.05s the camera whips dramatically onto the courtyard center as the colossal roaring purple-gold heavenly tribulation lightning bolt plunges straight down onto the defiant crimson-and-black-robed heroine — "
                "she leaps upward laughing wildly as blazing golden Foundation-stage aura merges with the divine lightning, slamming head-on into the silver-haired immortal's three glowing ice-blue Frost Swords! "
                "At 1.1s blinding radial white-gold explosion impact frame: all three ice-blue swords SHATTER violently into thousands of sparkling flying ice shards and howling purple-gold thunder arcs tearing outward across the storm-lit white-jade courtyard!\n"
                "overall_soundscape: Deafening thunderous heavenly lightning strike crashing down, blinding explosive spiritual collision boom, shattering crystalline ice swords bursting into thousands of ringing glass-like shards, howling storm shockwave.\n"
                "non_diegetic_music: N/A"
            ),
        },
        {
            "shot": "S27_尾帧接力_剑指眉心姜离炸毛",
            "length_frames": 90,
            "ref_images": ["inputs/S27_from_S26tail.png"],
            "ref_audios": ["inputs/REF_JL_姜离.wav"],
            "prompt": (
                "integrated_multimodal_description: Starting seamlessly from <Picture 1>, snappy hilarious comedic whip-push camera zooming rapidly across the sunlit courtyard straight into a tight close-up on the dark-crimson-robed young woman on the right side (keeping the glowing ice-blue sword tip hovering right in front of her nose on the left edge, zero jarring teleport), "
                "stylized 2.5D semi-impasto 3D Chinese donghua Xianxia light-comedy aesthetic, 9:16 vertical framing, bright sunlit clear azure sky. "
                "Breaking explosively out of her smug folded-arm posture, her confident smile CRACKS INSTANTLY into hilarious wide-eyed cartoon-expressive panic, eyebrows shooting sky-high, arms dropping in shock as she jolts her upper body back half a step staring at the sword tip and shouting in total comedic disbelief! "
                "Voice & acting lock: retain the bright lively young female timbre of <Audio 1>, delivered as a loud, hilariously startled, pitch-spiking comedic squawk with wide open-mouth synchronized lip articulation: "
                "<d>[Chinese] \"啥？！搬进你寝殿——跟你住一块儿？！\"</d>.\n"
                "overall_soundscape: Sharp comedic crystalline sword-tip halt ring, hilariously startled loud expressive young Mandarin female shout matching <Audio 1>'s timbre, sudden comic beat of sunlit morning breeze.\n"
                "non_diegetic_music: N/A"
            ),
        },
    ],
}
(BASE / "wave2a.json").write_text(json.dumps(w2a, ensure_ascii=False, indent=2), encoding="utf-8")
run_h3(BASE / "wave2a.json", rounds=ROUNDS, seed_offset=5000)

# 3. Wave 2B: S21 (relay from S20 shattered-swords tail frame)
s21_kf = BASE / "inputs" / "S21_from_S20tail.png"
extract_last_frame("S20_", s21_kf)
w2b = {
    "project": "反骨小师妹_EP01_Wave2B",
    "scenes": [
        {
            "shot": "S21_尾帧接力_虫眼震退仙尊散银发",
            "length_frames": 73,
            "ref_images": ["inputs/S21_from_S20tail.png"],
            "ref_audios": [],
            "prompt": (
                "integrated_multimodal_description: Starting seamlessly from <Picture 1>, visceral low worm's-eye dramatic battle impact breaking violently out of the opening explosion, "
                "stylized 2.5D semi-impasto 3D Chinese donghua battle cinematography, 9:16 vertical framing, violent camera quake and flying glowing dust. "
                "A colossal golden-violet thunder shockwave blasts horizontally across the fractured white-jade courtyard straight into the caught-off-guard silver-haired frost-robed sword immortal: "
                "he throws one wide white sleeve across his chest to brace against the blinding gale and is blasted cleanly backward THREE heavy single-direction skidding steps, boots carving dark scorch marks across the cracked white-jade tiles as his jade lotus crown tilts slightly and loose silver strands whip wildly across his stunned flushed face while storm clouds begin breaking apart overhead into rays of sunlight!\n"
                "overall_soundscape: Roaring thunderous shockwave blast, heavy boots skidding forcefully backward scraping cracked marble tiles, whipping silk robes in gale wind, crackling dissipating lightning arcs.\n"
                "non_diegetic_music: N/A"
            ),
        }
    ],
}
(BASE / "wave2b.json").write_text(json.dumps(w2b, ensure_ascii=False, indent=2), encoding="utf-8")
run_h3(BASE / "wave2b.json", rounds=ROUNDS, seed_offset=9000)

(BASE / "ALL_DONE.flag").write_text("DONE\n", encoding="utf-8")
print(f"=== ALL {28*ROUNDS} CLIPS (WAVE1 + WAVE2) FINISHED! ===", flush=True)
'''


def build_pack(stage_dir: Path, tgz_path: Path):
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    (stage_dir / "inputs").mkdir(parents=True, exist_ok=True)

    cfg = json.loads(WAVE1_CFG.read_text(encoding="utf-8"))
    for sc in cfg["scenes"]:
        new_imgs = []
        for rel in sc["ref_images"]:
            src = ROOT / rel
            jpg_name = src.stem + ".jpg"
            dst = stage_dir / "inputs" / jpg_name
            if not dst.exists():
                if src.suffix.lower() in (".jpg", ".jpeg"):
                    shutil.copy2(src, dst)
                else:
                    im = Image.open(src).convert("RGB").resize((704, 1248), Image.LANCZOS)
                    im.save(dst, "JPEG", quality=90, optimize=True)
            new_imgs.append(f"inputs/{jpg_name}")
        sc["ref_images"] = new_imgs

        new_auds = []
        for rel in sc["ref_audios"]:
            src = ROOT / rel
            dst = stage_dir / "inputs" / src.name
            if not dst.exists():
                shutil.copy2(src, dst)
            new_auds.append(f"inputs/{src.name}")
        sc["ref_audios"] = new_auds

    (stage_dir / "wave1.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(BATCH_PY, stage_dir / "cloud_batch_minimax_h3_r2v.py")
    (stage_dir / "run_p02_cloud_pipeline.py").write_text(CLOUD_RUNNER, encoding="utf-8")

    with tarfile.open(tgz_path, "w:gz") as tf:
        for p in stage_dir.rglob("*"):
            tf.add(p, arcname=p.relative_to(stage_dir).as_posix())
    print(f"PACKED {tgz_path.name}: {tgz_path.stat().st_size//1024} KB (25 JPGs + 3 WAVs + scripts)", flush=True)


def connect(host, port, user, password):
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(host, port=port, username=user, password=password, timeout=30)
    return cli


def run(cli, cmd, timeout=60):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    rc = out.channel.recv_exit_status()
    return rc, out.read().decode("utf-8", "ignore").strip(), err.read().decode("utf-8", "ignore").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", required=True)
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--base-seed", type=int, default=202601)
    ap.add_argument("--tag", default="node1_r1")
    ap.add_argument("--remote-base", default="/root/autodl-tmp/p02_h3")
    args = ap.parse_args()

    out_dir = OUT_LOCAL / args.tag
    out_dir.mkdir(parents=True, exist_ok=True)
    stage_dir = PROJ / "outputs" / f"_h3_stage_{args.tag}"
    tgz_path = PROJ / "outputs" / f"p02_h3_{args.tag}.tgz"
    expected = 28 * args.rounds

    build_pack(stage_dir, tgz_path)
    cli = connect(args.host, args.port, args.user, args.password)
    sftp = cli.open_sftp()
    run(cli, f"mkdir -p {args.remote_base}")
    need_up = True
    try:
        if sftp.stat(f"{args.remote_base}/pack.tgz").st_size == tgz_path.stat().st_size:
            need_up = False
            print(f"[{args.tag}] SKIP UPLOAD (pack.tgz already identical size)", flush=True)
    except Exception:
        pass
    if need_up:
        for att in range(1, 4):
            try:
                t0 = time.time()
                sftp.put(str(tgz_path), f"{args.remote_base}/pack.tgz")
                print(f"[{args.tag}] UPLOADED bundle in {time.time()-t0:.1f}s", flush=True)
                break
            except Exception as e:
                print(f"[{args.tag}] upload retry {att}/3: {e}", flush=True)
                try:
                    sftp.close(); cli.close()
                except Exception:
                    pass
                time.sleep(3)
                cli = connect(args.host, args.port, args.user, args.password)
                sftp = cli.open_sftp()
                if att == 3:
                    raise
    run(cli, f"cd {args.remote_base} && tar -xzf pack.tgz && rm -f ALL_DONE.flag")

    def check_port():
        for p in (6006, 6008):
            rc, _, _ = run(cli, f"curl -sf http://127.0.0.1:{p}/system_stats >/dev/null")
            if rc == 0:
                return p
        return None

    env_prefix = "export PATH=/root/miniconda3/bin:/opt/conda/bin:/usr/local/bin:$PATH; "
    port = check_port()
    if not port:
        print(f"[{args.tag}] Starting ComfyUI...", flush=True)
        start_script = (
            f"{env_prefix}cd /root/ComfyUI && "
            "SAGE=''; python -c 'from sageattention import sageattn_qk_int8_pv_fp8_cuda' 2>/dev/null && SAGE='--use-sage-attention'; "
            "python main.py --lowvram $SAGE --listen 0.0.0.0 --port 6006 --disable-metadata"
        )
        run(cli, f"python3 -c \"import subprocess; f=open('/root/comfy_boot.log','wb'); subprocess.Popen(['bash','-lc',\\\"{start_script}\\\"], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)\"", timeout=20)
        for _ in range(60):
            time.sleep(2)
            port = check_port()
            if port:
                break
        if not port:
            _, tail, _ = run(cli, "tail -n 30 /root/comfy_boot.log /root/comfy.log 2>/dev/null")
            raise RuntimeError(f"[{args.tag}] ComfyUI failed:\n" + tail)
    print(f"[{args.tag}] ComfyUI READY on port {port}!", flush=True)

    run(cli, "pkill -f run_p02_cloud_pipeline.py || true; pkill -f cloud_batch_minimax_h3_r2v.py || true")
    launch_cmd = (
        f"python3 -c \"import subprocess; f=open('{args.remote_base}/pipeline.log','wb'); "
        f"subprocess.Popen(['bash','-lc','{env_prefix}"
        f"python -u {args.remote_base}/run_p02_cloud_pipeline.py http://127.0.0.1:{port} {args.remote_base} {args.rounds} {args.base_seed}; "
        "sleep 600; shutdown -h now'], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)\""
    )
    run(cli, launch_cmd, timeout=20)
    print(f"[{args.tag}] LAUNCHED {args.rounds}-ROUND PIPELINE ({expected} clips, seed={args.base_seed}) + AUTO-SHUTDOWN!", flush=True)
    sftp.close()
    cli.close()

    remote_out = f"{args.remote_base}/out_mp4"
    pulled = set(p.name for p in out_dir.glob("*.mp4"))
    last_stat = 0
    while True:
        time.sleep(30)
        try:
            cli = connect(args.host, args.port, args.user, args.password)
            sftp = cli.open_sftp()
            try:
                files = sorted(f for f in sftp.listdir(remote_out) if f.endswith(".mp4"))
            except Exception:
                files = []
            for fn in files:
                if fn in pulled:
                    continue
                rp = f"{remote_out}/{fn}"
                lp = out_dir / fn
                s1 = sftp.stat(rp).st_size
                time.sleep(0.5)
                s2 = sftp.stat(rp).st_size
                if s1 > 50000 and s1 == s2:
                    sftp.get(rp, str(lp))
                    pulled.add(fn)
                    print(f"[{args.tag} PULLED {len(pulled)}/{expected}] {fn} ({s2//1024}KB)", flush=True)

            rc_done, _, _ = run(cli, f"test -f {args.remote_base}/ALL_DONE.flag")
            if time.time() - last_stat > 300:
                _, tail, _ = run(cli, f"tail -n 3 {args.remote_base}/pipeline.log")
                print(f"[{args.tag} {time.strftime('%H:%M:%S')}] pulled={len(pulled)}/{expected} | done={rc_done==0} | {tail}", flush=True)
                last_stat = time.time()

            if rc_done == 0 and len(pulled) >= len(files) and len(files) > 0:
                print(f"[{args.tag}] ALL {len(pulled)}/{len(files)} MP4s SAVED LOCALLY! Shutting down GPU...", flush=True)
                try:
                    run(cli, "shutdown -h now", timeout=10)
                except Exception:
                    pass
                sftp.close()
                cli.close()
                print(f"[{args.tag}] SHUTDOWN SENT! MISSION COMPLETE!", flush=True)
                return

            rc_ps, _, _ = run(cli, "pgrep -f run_p02_cloud_pipeline.py >/dev/null")
            if rc_ps != 0 and rc_done != 0:
                _, tail, _ = run(cli, f"tail -n 35 {args.remote_base}/pipeline.log")
                print(f"[{args.tag}] PIPELINE EXITED EARLY:\n" + tail, flush=True)
                sftp.close()
                cli.close()
                return

            sftp.close()
            cli.close()
        except Exception as e:
            print(f"[{args.tag} RECONNECT-WARN] {e}", flush=True)


if __name__ == "__main__":
    main()
