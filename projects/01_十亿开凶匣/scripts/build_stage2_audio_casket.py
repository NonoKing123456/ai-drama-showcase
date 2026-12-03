import subprocess
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\WorkSpace\Video-Generation")
USE_INDEXTTS = "--indextts" in sys.argv
VO_DIR = ROOT / "outputs" / ("planA_audio_indextts" if USE_INDEXTTS else "planA_audio")
OUT_ROOT = ROOT / "outputs" / "planA_audio"
SFX_T = ROOT / "assets" / "audio" / "01_转场与重音_SFX_Transitions"
SFX_X = ROOT / "assets" / "audio" / "02_刀剑与法术_SFX_Xianxia"
AMB_D = ROOT / "assets" / "audio" / "03_环境底噪_Ambience"
BGM_D = ROOT / "assets" / "audio" / "04_常用配乐_BGM"
TMP = OUT_ROOT / ("mix_tmp_v2" if USE_INDEXTTS else "mix_tmp")
TMP.mkdir(parents=True, exist_ok=True)

OUT_MP3 = OUT_ROOT / ("十亿开凶匣_声音初剪_v2_高情感.mp3" if USE_INDEXTTS else "十亿开凶匣_声音初剪_v1.mp3")
TIMELINE_JSON = OUT_ROOT / ("timeline_v2.json" if USE_INDEXTTS else "timeline_v1.json")


def run(cmd):
    subprocess.run(cmd, check=True)


def probe(p: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(p)
    ], text=True)
    return float(out.strip())


def prep_vo():
    """Tighten pacing naturally, add subtle auction-hall early reflection & crisp vocal EQ."""
    # (name, tempo, vol, is_heroine)
    if USE_INDEXTTS:
        specs = [
            ("VO_V1", 1.03, 1.55, False),
            ("VO_H1", 1.02, 1.65, True),
            ("VO_V2", 1.04, 1.62, False),
            ("VO_V3", 1.00, 1.72, False),
            ("VO_V4", 1.03, 1.62, False),
            ("VO_H2", 1.00, 1.68, True),
            ("VO_H3", 1.00, 1.68, True),
        ]
    else:
        specs = [
            ("VO_V1", 1.13, 1.48, False),
            ("VO_H1", 1.11, 1.58, True),
            ("VO_V2", 1.13, 1.52, False),
            ("VO_V3", 1.04, 1.60, False),
            ("VO_V4", 1.14, 1.52, False),
            ("VO_H2", 1.06, 1.62, True),
            ("VO_H3", 1.07, 1.62, True),
        ]
    durs = {}
    for name, tempo, vol, is_hero in specs:
        src = VO_DIR / f"{name}_trim.wav"
        dst = TMP / f"{name}_proc.wav"
        eq = "highpass=f=95,equalizer=f=3200:t=q:w=1.2:g=2.5" if is_hero else "highpass=f=80,equalizer=f=240:t=q:w=1.2:g=1.6,equalizer=f=2800:t=q:w=1.2:g=2.0"
        af = (
            f"atempo={tempo},"
            f"{eq},"
            "acompressor=threshold=-18dB:ratio=3:attack=5:release=60,"
            "aecho=0.88:0.86:24|48:0.11|0.06,"
            f"volume={vol},aresample=48000,aformat=channel_layouts=stereo"
        )
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", af, str(dst)])
        durs[name] = round(probe(dst), 3)
        print(f"  VO {name}: {durs[name]:.2f}s")
    return durs


