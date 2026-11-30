#!/usr/bin/env python3
"""Arabic captions as PNG overlays, drawn with Pillow + raqm.

libass/subtitles rendered tofu in this environment (missing Arabic glyphs
in the font libass picked), so captions are drawn with Pillow — which shapes
Arabic correctly — and overlaid with ffmpeg instead.

Usage:
    python3 captions.py --ass .clips/bishr-narrated/captions.ass \
        --video video/bishr-narrated.mp4 --out video/bishr-narrated-fixed.mp4
"""
import argparse
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
W = 1080
MAX_TEXT_W = 1000
SIZE = 58
LINE_H = 78
BAND_H = 3 * LINE_H + 60  # fixed height so the band never jumps around
BAND_Y = 1920 - BAND_H   # band sits at the very bottom of the frame


def parse_ass(path):
    out = []
    for line in open(path, encoding="utf-8"):
        if not line.startswith("Dialogue:"):
            continue
        parts = line.rstrip("\n").split(",", 9)
        start, end, text = parts[1], parts[2], parts[9]
        out.append((to_sec(start), to_sec(end), text))
    return out


def to_sec(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def wrap(text, font):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.getlength(t) <= MAX_TEXT_W or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_caption(text, out_path):
    # Noto Kufi Arabic has no "." or "…" glyphs — use the Arabic full stop.
    text = text.replace("…", "۔").replace(".", "۔")
    font = ImageFont.truetype(FONT, SIZE)
    lines = wrap(text, font)
    img = Image.new("RGBA", (W, BAND_H), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    block_h = len(lines) * LINE_H
    y = (BAND_H - block_h) // 2
    for ln in lines:
        d.text((W // 2, y + LINE_H // 2), ln, font=font,
               fill=(255, 255, 255, 255), anchor="mm")
        y += LINE_H
    img.save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ass", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    caps = parse_ass(args.ass)
    out_dir = os.path.join(os.path.dirname(args.ass), "cap-png")
    os.makedirs(out_dir, exist_ok=True)
    pngs = []
    for i, (_, _, text) in enumerate(caps):
        p = os.path.join(out_dir, f"cap-{i+1:02d}.png")
        render_caption(text, p)
        pngs.append(p)
    print(f"{len(pngs)} caption PNGs", flush=True)

    cmd = ["ffmpeg", "-y", "-v", "error", "-i", args.video]
    for p in pngs:
        cmd += ["-i", p]
    filters = []
    prev = "[0:v]"
    for i, (s, e, _) in enumerate(caps):
        out = f"[v{i+1}]" if i < len(caps) - 1 else "[vout]"
        filters.append(f"{prev}[{i+1}:v]overlay=0:{BAND_Y}"
                       f":enable='between(t,{s:.2f},{e:.2f})'{out}")
        prev = out
    cmd += ["-filter_complex", ";".join(filters),
            "-map", "[vout]", "-map", "0:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "medium", "-crf", "20",
            "-c:a", "copy", "-movflags", "+faststart", args.out]
    print("Burning captions...", flush=True)
    subprocess.run(cmd, check=True)
    print("DONE ->", args.out, flush=True)


if __name__ == "__main__":
    main()
