import subprocess
from pathlib import Path

ROOT = Path(r"D:\WorkSpace\Video-Generation")
VID_DIR = ROOT / "outputs" / "planA_videos"
AUD_MASTER = ROOT / "outputs" / "planA_audio" / "十亿开凶匣_声音初剪_v4_终极悬念版.mp3"
WORK_DIR = ROOT / "outputs" / "planA_build" / "v1"
WORK_DIR.mkdir(parents=True, exist_ok=True)

FINAL_OUT = ROOT / "outputs" / "十亿开凶匣_EP01_1080x1920_60fps_v1.mp4"
FONT_ZH = r"C\:/Windows/Fonts/Noto Sans SC Medium (TrueType).otf"
FONT_EN = r"C\:/Windows/Fonts/bahnschrift.ttf"

# Exact durations locked to timeline_v2.json (total = 53.31s):
# (seg_name, src_mp4, ss, to, target_dur, foley_vol, extra_vf)
SEG_SPECS = [
    ("seg01_S01A", "S01A_v1_s142.mp4", 0.25, 3.18, 2.93, 0.00, "fade=t=in:st=0:d=0.25"),
    ("seg02_S01B", "S01B_v1_s242.mp4", 0.30, 3.01, 2.71, 0.00, ""),
    ("seg03_S02A", "S02A_v1_s342.mp4", 0.25, 4.64, 4.39, 0.00, ""),
    ("seg04_S02B", "S02B_v1_s442.mp4", 0.25, 4.64, 4.39, 0.00, ""),
    # S03: Keep full seal tear + lid flip + red miasma burst (0.30..4.24s sped 1.20x -> 3.28s)
    ("seg05_S03",  "S03_v1_s542.mp4",  0.30, 4.24, 3.28, 0.24, ""),
    # S04: Silence shock + glowing golden pupil
    ("seg06_S04",  "S04_v1_s642.mp4",  0.30, 2.70, 2.40, 0.00, ""),
    # S05: Explosion + glass shatter + villain thrown down (3-frame crimson-white impact flash in)
    ("seg07_S05",  "S05_v1_s742.mp4",  0.35, 4.75, 4.40, 0.22, "fade=t=in:st=0:d=0.07:color=0xFFE5D0"),
    # S06: Pull white-jade dragon hairpin -> lightning -> hair flow (0.30..5.02s sped 1.18x -> 4.00s)
    ("seg08_S06",  "S06_v1_s842.mp4",  0.30, 5.02, 4.00, 0.14, "fade=t=out:st=3.92:d=0.08:color=0xFFF3C4"),
    # S07: CLIMAX! Bagua golden array suppresses miasma (golden flash entry)
    ("seg09_S07",  "S07_v1_s942.mp4",  0.25, 4.85, 4.60, 0.22, "fade=t=in:st=0:d=0.08:color=0xFFF3C4"),
    # S08A + S08B: Villain kneeling & trembling close-up
    ("seg10_S08A", "S08A_v1_s1042.mp4", 0.35, 2.85, 2.50, 0.00, ""),
    ("seg11_S08B", "S08B_v1_s1142.mp4", 0.35, 2.84, 2.49, 0.00, ""),
    # S09: 10cm stiletto heels walking over auction chips with golden floor ripples
    ("seg12_S09",  "S09_v1_s1242.mp4", 0.30, 4.03, 3.73, 0.28, ""),
    # S10A: Slow-mo golden backlit Empress holding dragon hairpin (0.15..4.35s -> 5.20s)
    ("seg13_S10A", "S10_v1_s1342.mp4", 0.15, 4.35, 5.20, 0.00, ""),
    # S10B: Tight 1.16x punch-in on lethal gaze + golden slash ripping across frame -> flash to black!
    ("seg14_S10B", "S10_v1_s1342.mp4", 3.85, 5.88, 2.79, 0.20,
     "crop=iw/1.16:ih/1.16:(iw-iw/1.16)/2:(ih-ih/1.16)*0.22,scale=1080:1920:flags=lanczos,"
     "fade=t=out:st=2.66:d=0.13:color=0xFFF0B5"),
]


def run(cmd):
    subprocess.run(cmd, check=True)