def main():
    print("1) Processing 7 VO clips...")
    d = prep_vo()

    # Compute exact, breath-friendly shot timestamps directly from real VO durations!
    # S01A+S01B: covers VO_V1 cleanly with 0.35s intro + 0.35s breath
    t0 = 0.0
    v1_start = 0.35
    s01_end = round(v1_start + d["VO_V1"] + 0.35, 2)
    s01_mid = round(s01_end * 0.52, 2)

    # S02A+S02B: covers VO_H1 cleanly
    h1_start = round(s01_end + 0.30, 2)
    s02_end = round(h1_start + d["VO_H1"] + 0.35, 2)
    s02_mid = round(s01_end + (s02_end - s01_end) * 0.50, 2)

    # S03: Villain tears seal & opens casket (VO_V2 + 0.45s tear impact)
    v2_start = round(s02_end + 0.20, 2)
    s03_end = round(v2_start + d["VO_V2"] + 0.45, 2)

    # S04: TOTAL SILENCE SHOCK + Heartbeat (2.4s)
    s04_start = s03_end
    s04_end = round(s04_start + 2.40, 2)

    # S05: Casket explodes, villain thrown down screaming (4.4s)
    s05_start = s04_end
    v3_start = round(s05_start + 0.85, 2)
    s05_end = round(max(s05_start + 4.40, v3_start + d["VO_V3"] + 0.45), 2)

    # S06: Heroine draws white-jade dragon hairpin + hair flows + 2s Riser (4.0s)
    s06_start = s05_end
    s06_end = round(s06_start + 4.00, 2)

    # S07: CLIMAX! Bagua golden array slams miasma back into casket + War Drums! (4.6s)
    s07_start = s06_end
    s07_end = round(s07_start + 4.60, 2)

    # S08: Villain kneels trembling & begs with 2 billion (VO_V4)
    s08_start = s07_end
    v4_start = round(s08_start + 0.45, 2)
    s08_end = round(v4_start + d["VO_V4"] + 0.40, 2)

    # S09: 10cm stiletto heels walk over auction chips to his knees (VO_H2)
    s09_start = s08_end
    h2_start = round(s09_start + 0.40, 2)
    s09_end = round(max(s09_start + 3.40, h2_start + d["VO_H2"] + 0.45), 2)

    # S10A + S10B: Heroine final golden-backlit gaze + 0.46s suspense pause + lethal "那半块，血印！" + sword slash cut to black
    s10_start = s09_end
    h3_start = round(s10_start + 0.55, 2)
    s10_mid = round(h3_start + 4.65, 2)  # exact moment of suspense pause right before "那半块，血印！"
    s10_end = round(h3_start + d["VO_H3"] + 0.85, 2)

    # Title Card (3.5s)
    title_start = s10_end
    total_dur = round(title_start + 3.50, 2)

    shots = [
        {"shot": "S01A", "start": t0, "end": s01_mid, "dur": round(s01_mid - t0, 2), "desc": "全景拍卖厅+凶匣+女主立右侧"},
        {"shot": "S01B", "start": s01_mid, "end": s01_end, "dur": round(s01_end - s01_mid, 2), "desc": "正反打切林少中近景狂妄挑衅"},
        {"shot": "S02A", "start": s01_end, "end": s02_mid, "dur": round(s02_mid - s01_end, 2), "desc": "切女主胸上近景清冷警告"},
        {"shot": "S02B", "start": s02_mid, "end": s02_end, "dur": round(s02_end - s02_mid, 2), "desc": "凶匣古符特写+女主冷眸警示"},
        {"shot": "S03",  "start": s02_end, "end": s03_end, "dur": round(s03_end - s02_end, 2), "desc": "林少金表手撕封条猛开凶匣"},
        {"shot": "S04",  "start": s04_start, "end": s04_end, "dur": round(s04_end - s04_start, 2), "desc": "【静音神技】黑雾擦脸+熔金瞳孔特写"},
        {"shot": "S05",  "start": s05_start, "end": s05_end, "dur": round(s05_end - s05_start, 2), "desc": "凶煞爆发玻璃裂+林少掀翻惨叫"},
        {"shot": "S06",  "start": s06_start, "end": s06_end, "dur": round(s06_end - s06_start, 2), "desc": "女主拔白玉雕龙簪+长发狂舞蓄力"},
        {"shot": "S07",  "start": s07_start, "end": s07_end, "dur": round(s07_end - s07_start, 2), "desc": "【高潮】全身仰拍八卦金印镇压凶煞"},
        {"shot": "S08",  "start": s08_start, "end": s08_end, "dur": round(s08_end - s08_start, 2), "desc": "林少跪地瞳孔地震砸二十亿求饶"},
        {"shot": "S09",  "start": s09_start, "end": s09_end, "dur": round(s09_end - s09_start, 2), "desc": "膝下局部特写10cm细高跟逼近"},
        {"shot": "S10A", "start": s10_start, "end": s10_mid, "dur": round(s10_mid - s10_start, 2), "desc": "战鼓骤停下潜！女主逆光冷艳逼问十年前旧账"},
        {"shot": "S10B", "start": s10_mid, "end": s10_end, "dur": round(s10_end - s10_mid, 2), "desc": "推近景寒芒+砸出「那半块，血印！」+金光劈黑屏"},
        {"shot": "TITLE","start": title_start, "end": total_dur, "dur": 3.50, "desc": "剧集断章落版：十亿开凶匣·EP.01"},
    ]

    vo_events = [
        ("VO_V1", v1_start), ("VO_H1", h1_start), ("VO_V2", v2_start),
        ("VO_V3", v3_start), ("VO_V4", v4_start), ("VO_H2", h2_start), ("VO_H3", h3_start)
    ]

    print(f"2) Computed total duration = {total_dur:.2f}s across 12 shots + title.")

    # Build VO bus
    vo_bus = TMP / "vo_bus.wav"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_dur}"]
    fparts = []
    labels = ["[0:a]"]
    for idx, (name, st) in enumerate(vo_events, start=1):
        cmd += ["-i", str(TMP / f"{name}_proc.wav")]
        ms = int(round(st * 1000))
        fparts.append(f"[{idx}:a]adelay={ms}|{ms}[v{idx}]")
        labels.append(f"[v{idx}]")
    fparts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0[out]")
    run(cmd + ["-filter_complex", ";".join(fparts), "-map", "[out]", str(vo_bus)])

    # Build BGM track:
    # Phase 1: BGM_06_悬疑暗流涌动 from 0 to s04_start (hard-cut at silence shock!)
    # Phase 2: BGM_01_高燃战鼓爆发 from s07_start to s10_start (DROPS DEAD at S10A into suspense abyss!)
    # Phase 3: Eerie dark low drone (dark_terror_ambience) during S10A-S10B to amplify cliffhanger power!
    bgm_raw = TMP / "bgm_raw.wav"
    p1_dur = round(s04_start - 0.15, 3)
    p2_dur = round(s10_start - s07_start + 0.15, 3)
    p2_ms = int(round(s07_start * 1000))
    p3_dur = round(total_dur - s10_start, 3)
    p3_ms = int(round(s10_start * 1000))
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_dur}",
        "-i", str(BGM_D / "BGM_06_悬疑暗流涌动_Echoes.mp3"),
        "-i", str(BGM_D / "BGM_01_高燃战鼓爆发_Epical_Drums_01.mp3"),
        "-i", str(AMB_D / "dark_terror_ambience_压抑诡秘低频氛围.mp3"),
        "-filter_complex",
        f"[1:a]atrim=8:{8+p1_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.4,afade=t=out:st={max(0,p1_dur-0.18):.3f}:d=0.18,volume=0.48,aresample=48000,aformat=channel_layouts=stereo[b1];"
        f"[2:a]atrim=0:{p2_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.06,afade=t=out:st={max(0,p2_dur-0.38):.3f}:d=0.38,volume=0.62,adelay={p2_ms}|{p2_ms},aresample=48000,aformat=channel_layouts=stereo[b2];"
        f"[3:a]atrim=5:{5+p3_dur:.3f},asetpts=PTS-STARTPTS,lowpass=f=420,afade=t=in:st=0:d=0.35,afade=t=out:st={max(0,p3_dur-1.8):.3f}:d=1.8,volume=0.42,adelay={p3_ms}|{p3_ms},aresample=48000,aformat=channel_layouts=stereo[b3];"
        "[0:a][b1][b2][b3]amix=inputs=4:duration=first:dropout_transition=0:normalize=0[out]",
        "-map", "[out]", str(bgm_raw)
    ])

    # Smooth sidechain ducking of BGM driven by VO bus!
    bgm_ducked = TMP / "bgm_ducked.wav"
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(bgm_raw), "-i", str(vo_bus),
        "-filter_complex",
        "[0:a][1:a]sidechaincompress=threshold=0.018:ratio=4.5:attack=35:release=340:makeup=1.0[out]",
        "-map", "[out]", str(bgm_ducked)
    ])

    # Build Ambience track (rain_thunder_storm looped, muted during S04 silence shock!)
    amb_wav = TMP / "amb_bus.wav"
    amb_p2_dur = round(total_dur - s05_start, 3)
    amb_p2_ms = int(round(s05_start * 1000))
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_dur}",
        "-stream_loop", "-1", "-i", str(AMB_D / "rain_thunder_storm_暴雨雷鸣底噪.mp3"),
        "-filter_complex",
        f"[1:a]asplit=2[r1][r2];"
        f"[r1]atrim=0:{p1_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.5,afade=t=out:st={max(0,p1_dur-0.12):.3f}:d=0.12,volume=0.16,aresample=48000,aformat=channel_layouts=stereo[a1];"
        f"[r2]atrim=2:{2+amb_p2_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.25,afade=t=out:st={max(0,amb_p2_dur-1.8):.3f}:d=1.8,volume=0.14,adelay={amb_p2_ms}|{amb_p2_ms},aresample=48000,aformat=channel_layouts=stereo[a2];"
        "[0:a][a1][a2]amix=inputs=3:duration=first:dropout_transition=0:normalize=0[out]",
        "-map", "[out]", str(amb_wav)
    ])

    # Build SFX bus with precision hits!
    sfx_events = [
        (SFX_T / "whoosh_fast_快切扫风转场.mp3",                  s03_end - 1.35, 0.72, 1.3),
        (SFX_T / "reverse_whoosh_long_长倒吸气卡静音.wav",          s04_start - 1.25, 0.85, 1.36),
        (SFX_T / "heartbeat_suspense_静音段压迫心跳.mp3",           s04_start + 0.08, 1.05, 2.25),
        (SFX_X / "explosion_epic_大招爆破轰鸣.mp3",                 s05_start - 0.05, 0.88, 3.8),
        (SFX_X / "thunder_crack_massive_天劫惊雷炸响.wav",          s05_start + 0.10, 0.55, 4.2),
        (SFX_X / "metal_hit_massive_重剑金鸣回响.wav",              s06_start + 0.55, 0.70, 3.0),
        (SFX_T / "riser_2s_strong_觉醒前强蓄力.wav",                s07_start - 2.15, 0.88, 2.18),
        (SFX_X / "magic_materialise_法阵凝聚成形.wav",              s07_start - 0.05, 0.90, 1.25),
        (SFX_X / "ground_rumble_大地剧震低鸣.wav",                  s07_start + 0.05, 0.65, 4.2),
        (SFX_T / "drum_massive_震撼巨鼓单敲_反派震惊.wav",           s08_start - 0.02, 0.88, 3.0),
        (SFX_X / "magic_sparkle_whoosh_仙法流光拂过.mp3",           s09_start + 0.05, 0.42, 2.8),
        # S10A: Deep sub-drop cuts drums dead into chilling suspense!
        (SFX_T / "sub_drop_long_深渊感低频下潜.wav",                s10_start - 0.05, 0.92, 3.6),
        # S10A->S10B pause: Sharp 1.2s riser builds tension right into "那半块，血印！"
        (SFX_T / "riser_1s_strong_短促蓄力上升.wav",                s10_mid - 1.10,   0.78, 1.20),
        # Exact landing on "血印！" -> massive cinema drum slam + sword slash cut to black!
        (SFX_T / "drum_massive_震撼巨鼓单敲_反派震惊.wav",           h3_start + d["VO_H3"] - 0.50, 0.95, 3.2),
        (SFX_X / "sword_slash_swoosh_剑气挥斩破空.mp3",             title_start - 0.55, 0.95, 1.8),
        (SFX_T / "boom_drop_结局黑屏低音炮.wav",                    title_start - 0.02, 0.90, 3.4),
    ]
    sfx_bus = TMP / "sfx_bus.wav"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={total_dur}"]
    fparts = []
    labels = ["[0:a]"]
    for idx, (path, st, vol, maxd) in enumerate(sfx_events, start=1):
        cmd += ["-i", str(path)]
        ms = max(0, int(round(st * 1000)))
        fparts.append(
            f"[{idx}:a]atrim=0:{maxd:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=out:st={max(0, maxd - 0.18):.3f}:d=0.18,"
            f"volume={vol},aresample=48000,aformat=channel_layouts=stereo,"
            f"adelay={ms}|{ms}[s{idx}]"
        )
        labels.append(f"[s{idx}]")
    fparts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0[out]")
    run(cmd + ["-filter_complex", ";".join(fparts), "-map", "[out]", str(sfx_bus)])

    # Final Master Mix -> -14 LUFS EBU R128 MP3
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(vo_bus),
        "-i", str(bgm_ducked),
        "-i", str(amb_wav),
        "-i", str(sfx_bus),
        "-filter_complex",
        "[0:a][1:a][2:a][3:a]amix=inputs=4:duration=first:dropout_transition=0:normalize=0,"
        "loudnorm=I=-14:TP=-1.2:LRA=8[out]",
        "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "320k", str(OUT_MP3)
    ])

    TIMELINE_JSON.write_text(json.dumps({
        "total_duration": total_dur,
        "vo_events": [{"name": n, "start": st, "dur": d[n]} for n, st in vo_events],
        "shots": shots,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"SUCCESS! Rough audio cut saved -> {OUT_MP3} ({probe(OUT_MP3):.2f}s)")
    for s in shots:
        print(f"  {s['shot']:5s} | {s['start']:5.2f}s - {s['end']:5.2f}s ({s['dur']:4.2f}s) | {s['desc']}")


if __name__ == "__main__":
    main()
