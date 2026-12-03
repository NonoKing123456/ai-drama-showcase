#!/usr/bin/env python3
"""红果 AI 短剧 v9.2 跨集通用 Stage 6 MiniMax H3 音色参考库构建器（shared_scripts/build_ref_audio_bank.py）。
严格对齐 MiniMax H3 官方规范（nodes_minimax_h3.py）：
- 单条参考音频官方推荐 2.0–15.0s（最佳实践 3.0–6.0s 饱满干净干声，不再受限于视频长度）；
- 支持通过 --master-ref <speaker>=<wav/mp3> 为任意角色指定黄金母本干声（如 Downloads/111.wav、Seed Audio 1.0 满血干声）；
- 支持通过 --emo-ref <speaker>:<emotion>=<wav/mp3> 为特定情绪指定专属饱满干声（如苏婉儿哭诉 vs 破防暴怒）；
- 自动统一转为 48kHz 单声道 16-bit PCM WAV 并持久化写入 epXX_state.json 与 storyboard.json。
"""
import argparse
import json
import subprocess
import wave
from collections import defaultdict
from pathlib import Path


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(p)], text=True
    )
    return float(out.strip())


def prepare_ref_wav(src: Path, dst: Path, min_sec: float = 2.0, max_sec: float = 6.5, target_lufs: float = -16.0, lead_sil_ms: int = 80, tail_sil_ms: int = 120) -> float:
    """v10.3 升级：自动统一 -16 LUFS 响度 + 头部 80ms 静音 + 尾部 120ms 缓冲，48kHz mono PCM。"""
    dur = probe_dur(src)
    cut = min(dur, max_sec)
    fade_st = max(0.0, cut - 0.05)
    lead_s = lead_sil_ms / 1000.0
    tail_s = tail_sil_ms / 1000.0
    dst.parent.mkdir(parents=True, exist_ok=True)
    af = (
        f"highpass=f=80,"
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=9,"
        f"afade=t=in:st=0:d=0.02,afade=t=out:st={fade_st:.3f}:d=0.05,"
        f"adelay={lead_sil_ms}|{lead_sil_ms},"
        f"apad=pad_dur={tail_s:.3f},"
        f"aresample=48000"
    )
    subprocess.run([
        "ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(src),
        "-t", f"{cut + lead_s + tail_s:.3f}",
        "-af", af,
        "-ac", "1", "-c:a", "pcm_s16le", str(dst),
    ], check=True, stdin=subprocess.DEVNULL)
    with wave.open(str(dst), "rb") as w:
        real_d = w.getnframes() / float(w.getframerate())
    if real_d < min_sec:
        print(f"  [WARN] {dst.name} 仅 {real_d:.2f}s < 官方下限 {min_sec:.1f}s，可能影响 H3 音色克隆稳态！")
    return real_d


