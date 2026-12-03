#!/usr/bin/env python3
"""MiniMax 快速声音复刻（Voice Cloning）通用工具（shared_scripts/clone_minimax_voice.py）：
1) 支持输入 1 条或多条参考音频；若总时长 < 10.5s 自动以 0.45s 自然间隔无缝拼接至 >=11s（满足 MiniMax >=10s 要求）；
2) 支持可选 --prompt-audio (<8s) + --prompt-text 强锁活人语气；
3) 复刻后自动用 speech-2.8-hd 跑 1 次正式 T2A 试听（同步触发 7 天永久锁定，防止 168h 后失效）。
"""
import argparse
import json
import mimetypes
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from minimax_tts import DEFAULT_KEY_FILE, load_api_key, probe_duration, synth_minimax

UPLOAD_URL = "https://api.minimaxi.com/v1/files/upload"
CLONE_URL = "https://api.minimaxi.com/v1/voice_clone"


def post_multipart(url: str, fields: dict[str, str], file_field: str, file_path: Path, api_key: str) -> dict:
    boundary = f"----MiniMaxBoundary{uuid.uuid4().hex}"
    body = bytearray()
    for k, v in fields.items():
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    ctype = mimetypes.guess_type(file_path.name)[0] or "audio/wav"
    body.extend(f"--{boundary}\r\n".encode())
    body.extend(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{file_path.name}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n".encode("utf-8")
    )
    body.extend(file_path.read_bytes())
    body.extend(f"\r\n--{boundary}--\r\n".encode())

    req = urllib.request.Request(
        url, data=bytes(body),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    res = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))
    if res.get("base_resp", {}).get("status_code") != 0:
        raise RuntimeError(f"MiniMax upload failed: {res}")
    return res


def prepare_clone_audio(sources: list[Path], out_mp3: Path, min_sec: float = 11.0, gap_sec: float = 0.45) -> float:
    """将 1..N 段音频统一为 44.1kHz mono MP3；若总长 < min_sec 则自然重复拼接满足 >=10s 要求。"""
    tmp_dir = Path(tempfile.mkdtemp(prefix="mm_clone_"))
    try:
        norm_wavs = []
        total = 0.0
        for i, src in enumerate(sources):
            w = tmp_dir / f"src_{i}.wav"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(src),
                 "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(w)],
                check=True, stdin=subprocess.DEVNULL,
            )
            norm_wavs.append(w)
            total += probe_duration(w)
        gap = tmp_dir / "gap.wav"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-t", f"{gap_sec:.3f}",
             "-i", "anullsrc=r=44100:cl=mono", "-c:a", "pcm_s16le", str(gap)],
            check=True, stdin=subprocess.DEVNULL,
        )
        seq = list(norm_wavs)
        cur = total + gap_sec * max(0, len(seq) - 1)
        while cur < min_sec:
            seq.extend(norm_wavs)
            cur = sum(probe_duration(x) for x in seq) + gap_sec * max(0, len(seq) - 1)
        lst = tmp_dir / "list.txt"
        lines = []
        for idx, x in enumerate(seq):
            lines.append(f"file '{x.as_posix()}'")
            if idx + 1 < len(seq):
                lines.append(f"file '{gap.as_posix()}'")
        lst.write_text("\n".join(lines), encoding="utf-8")
        out_mp3.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0",
             "-i", str(lst), "-ac", "1", "-ar", "44100", "-b:a", "192k", str(out_mp3)],
            check=True, stdin=subprocess.DEVNULL,
        )
        return probe_duration(out_mp3)
    finally:
        for f in tmp_dir.glob("*"):
            f.unlink(missing_ok=True)
        tmp_dir.rmdir()


