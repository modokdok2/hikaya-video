#!/usr/bin/env python3
"""Malik 5-scene vertical video (1080x1920, 30fps, H.264, no audio).
Reuses the Ken Burns render_clip() from build_video.py (the pipeline
already in this repo). Each of the 5 provided scenes is shown for
2.0 seconds with a slow Ken Burns motion, joined by 0.5s
cross-dissolves (xfade). Output: video/malik-5.mp4.
Total: 5*2.0 - 4*0.5 = 8.0 seconds. Run: python3 build_malik5.py
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_video as bv

SCENES5 = [
    ("scenes/media-generation-malik-mk-01-clean-alley-night-0-72b19cb7-227a-491b-9c7f-230cb2094819.webp", "in"),
    ("scenes/media-generation-malik-mk-02-clean-man-praying-0-bd994d96-1f2d-45d0-b7c2-c9fe17a7711a.webp", "out"),
    ("scenes/media-generation-malik-mk-03-clean-thief-window-0-03759407-9a83-4565-901e-e36552f7a303.webp", "right"),
    ("scenes/media-generation-malik-mk-04-clean-thief-shelf-0-3bea7020-0d77-4159-ad71-aeeecbd5eb0f.webp", "up"),
    ("scenes/media-generation-malik-mk-24-courtyard-dawn-0-64baded7-c7ab-4511-b142-da9307880666.webp", "in"),
]
DUR = 2.0
FADE = 0.5
OUT = os.path.join(HERE, "video", "malik-5.mp4")
CLIPS = os.path.join(HERE, ".clips5")

def main():
    for rel, _ in SCENES5:
        if not os.path.exists(os.path.join(HERE, rel)):
            print(f"MISSING: {rel}")
            sys.exit(1)
    os.makedirs(CLIPS, exist_ok=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    clips = []
    print(f"Rendering clips: {len(SCENES5)}", flush=True)
    for i, (rel, motion) in enumerate(SCENES5):
        clip = os.path.join(CLIPS, f"clip{i}.mp4")
        bv.render_clip(os.path.join(HERE, rel), clip, DUR, motion)
        clips.append(clip)
        print(f"  clip {i+1}/5 ({motion})", flush=True)
    print("Assembling with dissolves ...", flush=True)
    inputs = []
    for c in clips:
        inputs += ["-i", c]
    fc = ""
    last = "[0:v]"
    offset = DUR - FADE
    for i in range(1, len(clips)):
        out_label = f"[x{i}]" if i < len(clips) - 1 else "[v]"
        fc += f"{last}[{i}:v]xfade=transition=fade:duration={FADE}:offset={offset}{out_label};"
        last = out_label
        offset += DUR - FADE
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", fc.rstrip(";"), "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-preset", "medium", "-crf", "20", "-movflags", "+faststart", OUT]
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print("FAILED: assemble")
        sys.exit(1)
    print(f"DONE -> {OUT}", flush=True)

if __name__ == "__main__":
    main()
