#!/usr/bin/env python3
"""
shared_scripts/retime_align.py
通用参考视频对拍剪辑 + 光流重定时 + GPU AI 超分工具（无需达芬奇）

适用场景：H3 舞蹈换人、动作复刻、多段参考视频拼接对拍与高清化交付。
核心策略：
  1. inspect：自动检测原片黑边裁剪区与切镜点，输出高密抽帧联系表 + align_plan.json 模板。
  2. render ：按 JSON 锚点分段重定时（1.0x 原速段无损透传原帧，变速段 DIS 双向光流补帧），
              默认直接提取原片原生音轨锁死节奏，可选内置 GPU AI 超分与并排对照视频。
  3. upscale：对任意成片独立做 GPU AI 超分（支持 spandrel 加载 Real-ESRGAN / Compact / UltraSharp 等，
              自动分块防爆显存，支持单帧 A/B 放大质检）。

示例：
  python shared_scripts/retime_align.py inspect --ref ref.mp4 --gens A.mp4 B.mp4 --out-dir ./inspect
  ComfyUI/.venv/Scripts/python.exe shared_scripts/retime_align.py render --plan align_plan.json
  ComfyUI/.venv/Scripts/python.exe shared_scripts/retime_align.py upscale --input v7.mp4 --output v7_2k.mp4 --model ComfyUI/models/upscale_models/realesr-general-x4v3.pth --size 2560x1440
"""

import argparse
import json
import os
import subprocess
import sys
import time
import cv2
import numpy as np


# ---------------------------------------------------------------------------
# 1. 基础视频读写与黑边/切镜检测
# ---------------------------------------------------------------------------

def detect_active_crop(video_path, sample_frames=5, threshold=10):
    """自动检测竖屏录屏/黑边视频中的有效画面框 [x0, y0, x1, y1]。"""
    cap = cv2.VideoCapture(video_path)
    total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    acc = np.zeros((h, w), dtype=np.float32)
    idxs = np.linspace(0, min(total - 1, 200), sample_frames, dtype=int)
    cnt = 0
    for idx in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, im = cap.read()
        if ok:
            acc += cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
            cnt += 1
    cap.release()
    if cnt == 0:
        return [0, 0, w, h]
    mean_g = acc / cnt
    ys = np.where(mean_g.mean(axis=1) > threshold)[0]
    xs = np.where(mean_g.mean(axis=0) > threshold)[0]
    if len(ys) < 16 or len(xs) < 16:
        return [0, 0, w, h]
    return [int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1]


def detect_cuts(video_path, crop, max_sec=30.0, diff_thresh=22.0, min_gap_sec=1.0):
    """按有效画面帧间差异自动检测原片切镜时间戳（秒）。"""
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    max_f = int(max_sec * fps)
    x0, y0, x1, y1 = crop
    prev = None
    cuts = []
    last_t = -min_gap_sec
    for f in range(max_f):
        ok, im = cap.read()
        if not ok:
            break
        g = cv2.resize(cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), (64, 36)).astype(np.float32)
        if prev is not None:
            d = float(np.mean(np.abs(g - prev)))
            t = f / fps
            if d >= diff_thresh and (t - last_t) >= min_gap_sec:
                cuts.append({"frame": f, "time": round(t, 3), "diff": round(d, 1)})
                last_t = t
        prev = g
    cap.release()
    return cuts


def load_frames(path):
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        frames.append(im)
    cap.release()
    return frames


def save_contact_sheet(frames, out_path, fps=24.0, step=6, cols=4, tw=320, th=180, label="f"):
    tiles = []
    for idx in range(0, len(frames), step):
        im = cv2.resize(frames[idx], (tw, th), interpolation=cv2.INTER_AREA)
        cv2.putText(im, f"{label}={idx} ({idx/fps:.2f}s)", (6, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
        tiles.append(im)
    if not tiles:
        return
    rows = (len(tiles) + cols - 1) // cols
    while len(tiles) < rows * cols:
        tiles.append(np.zeros((th, tw, 3), dtype=np.uint8))
    grid = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows)])
    cv2.imwrite(out_path, grid, [cv2.IMWRITE_JPEG_QUALITY, 86])


# ---------------------------------------------------------------------------
# 2. 锚点曲线 + OpenCV DIS 双向光流重定时
# ---------------------------------------------------------------------------