def parse_kv_list(items: list[str]) -> dict[str, Path]:
    res = {}
    for it in items or []:
        if "=" not in it:
            raise SystemExit(f"[ERR] 参数格式须为 KEY=PATH，收到：{it}")
        k, v = it.split("=", 1)
        p = Path(v.strip())
        if not p.exists():
            raise SystemExit(f"[ERR] 指定参考音不存在：{p}")
        res[k.strip()] = p
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="v9.2 MiniMax H3 3–6s 黄金音色参考库构建器")
    ap.add_argument("config", type=Path, help="项目 storyboard.json 路径")
    ap.add_argument("--work-root", type=Path, default=None, help="项目根目录")
    ap.add_argument("--max-sec", type=float, default=6.5, help="单条参考音最大时长（默认 6.5s，官方支持 2–15s）")
    ap.add_argument("--master-ref", action="append", default=[], help="按角色指定黄金母本：speaker=path（可多次传）")
    ap.add_argument("--emo-ref", action="append", default=[], help="按角色+情绪指定专属母本：speaker:emotion=path（可多次传）")
    ap.add_argument("--gen-golden", action="store_true", help="按 series_bible.json 为缺失的共享跨集黄金母本自动生成 4.5–6.0s 定调干声")
    args = ap.parse_args()

    wroot = args.work_root or args.config.resolve().parent
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    scenes = cfg.get("scenes", [])
    master_refs = parse_kv_list(args.master_ref)
    emo_refs = parse_kv_list(args.emo_ref)

    # 优先复用剧集共享黄金音库（<project_root>/assets/ref_audio_bank/），80 集声纹零漂移
    shared_bank_dirs = [wroot / "assets" / "ref_audio_bank", wroot.parent / "assets" / "ref_audio_bank"]

    def find_shared_golden(spk: str, emo: str) -> Path | None:
        for d in shared_bank_dirs:
            for nm in (f"{spk}_{emo}.wav", f"{spk}_default.wav", f"{spk}_master_clean.wav"):
                cand = d / nm
                if cand.is_file() and cand.stat().st_size > 4000:
                    return cand
        return None

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for s in scenes:
        if s.get("audio_mode") in ("h3_speak", "inner_vo") and s.get("speaker"):
            emo_k = str(s.get("emotion") or "default").strip()
            groups[(s["speaker"], emo_k)].append(s)

    bank_dir = wroot / "ref_audio_bank"
    bank_dir.mkdir(parents=True, exist_ok=True)
    rel_map: dict[tuple[str, str], str] = {}

    if args.gen_golden:
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        from minimax_tts import PRESET_CAST, synth_minimax
        b_rel = cfg.get("series_bible", "series_bible.json")
        b_path = (wroot / b_rel) if (wroot / b_rel).is_file() else (wroot.parent / b_rel)
        bible = json.loads(b_path.read_text(encoding="utf-8")) if b_path.is_file() else {}
        golden_dir = b_path.parent / "assets" / "ref_audio_bank"
        golden_dir.mkdir(parents=True, exist_ok=True)
        pron_dict = bible.get("pronunciation_dict")
        sample_lines = {
            "cold": "太清宗的规矩立了三百年，凡事讲求清净利落，莫要在我面前耍这些无谓的小聪明。",
            "tearful": "师尊明鉴，弟子方才也是急着替宗门分忧，实在没想到竟会闹出这般大的误会，心里难受极了。",
            "shocked": "这绝不可能！方才明明还好端端放在匣子里的东西，怎么一转眼就凭空少了一大半？",
            "default": "今日山风清朗，咱们先把这笔陈年旧账一页页翻清楚，免得日后再生出什么不必要的枝节。",
        }
        for (spk, emo) in sorted(groups.keys()):
            if find_shared_golden(spk, emo):
                continue
            cinfo = bible.get("characters", {}).get(spk, {})
            vcfg = cinfo.get("voice", {})
            base = PRESET_CAST.get(vcfg.get("minimax_preset", "lively_heroine"), PRESET_CAST["lively_heroine"])
            eover = vcfg.get("emotions", {}).get(emo, {})
            raw_p = golden_dir / f"_{spk}_{emo}_raw.wav"
            out_g = golden_dir / f"{spk}_{emo}.wav"
            txt = sample_lines.get(emo, sample_lines["default"])
            vid = str(vcfg.get("voice_id", "") or "")
            synth_minimax(
                txt, raw_p, voice_id=vid,
                timbre_weights=None if vid else (vcfg.get("timbre_weights") or base["timbre_weights"]),
                pitch=int(vcfg.get("pitch", base["pitch"])),
                emotion=eover.get("minimax_emotion", base["default_emotion"]),
                speed=float(eover.get("speed", base["default_speed"])),
                intensity=int(eover.get("intensity", base["default_intensity"])),
                voice_modify_timbre=int(eover.get("timbre", base.get("default_timbre", 0))),
                subtitle_enable=False, language_boost="Chinese", pronunciation_dict=pron_dict, sample_rate=44100,
            )
            gd = prepare_ref_wav(raw_p, out_g, max_sec=args.max_sec)
            raw_p.unlink(missing_ok=True)
            print(f"  [GEN-GOLDEN] {out_g} -> {gd:.2f}s")

    print(f"=== 构建 v10.3 H3 Ref2VA 音色参考库（官方 2–15s 规范 · 共 {len(groups)} 组）===")
    for (spk, emo), items in sorted(groups.items()):
        emo_key = f"{spk}:{emo}"
        shared_g = find_shared_golden(spk, emo)
        if emo_key in emo_refs:
            src_p, tag = emo_refs[emo_key], f"emo_ref({emo_refs[emo_key].name})"
        elif spk in master_refs:
            src_p, tag = master_refs[spk], f"master_ref({master_refs[spk].name})"
        elif shared_g is not None:
            src_p, tag = shared_g, f"golden_shared({shared_g.name})"
        else:
            cands = []
            for s in items:
                rel = s.get("scratch_audio", "")
                p = (wroot / rel) if rel else None
                if p and p.exists():
                    cands.append((probe_dur(p), s["shot"], p))
            if not cands:
                raise FileNotFoundError(f"({spk}, {emo}) 缺失参考音，请通过 --master-ref/--emo-ref 指定或先跑配音")
            cands.sort(key=lambda x: abs(x[0] - 4.5))
            _, src_sid, src_p = cands[0]
            tag = f"scratch({src_sid})"

        out_name = f"{spk}_{emo}.wav"
        out_p = bank_dir / out_name
        real_d = prepare_ref_wav(src_p, out_p, max_sec=args.max_sec)
        rel_map[(spk, emo)] = f"ref_audio_bank/{out_name}"
        print(f"  [OK] {out_name:30s} <- {tag:34s} -> {real_d:.2f}s (48kHz mono)")

    ep_tag = str(cfg.get("episode", "EP01")).lower().replace(".", "")
    st_path = wroot / (cfg.get("state_file") or f"{ep_tag}_state.json")
    st_cfg = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {"episode": cfg.get("episode", "EP01"), "shots": {}}
    st_shots = st_cfg.setdefault("shots", {})

    bound = 0
    for s in scenes:
        sid = s["shot"]
        if s.get("audio_mode") in ("h3_speak", "inner_vo") and s.get("speaker"):
            emo_k = str(s.get("emotion") or "default").strip()
            ref_rel = [rel_map[(s["speaker"], emo_k)]]
            bound += 1
        else:
            ref_rel = []
        s["ref_audios"] = ref_rel
        st_shots.setdefault(sid, {})["ref_audios"] = ref_rel

    st_path.write_text(json.dumps(st_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    args.config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] 已为 {bound} 镜 h3_speak + inner_vo 绑定 3–6s 黄金参考音（0 TTS 调用）并同步持久化至 {st_path.name} & {args.config.name}")


if __name__ == "__main__":
    main()