def clone_voice(
    voice_id: str,
    sources: list[Path],
    *,
    prompt_audio: Path | None = None,
    prompt_text: str = "",
    test_text: str = "",
    test_out: Path | None = None,
    noise_reduction: bool = False,
    volume_norm: bool = True,
    api_key: str | None = None,
) -> dict:
    key = api_key or load_api_key(DEFAULT_KEY_FILE)
    tmp_dir = Path(tempfile.mkdtemp(prefix="mm_vc_"))
    try:
        clone_mp3 = tmp_dir / f"{voice_id}_clone.mp3"
        dur = prepare_clone_audio(sources, clone_mp3)
        print(f"  [PREP] {voice_id} 克隆母本就绪：{dur:.2f}s ({len(sources)} 源)", flush=True)

        up_main = post_multipart(UPLOAD_URL, {"purpose": "voice_clone"}, "file", clone_mp3, key)
        main_fid = up_main["file"]["file_id"]
        print(f"  [UPLOAD] main file_id={main_fid}", flush=True)

        payload: dict = {
            "file_id": main_fid,
            "voice_id": voice_id,
            "need_noise_reduction": bool(noise_reduction),
            "need_volume_normalization": bool(volume_norm),
            "model": "speech-2.8-hd",
        }
        if prompt_audio and prompt_audio.is_file() and prompt_text.strip():
            p_mp3 = tmp_dir / f"{voice_id}_prompt.mp3"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(prompt_audio),
                 "-t", "7.5", "-ac", "1", "-ar", "44100", "-b:a", "192k", str(p_mp3)],
                check=True, stdin=subprocess.DEVNULL,
            )
            up_p = post_multipart(UPLOAD_URL, {"purpose": "prompt_audio"}, "file", p_mp3, key)
            payload["clone_prompt"] = {
                "prompt_audio": up_p["file"]["file_id"],
                "prompt_text": prompt_text.strip(),
            }
            print(f"  [UPLOAD] prompt file_id={up_p['file']['file_id']}", flush=True)

        req = urllib.request.Request(
            CLONE_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        res = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))
        if res.get("base_resp", {}).get("status_code") != 0:
            raise RuntimeError(f"MiniMax voice_clone failed: {res}")
        print(f"  [CLONED] voice_id={voice_id} 成功！", flush=True)

        # 立即用 speech-2.8-hd 跑 1 次正式 T2A（既生成试听又永久激活锁定 voice_id，防止 7 天过期）
        t2a_info = None
        if test_text and test_out:
            t2a_info = synth_minimax(
                test_text, test_out,
                voice_id=voice_id, emotion="auto", speed=1.08, intensity=58,
                subtitle_enable=True, subtitle_type="word",
                language_boost="Chinese", sample_rate=44100, api_key=key,
            )
            print(f"  [LOCKED-T2A] {test_out.name} ({t2a_info['dur_s']}s) — 已完成正式调用激活永久保留！", flush=True)

        return {"voice_id": voice_id, "main_file_id": main_fid, "clone_dur_s": round(dur, 2), "t2a_test": t2a_info}
    finally:
        for f in tmp_dir.glob("*"):
            f.unlink(missing_ok=True)
        tmp_dir.rmdir()


def main() -> None:
    ap = argparse.ArgumentParser(description="MiniMax 声音复刻（Voice Cloning）+ 自动 T2A 永久锁定 CLI")
    ap.add_argument("--voice-id", required=True, help="自定义 voice_id（含字母数字，8-256位，如 xsme_jiangli_01）")
    ap.add_argument("--src", type=Path, nargs="+", required=True, help="1 或多个参考音频路径")
    ap.add_argument("--prompt-audio", type=Path, default=None, help="可选 <8s 活人语气提示音频")
    ap.add_argument("--prompt-text", default="", help="与 --prompt-audio 逐字对应的文本")
    ap.add_argument("--test-text", default="", help="复刻后立即试听并永久激活锁定的 T2A 文本")
    ap.add_argument("--test-out", type=Path, default=None, help="试听 WAV 输出路径")
    args = ap.parse_args()
    out = clone_voice(
        args.voice_id, args.src,
        prompt_audio=args.prompt_audio, prompt_text=args.prompt_text,
        test_text=args.test_text, test_out=args.test_out,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