def build_curve(anchors, n_out, smooth_corners=True):
    """分段线性 + 极轻拐点平滑：1.0x 原速段斜率保持 1.000，非 1.0x 拐点无生硬折角。"""
    xs = np.array([a[0] for a in anchors], dtype=np.float64)
    ys = np.array([a[1] for a in anchors], dtype=np.float64)
    t = np.arange(n_out, dtype=np.float64)
    y = np.interp(t, xs, ys)
    if smooth_corners and n_out >= 5:
        k = np.array([0.1, 0.2, 0.4, 0.2, 0.1], dtype=np.float64)
        y = np.convolve(np.pad(y, 2, mode="edge"), k, mode="valid")
        y[0] = ys[0]
        y[-1] = ys[-1]
    return np.maximum.accumulate(y)


def interp_frame_dis(f0, f1, alpha, dis, flow_cache, key):
    """使用 OpenCV DIS 双向光流合成亚帧；接近整数帧时透传原帧保证绝对锐度。"""
    if alpha <= 0.04:
        return f0
    if alpha >= 0.96:
        return f1
    if key not in flow_cache:
        g0 = cv2.cvtColor(f0, cv2.COLOR_BGR2GRAY)
        g1 = cv2.cvtColor(f1, cv2.COLOR_BGR2GRAY)
        flow_cache[key] = (dis.calc(g0, g1, None), dis.calc(g1, g0, None))
    flow_01, flow_10 = flow_cache[key]
    h, w = f0.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    w0 = cv2.remap(f0, gx - alpha * flow_01[:, :, 0], gy - alpha * flow_01[:, :, 1],
                   cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    w1 = cv2.remap(f1, gx - (1.0 - alpha) * flow_10[:, :, 0], gy - (1.0 - alpha) * flow_10[:, :, 1],
                   cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return cv2.addWeighted(w0, 1.0 - alpha, w1, alpha, 0.0)


def retime_segment(frames, anchors, n_out, name="seg"):
    curve = build_curve(anchors, n_out)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    flow_cache = {}
    out = []
    n_src = len(frames)
    n_native = 0
    for t in curve:
        t = float(np.clip(t, 0.0, n_src - 1.0001))
        i0 = int(np.floor(t))
        i1 = min(n_src - 1, i0 + 1)
        alpha = t - i0
        if alpha <= 0.04 or alpha >= 0.96 or i0 == i1:
            out.append(frames[i0 if alpha < 0.5 else i1])
            n_native += 1
        else:
            out.append(interp_frame_dis(frames[i0], frames[i1], alpha, dis, flow_cache, i0))
    sp = np.diff(curve) if len(curve) > 1 else np.array([1.0])
    print(f"[{name}] {len(out)}f | 原帧透传 {n_native}/{len(out)} ({n_native/len(out)*100:.1f}%) | 速度 {sp.min():.2f}x~{sp.max():.2f}x")
    return out


# ---------------------------------------------------------------------------
# 3. GPU AI 超分器（基于 spandrel + CUDA FP16 分块防爆显存）
# ---------------------------------------------------------------------------

class SpandrelUpscaler:
    def __init__(self, model_path, tile_size=640, tile_pad=24, fp16=True):
        import torch
        from spandrel import ModelLoader
        self.torch = torch
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.fp16 = fp16 and self.device.type == "cuda"
        self.tile_size = tile_size
        self.tile_pad = tile_pad
        desc = ModelLoader().load_from_file(model_path)
        self.scale = desc.scale
        self.model = desc.model.eval().to(self.device)
        if self.fp16:
            self.model = self.model.half()
        print(f"[Upscaler] {os.path.basename(model_path)} | scale={self.scale}x | device={self.device} | fp16={self.fp16}")

    def _infer(self, rgb_u8):
        torch = self.torch
        t = torch.from_numpy(rgb_u8).permute(2, 0, 1).unsqueeze(0).float().div_(255.0)
        t = t.to(self.device, non_blocking=True)
        if self.fp16:
            t = t.half()
        with torch.inference_mode():
            out = self.model(t).clamp_(0, 1).float().squeeze(0).permute(1, 2, 0).mul_(255.0).round_().byte()
        return out.cpu().numpy()

    def upscale_bgr(self, bgr_u8, target_wh=None):
        rgb = cv2.cvtColor(bgr_u8, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        s = self.scale
        if self.tile_size <= 0 or (h <= self.tile_size and w <= self.tile_size):
            up_rgb = self._infer(rgb)
        else:
            up_rgb = np.zeros((h * s, w * s, 3), dtype=np.uint8)
            ts, pad = self.tile_size, self.tile_pad
            for y in range(0, h, ts):
                for x in range(0, w, ts):
                    y0, y1 = max(0, y - pad), min(h, y + ts + pad)
                    x0, x1 = max(0, x - pad), min(w, x + ts + pad)
                    patch_up = self._infer(rgb[y0:y1, x0:x1])
                    oy0, oy1 = y, min(h, y + ts)
                    ox0, ox1 = x, min(w, x + ts)
                    py0, px0 = (oy0 - y0) * s, (ox0 - x0) * s
                    py1, px1 = py0 + (oy1 - oy0) * s, px0 + (ox1 - ox0) * s
                    up_rgb[oy0 * s:oy1 * s, ox0 * s:ox1 * s] = patch_up[py0:py1, px0:px1]
        up_bgr = cv2.cvtColor(up_rgb, cv2.COLOR_RGB2BGR)
        if target_wh and (up_bgr.shape[1] != target_wh[0] or up_bgr.shape[0] != target_wh[1]):
            interp = cv2.INTER_AREA if target_wh[0] < up_bgr.shape[1] else cv2.INTER_LANCZOS4
            up_bgr = cv2.resize(up_bgr, target_wh, interpolation=interp)
        return up_bgr


# ---------------------------------------------------------------------------
# 4. FFmpeg 编码与音频封装
# ---------------------------------------------------------------------------

def parse_size(s):
    w, h = s.lower().split("x")
    return int(w), int(h)


def encode_mp4(frames, out_mp4, fps, audio_src=None, audio_start=0.0, crf=15, fade_out=0.08):
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    h, w = frames[0].shape[:2]
    dur = len(frames) / fps
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
    ]
    if audio_src:
        if audio_start > 0:
            cmd += ["-ss", f"{audio_start:.6f}"]
        if fade_out > 0:
            cmd += ["-i", audio_src, "-map", "0:v:0", "-map", "1:a:0", "-t", f"{dur:.6f}",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-af", f"afade=t=out:st={max(0.0, dur - fade_out):.3f}:d={fade_out:.3f}"]
        else:
            cmd += ["-i", audio_src, "-map", "0:v:0", "-map", "1:a:0", "-t", f"{dur:.6f}",
                    "-c:a", "copy"]
    else:
        cmd += ["-map", "0:v:0", "-an"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for im in frames:
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed encoding {out_mp4}")
    print(f"[Saved] {out_mp4} ({w}x{h}, {len(frames)}f = {dur:.3f}s)")


# ---------------------------------------------------------------------------
# 5. CLI 子命令：inspect / render / upscale
# ---------------------------------------------------------------------------

def cmd_inspect(args):
    os.makedirs(args.out_dir, exist_ok=True)
    crop = detect_active_crop(args.ref)
    cuts = detect_cuts(args.ref, crop, max_sec=args.max_sec)
    print(f"[Inspect] ref crop={crop} | detected cuts={cuts}")

    cap = cv2.VideoCapture(args.ref)
    fps_ref = cap.get(cv2.CAP_PROP_FPS) or 24.0
    x0, y0, x1, y1 = crop
    ref_24 = []
    n_ref_out = int(round(min(args.max_sec, (cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps_ref)) * args.fps))
    need = {int(round((i / args.fps) * fps_ref)) for i in range(n_ref_out)}
    max_r = max(need) if need else 0
    rmap, idx = {}, 0
    while idx <= max_r:
        ok, im = cap.read()
        if not ok:
            break
        if idx in need:
            rmap[idx] = im[y0:y1, x0:x1]
        idx += 1
    cap.release()
    for i in range(n_ref_out):
        ri = int(round((i / args.fps) * fps_ref))
        if ri in rmap:
            ref_24.append(rmap[ri])
    save_contact_sheet(ref_24, os.path.join(args.out_dir, "ref_dense.jpg"), fps=args.fps, step=args.step, label="R")

    segs = []
    cut_frames = [0] + [int(round(c["time"] * args.fps)) for c in cuts]
    for si, gpath in enumerate(args.gens):
        gf = load_frames(gpath)
        save_contact_sheet(gf, os.path.join(args.out_dir, f"gen_{si}_dense.jpg"), fps=args.fps, step=args.step, label=f"G{si}")
        seg_n = (cut_frames[si + 1] - cut_frames[si]) if (si + 1) < len(cut_frames) else len(gf)
        segs.append({
            "name": f"seg_{si}",
            "gen_video": os.path.abspath(gpath),
            "orig_frames": int(seg_n),
            "anchors": [[0, 0.0], [max(1, int(seg_n) - 1), float(max(1, len(gf) - 1))]],
        })

    plan = {
        "ref_video": os.path.abspath(args.ref),
        "ref_crop": crop,
        "ref_start_sec": 0.0,
        "fps": args.fps,
        "out_size": "1920x1080",
        "crf": 15,
        "audio_source": "ref",
        "upscale_model": "",
        "out_final": os.path.abspath(os.path.join(args.out_dir, "aligned_final.mp4")),
        "out_compare": os.path.abspath(os.path.join(args.out_dir, "aligned_compare.mp4")),
        "segments": segs,
    }
    plan_path = os.path.join(args.out_dir, "align_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    print(f"[Inspect] contact sheets + template written to {plan_path}")


def cmd_render(args):
    with open(args.plan, "r", encoding="utf-8") as f:
        plan = json.load(f)
    fps = float(args.fps or plan.get("fps", 24))
    out_w, out_h = parse_size(args.size or plan.get("out_size", "1920x1080"))
    crf = int(args.crf if args.crf is not None else plan.get("crf", 15))
    model_path = args.upscale_model if args.upscale_model is not None else plan.get("upscale_model", "")
    upscaler = SpandrelUpscaler(model_path, tile_size=args.tile) if model_path else None

    all_frames = []
    for seg in plan["segments"]:
        src_frames = load_frames(seg["gen_video"])
        retimed = retime_segment(src_frames, seg["anchors"], int(seg["orig_frames"]), seg.get("name", "seg"))
        if upscaler:
            t0 = time.time()
            up_list = []
            for k, im in enumerate(retimed):
                up_list.append(upscaler.upscale_bgr(im, (out_w, out_h)))
                if (k + 1) % 50 == 0 or (k + 1) == len(retimed):
                    print(f"  [{seg.get('name','seg')}] AI upscale {k+1}/{len(retimed)} ({time.time()-t0:.1f}s)")
            all_frames.extend(up_list)
        else:
            for im in retimed:
                if im.shape[1] != out_w or im.shape[0] != out_h:
                    im = cv2.resize(im, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)
                all_frames.append(im)

    audio_src = plan["ref_video"] if plan.get("audio_source", "ref") == "ref" else plan.get("audio_source")
    audio_start = float(plan.get("ref_start_sec", 0.0)) if plan.get("audio_source", "ref") == "ref" else float(plan.get("audio_start_sec", 0.0))
    out_final = args.out_final or plan["out_final"]
    encode_mp4(all_frames, out_final, fps, audio_src=audio_src, audio_start=audio_start, crf=crf)

    out_cmp = args.out_compare if args.out_compare is not None else plan.get("out_compare", "")
    if out_cmp and plan.get("ref_video"):
        cap = cv2.VideoCapture(plan["ref_video"])
        fps_ref = cap.get(cv2.CAP_PROP_FPS) or fps
        x0, y0, x1, y1 = plan.get("ref_crop") or detect_active_crop(plan["ref_video"])
        hw, hh = 640, 360
        ref_start = float(plan.get("ref_start_sec", 0.0))
        need = {int(round((ref_start + i / fps) * fps_ref)) for i in range(len(all_frames))}
        max_r = max(need)
        rmap, idx = {}, 0
        while idx <= max_r:
            ok, im = cap.read()
            if not ok:
                break
            if idx in need:
                rmap[idx] = cv2.resize(im[y0:y1, x0:x1], (hw, hh), interpolation=cv2.INTER_AREA)
            idx += 1
        cap.release()
        cmp_frames = []
        for i, im in enumerate(all_frames):
            ri = int(round((ref_start + i / fps) * fps_ref))
            left = rmap.get(ri, np.zeros((hh, hw, 3), dtype=np.uint8))
            right = cv2.resize(im, (hw, hh), interpolation=cv2.INTER_AREA)
            pair = np.hstack([left, right])
            cv2.putText(pair, f"ORIG {i/fps:5.2f}s (f{i})", (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            cv2.putText(pair, f"ALIGNED {out_w}x{out_h}", (hw + 10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cmp_frames.append(pair)
        encode_mp4(cmp_frames, out_cmp, fps, audio_src=audio_src, audio_start=audio_start, crf=18)


def cmd_upscale(args):
    cap = cv2.VideoCapture(args.input)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    frames = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        frames.append(im)
    cap.release()
    target_wh = parse_size(args.size) if args.size else None
    upscaler = SpandrelUpscaler(args.model, tile_size=args.tile)

    if args.test_frame is not None:
        idx = min(len(frames) - 1, max(0, args.test_frame))
        t0 = time.time()
        up = upscaler.upscale_bgr(frames[idx], target_wh)
        dt = time.time() - t0
        base = cv2.resize(frames[idx], (up.shape[1], up.shape[0]), interpolation=cv2.INTER_LANCZOS4)
        # 取画面上半部人物特写 1:1 裁切做左右清晰度对比
        h, w = up.shape[:2]
        cy0, cy1 = int(h * 0.12), int(h * 0.52)
        cx0, cx1 = int(w * 0.25), int(w * 0.75)
        cmp_img = np.vstack([
            cv2.putText(base[cy0:cy1, cx0:cx1].copy(), "Lanczos Baseline", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2),
            cv2.putText(up[cy0:cy1, cx0:cx1].copy(), f"AI Upscale ({os.path.basename(args.model)}, {dt:.2f}s/f)", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2),
        ])
        cv2.imwrite(args.output, cmp_img, [cv2.IMWRITE_JPEG_QUALITY, 94])
        print(f"[TestFrame] saved {args.output} ({dt:.2f}s/f, est {dt*len(frames):.0f}s for {len(frames)}f)")
        return

    t0 = time.time()
    out_frames = []
    for k, im in enumerate(frames):
        out_frames.append(upscaler.upscale_bgr(im, target_wh))
        if (k + 1) % 30 == 0 or (k + 1) == len(frames):
            eta = (time.time() - t0) / (k + 1) * (len(frames) - k - 1)
            print(f"[Upscale] {k+1}/{len(frames)} | elapsed={time.time()-t0:.1f}s | eta={eta:.0f}s")
    encode_mp4(out_frames, args.output, fps, audio_src=args.input, crf=args.crf, fade_out=0.0)


def main():
    ap = argparse.ArgumentParser(description="参考视频对拍重定时 + GPU AI 超分通用工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("inspect", help="自动测黑边/切镜并导出密集抽帧联系表与计划模板")
    p1.add_argument("--ref", required=True)
    p1.add_argument("--gens", nargs="+", required=True)
    p1.add_argument("--out-dir", required=True)
    p1.add_argument("--fps", type=float, default=24.0)
    p1.add_argument("--step", type=int, default=6)
    p1.add_argument("--max-sec", type=float, default=30.0)

    p2 = sub.add_parser("render", help="按 align_plan.json 光流重定时（可选内置 AI 超分）并输出成片与对照")
    p2.add_argument("--plan", required=True)
    p2.add_argument("--size", default=None, help="覆盖输出分辨率，如 1920x1080 或 2560x1440")
    p2.add_argument("--fps", type=float, default=None)
    p2.add_argument("--crf", type=int, default=None)
    p2.add_argument("--upscale-model", default=None)
    p2.add_argument("--tile", type=int, default=640)
    p2.add_argument("--out-final", default=None)
    p2.add_argument("--out-compare", default=None)

    p3 = sub.add_parser("upscale", help="独立对已有视频执行 GPU AI 超分")
    p3.add_argument("--input", required=True)
    p3.add_argument("--output", required=True)
    p3.add_argument("--model", required=True)
    p3.add_argument("--size", default="2560x1440")
    p3.add_argument("--tile", type=int, default=640)
    p3.add_argument("--crf", type=int, default=15)
    p3.add_argument("--test-frame", type=int, default=None)

    args = ap.parse_args()
    {"inspect": cmd_inspect, "render": cmd_render, "upscale": cmd_upscale}[args.cmd](args)


if __name__ == "__main__":
    main()