def build_segments():
    base_grade = (
        "scale=1080:1920:flags=lanczos,"
        "unsharp=5:5:0.45:5:5:0.0,"
        "eq=saturation=1.03:contrast=1.05:brightness=0.005,"
        "fps=60,format=yuv420p"
    )
    seg_files = []
    for name, src_name, ss, to, target_dur, foley_vol, extra_vf in SEG_SPECS:
        out_mp4 = WORK_DIR / f"{name}.mp4"
        src_dur = to - ss
        pts_mult = target_dur / src_dur
        vf_parts = [f"setpts={pts_mult:.5f}*PTS", base_grade]
        if extra_vf:
            vf_parts.append(extra_vf)
        vf = ",".join(vf_parts)

        # Keep clean subtle native Foley ONLY on selected physical-action shots, else silent track
        if foley_vol > 0:
            atempo = max(0.5, min(2.0, src_dur / target_dur))
            af = (
                f"asetpts=PTS-STARTPTS,atempo={atempo:.5f},highpass=f=120,volume={foley_vol:.2f},"
                f"afade=t=in:st=0:d=0.06,afade=t=out:st={max(0, target_dur-0.08):.3f}:d=0.08,"
                "aresample=48000,aformat=channel_layouts=stereo"
            )
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{ss:.3f}", "-to", f"{to:.3f}", "-i", str(VID_DIR / src_name),
                "-vf", vf, "-af", af, "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "pcm_s16le", str(out_mp4)
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{ss:.3f}", "-to", f"{to:.3f}", "-i", str(VID_DIR / src_name),
                "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={target_dur:.3f}",
                "-map", "0:v:0", "-map", "1:a:0",
                "-vf", vf, "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "pcm_s16le", str(out_mp4)
            ]
        print(f"  Building {name} ({target_dur:.2f}s, speed={src_dur/target_dur:.2f}x, foley={foley_vol})...")
        run(cmd)
        seg_files.append(out_mp4)
    return seg_files


def build_title_card() -> Path:
    """3.50s 1080x1920 60fps dark-gold luxury episode cliffhanger title card."""
    title_mp4 = WORK_DIR / "seg15_TITLE.mp4"
    vf = (
        "drawbox=x=390:y=968:w=300:h=3:color=0xD4AF6A@0.92:t=fill,"
        f"drawtext=fontfile='{FONT_ZH}':text='十  亿  开  凶  匣':"
        "fontcolor=0xF7F1E5:fontsize=78:x=(w-text_w)/2:y=848,"
        f"drawtext=fontfile='{FONT_ZH}':text='EP.01  ·  血 印 之 始':"
        "fontcolor=0xD8B472:fontsize=34:x=(w-text_w)/2:y=1012,"
        f"drawtext=fontfile='{FONT_EN}':text='THE  FORBIDDEN  CASKET':"
        "fontcolor=0x8D96A5@0.85:fontsize=22:x=(w-text_w)/2:y=1086,"
        "fade=t=in:st=0.04:d=0.32,fade=t=out:st=2.85:d=0.65"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "color=c=0x050609:s=1080x1920:r=60:d=3.50",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=3.50",
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "pcm_s16le", "-shortest", str(title_mp4)
    ])
    return title_mp4


def write_ass_subtitles() -> Path:
    """Vertical 9:16 cinema subtitles positioned in safe lower zone (MarginV=245), zero shot-bleed."""
    ass_path = WORK_DIR / "subs_casket_v1.ass"
    ass = r"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Villain,Noto Sans SC Medium,44,&H00DCE2E8,&H000000FF,&H700A0D12,&H88000000,0,0,0,0,100,100,2.5,0,1,2.2,2.6,2,64,64,245,1
