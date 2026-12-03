#!/usr/bin/env python3
"""通用 MiniMax speech-2.8-hd 批量试音与心声母带工具（彻底废止本地 IndexTTS-2.5）：
读取 storyboard.json 生成高戏感 Scratch / 心声 VO 音频并自动回写 tts_dur 与建议 H3 帧长。"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from minimax_tts import PRESET_CAST, synth_minimax

H3_VALID_FRAMES = [73, 90, 107, 124, 141, 161]

EMO_DEFAULTS = {
    "cold": ("disgusted", 1.02, 65),
    "tearful": ("sad", 1.08, 58),
    "eager": ("happy", 1.08, 52),
    "shocked": ("angry", 1.14, 72),
    "sweet": ("happy", 1.12, 54),
    "pleading": ("sad", 1.08, 48),
    "greedy": ("happy", 1.14, 60),
    "forced_smile": ("calm", 1.02, 42),
    "smug_vo": ("happy", 1.14, 56),
    "soft_vo": ("calm", 1.04, 46),
    "angry_vo": ("angry", 1.14, 62),
    "sly_vo": ("happy", 1.12, 54),
}


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(p)], text=True
    )
    return float(out.strip())


def trim_silence(wav_path: Path) -> float:
    tmp = wav_path.with_suffix(".trim.wav")
    af = (
        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.08,"
        "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.12,areverse"
    )
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav_path), "-af", af, str(tmp)], check=True)
    tmp.replace(wav_path)
    return probe_dur(wav_path)


def recommend_frames(tts_dur: float, fps: float = 24.0) -> int:
    need = tts_dur + 0.75
    for f in H3_VALID_FRAMES:
        if f / fps >= need:
            return f
    return H3_VALID_FRAMES[-1]


def resolve_minimax_params(cfg: dict, speaker: str, emotion: str, shot_id: str = "") -> dict:
    vp = cfg.get("voice_profiles", {}).get(speaker, {})
    preset_key = vp.get("minimax_preset", "lively_heroine")
    base = PRESET_CAST.get(preset_key, PRESET_CAST["lively_heroine"])
    mm_emo, mm_spd, mm_int = EMO_DEFAULTS.get(emotion, (base["default_emotion"], base["default_speed"], base["default_intensity"]))
    emo_over = vp.get("emotions", {}).get(emotion, {})
    shot_over = cfg.get("voice_profiles", {}).get("shot_overrides", {}).get(shot_id, {})
    return {
        "voice_id": str(vp.get("voice_id", "") or ""),
        "timbre_weights": vp.get("timbre_weights") or base["timbre_weights"],
        "pitch": int(vp.get("pitch", base["pitch"])),
        "emotion": shot_over.get("minimax_emotion", emo_over.get("minimax_emotion", mm_emo)),
        "speed": float(shot_over.get("speed", emo_over.get("speed", mm_spd))),
        "intensity": int(shot_over.get("intensity", emo_over.get("intensity", mm_int))),
        "timbre": int(shot_over.get("timbre", emo_over.get("timbre", base.get("default_timbre", 0)))),
        "model": str(shot_over.get("model", emo_over.get("model", "speech-2.8-hd"))),
        "tts_text": str(shot_over.get("tts_text", "")),
    }


def main():
    ap = argparse.ArgumentParser(description="MiniMax speech-2.8-hd 批量试音并回写 tts_dur")
    ap.add_argument("config", type=Path, help="项目 storyboard.json")
    ap.add_argument("--work-root", type=Path, default=None, help="项目根目录")
    ap.add_argument("--auto-frames", action="store_true", help="按实测时长向上对齐安全 length_frames（仅 h3_speak）")
    ap.add_argument("--shots", nargs="*", help="仅重录指定镜号，如 S02 S04")
    ap.add_argument("--resume", action="store_true", help="跳过已有非空 WAV（仅裁静默并回写 tts_dur）")
    ap.add_argument("--interval", type=float, default=3.2, help="每次 API 请求间隔秒数（防 MiniMax RPM 限流）")
    ap.add_argument("--dry-run", action="store_true", help="仅校验音色参数与台词，不调 API")
    args = ap.parse_args()

    wroot = args.work_root or args.config.resolve().parent
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    fps = float(cfg.get("fps", 24))
    out_dir = wroot / "scratch_audio"
    out_dir.mkdir(parents=True, exist_ok=True)

    tasks = []
    for s in cfg.get("scenes", []):
        amode = s.get("audio_mode", "")
        dlg = str(s.get("dialogue", "")).strip()
        if not dlg or amode not in ("h3_speak", "inner_vo"):
            continue
        if args.shots and s.get("shot") not in args.shots:
            continue
        params = resolve_minimax_params(cfg, s.get("speaker", ""), s.get("emotion", ""), s.get("shot", ""))
        tasks.append((s, params, params["tts_text"] or dlg))

    print(f"=== MiniMax speech-2.8-hd 批量配音任务：{len(tasks)} 句台词 ===")
    for s, p, dlg in tasks:
        print(f"  [PLAN] {s['shot']} ({s['audio_mode']}) | {s.get('speaker')}/{s.get('emotion')} "
              f"| emo={p['emotion']} spd={p['speed']} int={p['intensity']} | {dlg}")
    if args.dry_run:
        return

    # 模式 C 零重复 TTS：加载 Stage 1.5 预配音索引与全剧多音字表
    timing_map: dict[str, dict] = {}
    timing_p = wroot / "01b_voice_timing.json"
    if timing_p.is_file():
        for ln in json.loads(timing_p.read_text(encoding="utf-8")).get("lines", []):
            timing_map[ln["line_id"]] = ln
    pron_dict = None
    b_rel = cfg.get("series_bible", "series_bible.json")
    for cand in (wroot / b_rel, wroot.parent / b_rel):
        if cand.is_file():
            pron_dict = json.loads(cand.read_text(encoding="utf-8")).get("pronunciation_dict")
            break

    for idx, (s, p, dlg) in enumerate(tasks, 1):
        dst_p = out_dir / f"{s['shot']}.wav"
        vlid = str(s.get("voice_line_id", "") or "").strip()
        pre = timing_map.get(vlid) if vlid else None
        pre_wav = (wroot / pre["wav_path"]) if (pre and pre.get("wav_path")) else None
        if pre and pre_wav and pre_wav.is_file() and pre_wav.stat().st_size > 2000:
            dur = float(s.get("tts_dur") or pre["tts_dur"])
            s["tts_dur"] = round(dur, 2)
            s["scratch_audio"] = pre["wav_path"]
            print(f"  [REUSE-1.5 {idx:02d}/{len(tasks)}] {s['shot']} <- {vlid} ({pre['wav_path']}) | dur={dur:.2f}s (0 次 API 调用)", flush=True)
            rec_f = recommend_frames(dur, fps)
        elif args.resume and dst_p.exists() and dst_p.stat().st_size > 2000:
            dur = trim_silence(dst_p)
            print(f"  [SKIP {idx:02d}/{len(tasks)}] {s['shot']} | dur={dur:.2f}s (已有复用)", flush=True)
            rec_f = recommend_frames(dur, fps)
            s["tts_dur"] = round(dur, 2)
            s["scratch_audio"] = f"scratch_audio/{s['shot']}.wav"
        else:
            for attempt in range(1, 6):
                try:
                    synth_minimax(
                        dlg, dst_p,
                        voice_id=p["voice_id"],
                        timbre_weights=None if p["voice_id"] else p["timbre_weights"],
                        pitch=p["pitch"], emotion=p["emotion"], speed=p["speed"],
                        intensity=p["intensity"], voice_modify_timbre=p["timbre"],
                        model=p["model"], subtitle_enable=True, subtitle_type="word",
                        language_boost="Chinese", pronunciation_dict=pron_dict, sample_rate=44100,
                    )
                    break
                except Exception as e:
                    if "1002" in str(e) or "rate limit" in str(e).lower():
                        wait_s = 12 * attempt
                        print(f"  [RATE-LIMIT] {s['shot']} 等待 {wait_s}s 重试 ({attempt}/5)...", flush=True)
                        time.sleep(wait_s)
                    else:
                        raise
            dur = trim_silence(dst_p)
            time.sleep(args.interval)
            rec_f = recommend_frames(dur, fps)
            s["tts_dur"] = round(dur, 2)
            s["scratch_audio"] = f"scratch_audio/{s['shot']}.wav"
        if args.auto_frames and s.get("audio_mode") == "h3_speak" and rec_f > int(s.get("length_frames", 0)):
            s["length_frames"] = rec_f
            print(f"    [AUTO-FRAMES] {s['shot']} 已临时升档至 {rec_f}f（请同步更新 epXX_shots.json 防重编回滚）", flush=True)
        chars = len([c for c in dlg if '\u4e00' <= c <= '\u9fff'])
        print(f"  [DONE {idx:02d}/{len(tasks)}] {s['shot']} | dur={dur:.2f}s ({chars/max(0.1,dur):.2f}字/s) | 建议={rec_f}f | 当前={s.get('length_frames')}f", flush=True)
        args.config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        # 同步持久化到独立状态文件 epXX_state.json（保障非破坏性 SSOT 不丢音轨；不存在则自动创建）
        ep_tag = str(cfg.get("episode", "EP01")).lower().replace(".", "")
        st_path = wroot / (cfg.get("state_file") or f"{ep_tag}_state.json")
        st_cfg = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {"episode": cfg.get("episode", "EP01"), "shots": {}}
        st_shot = st_cfg.setdefault("shots", {}).setdefault(s["shot"], {})
        st_shot["tts_dur"] = s["tts_dur"]
        st_shot["scratch_audio"] = s["scratch_audio"]
        st_path.write_text(json.dumps(st_cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n[OK] MiniMax 批量试音完成并回写：{args.config}")


if __name__ == "__main__":
    main()
