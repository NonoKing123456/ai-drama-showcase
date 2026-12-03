#!/usr/bin/env python3
"""红果 AI 短剧 v8.4 Round 1 vs Round 2（同提示词不同 Seed）画面变化量零 Token 量化对比工具。
计算每镜 R1 与 R2 在 5 个时间点（0%/25%/50%/75%/94%）的：
1. 平均像素 L1 差异（MAD, 0–255）与中后段变化量（50%–94%）；
2. dHash 汉明距离（结构/姿态变化程度）；
3. 自动输出量化汇总报告（Markdown + JSON）及代表性高/中/低变化镜头的上下对比拼图（零大模型 Token）。
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_CANDS = [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]


def load_font(sz: int):
    for fp in FONT_CANDS:
        if Path(fp).exists():
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def probe_dur(mp4: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp4)],
        text=True,
    )
    return float(out.strip())


def sample_frames(mp4: Path, w: int = 180, h: int = 320) -> list[Image.Image]:
    dur = probe_dur(mp4)
    fracs = [0.02, 0.25, 0.50, 0.75, 0.94]
    imgs = []
    with tempfile.TemporaryDirectory() as td:
        for i, fr in enumerate(fracs):
            ts = max(0.0, min(max(0.0, dur - 0.05), dur * fr))
            fp = Path(td) / f"f{i}.jpg"
            subprocess.run([
                "ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(mp4),
                "-frames:v", "1", "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", str(fp),
            ], check=False)
            imgs.append(Image.open(fp).convert("RGB").copy() if fp.exists() else Image.new("RGB", (w, h), (20, 20, 20)))
    return imgs


def dhash(im: Image.Image) -> int:
    g = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(g.get_flattened_data()) if hasattr(g, "get_flattened_data") else list(g.getdata())
    bits = 0
    for r in range(8):
        row = px[r * 9:(r + 1) * 9]
        for c in range(8):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def find_latest(folder: Path, sid: str) -> Path | None:
    cands = sorted(folder.glob(f"{sid}_*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0] if cands else None


def make_pair_sheet(items: list[dict], r1_dir: Path, r2_dir: Path, out_jpg: Path) -> None:
    if not items:
        return
    w, h, bar = 180, 320, 32
    f = load_font(18)
    canvas = Image.new("RGB", (w * 5 + 24, len(items) * (h * 2 + bar + 16) + 12), (16, 18, 24))
    draw = ImageDraw.Draw(canvas)
    for idx, it in enumerate(items):
        sid = it["shot"]
        y = 12 + idx * (h * 2 + bar + 16)
        draw.rectangle([12, y, 12 + w * 5, y + bar], fill=(36, 44, 60))
        lbl = f"{sid} ({it['type']}/{it['audio_mode']}) | MAD={it['late_mad']} | dHash={it['late_dhash']} | {it['level']}"
        draw.text((20, y + 6), lbl, fill=(255, 224, 130), font=f)
        f1 = sample_frames(find_latest(r1_dir, sid), w, h)
        f2 = sample_frames(find_latest(r2_dir, sid), w, h)
        for k in range(5):
            canvas.paste(f1[k], (12 + k * w, y + bar))
            canvas.paste(f2[k], (12 + k * w, y + bar + h))
        draw.text((18, y + bar + 6), "R1", fill=(100, 255, 160), font=f)
        draw.text((18, y + bar + h + 6), "R2", fill=(255, 140, 100), font=f)
    canvas.save(out_jpg, quality=88)


def main() -> None:
    ap = argparse.ArgumentParser(description="Round 1 vs Round 2 同词不同 Seed 画面变化量对比工具")
    ap.add_argument("config", type=Path, help="storyboard_r2_control.json 路径")
    ap.add_argument("--r1-dir", type=Path, required=True)
    ap.add_argument("--r2-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in cfg.get("scenes", []):
        sid = s["shot"]
        p1, p2 = find_latest(args.r1_dir, sid), find_latest(args.r2_dir, sid)
        if not (p1 and p2):
            continue
        f1, f2 = sample_frames(p1, 144, 256), sample_frames(p2, 144, 256)
        mads = [float(np.abs(np.asarray(a, dtype=np.float32) - np.asarray(b, dtype=np.float32)).mean()) for a, b in zip(f1, f2)]
        dhs = [(dhash(a) ^ dhash(b)).bit_count() for a, b in zip(f1, f2)]
        late_mad = round(sum(mads[2:]) / 3.0, 2)
        late_dh = round(sum(dhs[2:]) / 3.0, 1)
        level = "大变化(构图/走位明显分叉)" if late_mad >= 22 or late_dh >= 14 else ("中变化(表情/动作/运镜微调)" if late_mad >= 10 or late_dh >= 7 else "小变化(高度稳定复现)")
        rows.append({"shot": sid, "type": s["type"], "audio_mode": s["audio_mode"], "late_mad": late_mad, "late_dhash": late_dh, "all_mad": [round(x, 1) for x in mads], "level": level})

    rows_sorted = sorted(rows, key=lambda x: x["late_mad"], reverse=True)
    big = sum(1 for r in rows if r["level"].startswith("大"))
    mid = sum(1 for r in rows if r["level"].startswith("中"))
    low = sum(1 for r in rows if r["level"].startswith("小"))
    avg_mad = round(sum(r["late_mad"] for r in rows) / max(1, len(rows)), 2)
    avg_dh = round(sum(r["late_dhash"] for r in rows) / max(1, len(rows)), 1)

    (args.out_dir / "r1_vs_r2_variance.json").write_text(json.dumps({"count": len(rows), "avg_late_mad": avg_mad, "avg_late_dhash": avg_dh, "big": big, "mid": mid, "low": low, "shots": rows_sorted}, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [
        f"# Round 1 vs Round 2 同提示词不同 Seed 画面变化量对比报告（共 {len(rows)} 镜）", "",
        f"- **平均后半段像素差异 (MAD)**：`{avg_mad}` | **平均结构差异 (dHash)**：`{avg_dh}/64`",
        f"- **变化分布**：大变化 `{big}` 镜（{big*100/max(1,len(rows)):.0f}%） / 中变化 `{mid}` 镜（{mid*100/max(1,len(rows)):.0f}%） / 小变化高稳定 `{low}` 镜（{low*100/max(1,len(rows)):.0f}%）", "",
        "| 镜号 | 类型 | 音频 | 后段MAD | 后段dHash | 变化分级 |", "| :--- | :--- | :--- | :---: | :---: | :--- |",
    ] + [f"| **{r['shot']}** | `{r['type']}` | `{r['audio_mode']}` | `{r['late_mad']}` | `{r['late_dhash']}` | {r['level']} |" for r in rows_sorted]
    (args.out_dir / "r1_vs_r2_variance.md").write_text("\n".join(md), encoding="utf-8")

    # 输出 Top-6 变化最大 + Top-4 变化最小对照拼图
    make_pair_sheet(rows_sorted[:6], args.r1_dir, args.r2_dir, args.out_dir / "compare_top_diff.jpg")
    make_pair_sheet(rows_sorted[-4:], args.r1_dir, args.r2_dir, args.out_dir / "compare_most_stable.jpg")
    print(f"[OK] R1 vs R2 对比完成 ({len(rows)} 镜): 大变化={big}, 中变化={mid}, 小变化={low}, avg_MAD={avg_mad}, avg_dHash={avg_dh}")


if __name__ == "__main__":
    main()