Style: Hero,Noto Sans SC Medium,48,&H00E8F4FA,&H000000FF,&H75140C08,&H90000000,1,0,0,0,100,100,3.2,0,1,2.4,3.0,2,64,64,245,1
Style: Punch,Noto Sans SC Medium,56,&H009CE0FF,&H000000FF,&H78100A05,&H98000000,1,0,0,0,100,100,5.0,0,1,2.8,3.4,2,64,64,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.35,0:00:02.88,Villain,,0,0,0,,{\fad(100,100)}十个亿！这只古匣我林少包了
Dialogue: 0,0:00:02.98,0:00:05.35,Villain,,0,0,0,,{\fad(100,120)}怎么，一个穷酸修复师，也想截胡？
Dialogue: 0,0:00:05.94,0:00:09.95,Hero,,0,0,0,,{\fad(120,120)}林少，匣里镇着的\N是江城百年前的怨煞
Dialogue: 0,0:00:10.08,0:00:14.10,Hero,,0,0,0,,{\fad(120,140)}钱，你可以花\N但封条一撕，神仙也救不了你
Dialogue: 0,0:00:14.62,0:00:17.30,Villain,,0,0,0,,{\fad(80,100)}呵，装神弄鬼吓唬谁呢？给我开！
Dialogue: 0,0:00:20.95,0:00:23.35,Villain,,0,0,0,,{\fad(60,100)}啊——！什么鬼东西！滚开！救命啊！
Dialogue: 0,0:00:33.55,0:00:35.60,Villain,,0,0,0,,{\fad(100,100)}大、大师饶命！
Dialogue: 0,0:00:35.60,0:00:37.75,Villain,,0,0,0,,{\fad(100,120)}十亿、二十亿我都给，求您收手！
Dialogue: 0,0:00:38.49,0:00:41.45,Hero,,0,0,0,,{\fad(120,140)}林家的臭钱，我一分，不要
Dialogue: 0,0:00:42.37,0:00:46.85,Hero,,0,0,0,,{\fad(140,140)}我要的，是你们林家十年前\N从谢家老宅偷走的——
Dialogue: 0,0:00:47.15,0:00:49.45,Punch,,0,0,0,,{\fad(80,180)}那半块血印。
"""
    ass_path.write_text(ass, encoding="utf-8")
    return ass_path


def main():
    print("1) Building 14 graded 1080x1920 60fps segments + title card...")
    segs = build_segments()
    segs.append(build_title_card())

    list_txt = WORK_DIR / "concat_list.txt"
    list_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in segs), encoding="utf-8")
    concat_mp4 = WORK_DIR / "concat_base.mp4"
    print("2) Concatenating video + Foley bus...")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-c", "copy", str(concat_mp4)])

    ass_path = write_ass_subtitles()
    ass_escaped = ass_path.as_posix().replace(":", r"\:")

    print("3) Burning vertical cinema subtitles & mastering final audio (-14 LUFS)...")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(concat_mp4),
        "-i", str(AUD_MASTER),
        "-filter_complex",
        f"[0:v]ass='{ass_escaped}'[vout];"
        "[0:a][1:a]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
        "loudnorm=I=-14:TP=-1.2:LRA=8[aout]",
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
        str(FINAL_OUT)
    ])

    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(FINAL_OUT)],
        text=True
    ).strip())
    print(f"\nDONE! Final vertical cut saved -> {FINAL_OUT}")
    print(f"Duration: {dur:.2f}s | Size: {FINAL_OUT.stat().st_size/1024/1024:.2f} MB")

    # Quick visual QC frames (subtitle + climax + title card)
    qc_dir = WORK_DIR / "qc"
    qc_dir.mkdir(exist_ok=True)
    for tag, t in [("sub_hero", 7.5), ("climax_bagua", 30.5), ("sub_punch", 48.0), ("title_card", 51.2)]:
        run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(FINAL_OUT), "-frames:v", "1", "-vf", "scale=360:-1", str(qc_dir / f"{tag}.jpg")])
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(qc_dir / "sub_hero.jpg"), "-i", str(qc_dir / "climax_bagua.jpg"),
        "-i", str(qc_dir / "sub_punch.jpg"), "-i", str(qc_dir / "title_card.jpg"),
        "-filter_complex", "[0:v][1:v][2:v][3:v]hstack=inputs=4[out]",
        "-map", "[out]", str(WORK_DIR / "final_qc_strip.jpg")
    ])
    print("QC strip saved ->", WORK_DIR / "final_qc_strip.jpg")


if __name__ == "__main__":
    main()
