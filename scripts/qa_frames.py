#!/usr/bin/env python3
"""Visual QA frame extractor & labeled contact-sheet generator for Manim renders.

Requires only Python 3 standard library + ffmpeg/ffprobe on PATH.

Examples:
    python3 scripts/qa_frames.py media/videos/script/480p15/MyScene.mp4 --out qa_out --interval 3
    python3 scripts/qa_frames.py final.mp4 --out qa_ending --timestamps 10,20,35.5,48
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True)


def probe_video(video_path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_format",
        "-show_streams",
        "-of", "json",
        str(video_path),
    ]
    proc = run_cmd(cmd)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {video_path}:\n{proc.stderr.strip()}")
    data = json.loads(proc.stdout)
    v_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    if not v_streams:
        raise RuntimeError(f"No video stream found in {video_path}")
    vs = v_streams[0]
    duration = float(data.get("format", {}).get("duration") or vs.get("duration") or 0.0)
    fps_str = vs.get("r_frame_rate", "0/1")
    num, _, den = fps_str.partition("/")
    fps = round(float(num) / float(den), 3) if den and float(den) != 0 else 0.0
    return {
        "video": str(video_path),
        "width": int(vs.get("width", 0)),
        "height": int(vs.get("height", 0)),
        "fps": fps,
        "duration_sec": round(duration, 3),
        "has_audio": bool(a_streams),
        "codec": vs.get("codec_name", ""),
    }


def compute_timestamps(duration: float, interval: float, explicit: str | None, max_frames: int) -> list[float]:
    if duration <= 0:
        return [0.0]
    end_safe = max(0.0, duration - 0.15)
    if explicit:
        raw = [float(x.strip()) for x in explicit.split(",") if x.strip()]
        ts = sorted({round(min(max(0.0, t), end_safe), 2) for t in raw})
        return ts or [0.0]

    step = max(0.25, interval)
    ts: list[float] = []
    t = 0.25 if duration > 0.6 else 0.0
    while t < end_safe:
        ts.append(round(t, 2))
        t += step
    if not ts or (end_safe - ts[-1]) > step * 0.35:
        ts.append(round(end_safe, 2))

    # Cap total frames cleanly if video is very long
    if len(ts) > max_frames:
        indices = [round(i * (len(ts) - 1) / (max_frames - 1)) for i in range(max_frames)]
        ts = sorted({ts[i] for i in indices})
    return ts


def ffmpeg_has_drawtext() -> bool:
    proc = run_cmd(["ffmpeg", "-hide_banner", "-filters"])
    return proc.returncode == 0 and "drawtext" in proc.stdout


def stamp_timestamp_pillow(image_path: Path, label: str) -> bool:
    """Best-effort timestamp badge using Pillow when ffmpeg lacks libfreetype/drawtext."""
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except Exception:
        return False
    try:
        img = Image.open(image_path).convert("RGB")
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default()
        for font_path in (
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ):
            if Path(font_path).is_file():
                try:
                    font = ImageFont.truetype(font_path, 18)
                    break
                except Exception:
                    pass
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = 6
        draw.rectangle([10, 8, 10 + tw + pad * 2, 8 + th + pad * 2], fill=(12, 16, 26))
        draw.text((10 + pad, 8 + pad - bbox[1]), label, fill=(255, 255, 255), font=font)
        img.save(image_path, quality=90)
        return True
    except Exception:
        return False


def extract_frame(video_path: Path, ts: float, out_path: Path, tile_width: int, use_drawtext: bool) -> None:
    label_plain = f"t={ts:.2f}s"
    label_ff = label_plain.replace(":", r"\:")
    vf_parts = [f"scale={tile_width}:-2"]
    if use_drawtext:
        vf_parts.append(
            f"drawtext=text='{label_ff}':x=12:y=10:fontsize=20:fontcolor=white:"
            f"box=1:boxcolor=black@0.68:boxborderw=6"
        )
    vf = ",".join(vf_parts)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{ts:.3f}",
        "-i", str(video_path),
        "-frames:v", "1",
        "-vf", vf,
        "-q:v", "3",
        str(out_path),
    ]
    proc = run_cmd(cmd)
    if proc.returncode != 0:
        fallback_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{ts:.3f}",
            "-i", str(video_path),
            "-frames:v", "1",
            "-vf", f"scale={tile_width}:-2",
            "-q:v", "3",
            str(out_path),
        ]
        proc2 = run_cmd(fallback_cmd)
        if proc2.returncode != 0:
            raise RuntimeError(f"Failed to extract frame at t={ts}s: {proc2.stderr.strip()}")
        stamp_timestamp_pillow(out_path, label_plain)
    elif not use_drawtext:
        stamp_timestamp_pillow(out_path, label_plain)


def build_contact_sheet(frames: list[Path], out_sheet: Path, cols: int) -> None:
    if not frames:
        raise RuntimeError("No frames extracted to build contact sheet.")
    actual_cols = max(1, min(cols, len(frames)))
    rows = math.ceil(len(frames) / actual_cols)

    # Create sequential symlinks/copies for ffmpeg image2 input
    seq_dir = out_sheet.parent / "_seq_tmp"
    if seq_dir.exists():
        shutil.rmtree(seq_dir)
    seq_dir.mkdir(parents=True, exist_ok=True)
    try:
        for idx, fp in enumerate(frames, start=1):
            shutil.copy2(fp, seq_dir / f"frame_{idx:04d}.jpg")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(seq_dir / "frame_%04d.jpg"),
            "-filter_complex", f"tile={actual_cols}x{rows}:padding=8:margin=8:color=#0B0F1A",
            "-frames:v", "1",
            "-q:v", "3",
            str(out_sheet),
        ]
        proc = run_cmd(cmd)
        if proc.returncode != 0:
            raise RuntimeError(f"Contact sheet build failed: {proc.stderr.strip()}")
    finally:
        shutil.rmtree(seq_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract QA frames and build a labeled contact sheet from a Manim MP4.")
    parser.add_argument("video", type=Path, help="Path to rendered MP4 video")
    parser.add_argument("--out", type=Path, default=Path("qa_out"), help="Output directory (default: qa_out)")
    parser.add_argument("--interval", type=float, default=3.0, help="Sampling interval in seconds (default: 3.0)")
    parser.add_argument("--timestamps", type=str, default=None, help="Comma-separated explicit timestamps in seconds")
    parser.add_argument("--cols", type=int, default=4, help="Columns in contact sheet grid (default: 4)")
    parser.add_argument("--tile-width", type=int, default=640, help="Tile width in pixels (default: 640)")
    parser.add_argument("--max-frames", type=int, default=24, help="Maximum frames when using --interval (default: 24)")
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"Error: '{tool}' is required on PATH.", file=sys.stderr)
            return 1

    video_path = args.video.resolve()
    if not video_path.is_file():
        print(f"Error: video file not found: {video_path}", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    frames_dir = args.out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    meta = probe_video(video_path)
    timestamps = compute_timestamps(meta["duration_sec"], args.interval, args.timestamps, args.max_frames)
    use_drawtext = ffmpeg_has_drawtext()

    extracted: list[Path] = []
    for idx, ts in enumerate(timestamps, start=1):
        out_frame = frames_dir / f"f{idx:02d}_t{ts:06.2f}s.jpg"
        extract_frame(video_path, ts, out_frame, args.tile_width, use_drawtext)
        extracted.append(out_frame)

    contact_sheet = args.out / "contact_sheet.jpg"
    build_contact_sheet(extracted, contact_sheet, args.cols)

    summary = {
        **meta,
        "timestamps_sec": timestamps,
        "frame_count": len(extracted),
        "frames": [str(p) for p in extracted],
        "contact_sheet": str(contact_sheet),
    }
    summary_path = args.out / "qa_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"QA OK: {meta['width']}x{meta['height']} @ {meta['fps']}fps | "
        f"{meta['duration_sec']}s | audio={meta['has_audio']} | "
        f"frames={len(extracted)} -> {contact_sheet}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
