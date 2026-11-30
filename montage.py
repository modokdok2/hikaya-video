#!/usr/bin/env python3
"""Narrated montage for حكاية — the reel method, applied with our own tools.

Pipeline (same idea as the reel's 5 skills, no Claude Code subscription):
  script  -> stories/bishr/script.md (12 scenes, full story)
  voice   -> Fish Audio narration MP3s (stories/bishr/narration/01..12.mp3)
  motion  -> code animation for the running scene (animate.py) + Ken Burns
             for the rest (build_video.render_clip)
  montage -> FFmpeg: dissolve chain + narration mixed in + Arabic captions
             (drawn with Pillow + raqm in captions.py — libass/subtitles
             rendered tofu in this environment)

Usage:
    python3 montage.py --story stories/bishr --out bishr-narrated.mp4
"""

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_video import render_clip  # noqa: E402

FPS = 30
FADE = 0.4
PAD = 0.8          # silence after each narration line, inside its scene
NARR_OFFSET = 0.3  # narration starts this far into its scene
ANIM_SCENE = 6     # scene 6 (running through Baghdad) is the code animation
ANIM_FILE = os.path.join(HERE, "video", "bishr-run-anim.mp4")

LINES = [
    "في بغداد، كان بشر بن الحارث عايش حياة الغنى واللهو، ليله سهر وطرب، وقلبه بعيد عن ربنا.",
    "وفي ليلة، خبطت جارية على الباب، وخرج لها رجل يسأل: صاحب هذه الدار سيّدٌ أم عبد؟",
    "رجعت الجارية وقالت له، فقال بشر: بل سيّد. فقالت: لو كنت عبدًا ما عصيت مولاك.",
    "الكلمة نزلت على قلبه زي السهم... سيد ولا عبد؟ وفضل يفكر.",
    "قام يجري من البيت حافي، وقلبه بيصرخ: أنا عبد، أنا عبد!",
    "طلع يدور على الراجل اللي سأل السؤال، عايز يسمع الكلمة تاني.",
    "ركع يدعي عند الفجر: يا رب، أنا عبدك التائب، فاقبلني.",
    "رجع وكسّر جرار الخمر، ووزع ماله على الفقرا، وطهّر بيته من اللهو.",
    "وساب مجلس اللهو فاضي... الدنيا اللي كان عايش فيها مبقتش له.",
    "ومشي للجامع عند الفجر حافي، خطواته ثابتة وقلبه مطمئن.",
    "وصاحب الإمام أحمد بن حنبل، وكانوا يتذاكروا العلم والزهد.",
    "ومن يومها بقى بشر الحافي... ماشي حافي بقية عمره، وصار من أولياء الله.",
]


def probe_dur(path):
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(path, starts, narr_durs):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Kufi Arabic,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,3,2,0,2,80,80,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for i, (st, nd) in enumerate(zip(starts, narr_durs)):
        s = st + NARR_OFFSET
        e = s + nd + 0.2
        lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{LINES[i]}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    print("captions ->", path, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default="stories/bishr")
    ap.add_argument("--out", default="bishr-narrated.mp4")
    args = ap.parse_args()

    story_dir = os.path.join(HERE, args.story)
    scenes_dir = os.path.join(story_dir, "scenes")
    narr_dir = os.path.join(story_dir, "narration")
    with open(os.path.join(story_dir, "scenes.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    assert len(manifest) == len(LINES) == 12, "need 12 scenes + 12 lines"

    narr = [os.path.join(narr_dir, f"{i+1:02d}.mp3") for i in range(12)]
    for p in narr:
        assert os.path.exists(p), f"missing narration: {p}"
    narr_durs = [probe_dur(p) for p in narr]
    print("narration durations:", [round(d, 2) for d in narr_durs], flush=True)

    # Scene durations: narration + pad; the running scene uses the animation.
    anim_dur = probe_dur(ANIM_FILE)
    durs = [nd + PAD for nd in narr_durs]
    durs[ANIM_SCENE - 1] = anim_dur
    print("scene durations:", [round(d, 2) for d in durs], flush=True)

    clips_dir = os.path.join(HERE, ".clips", "bishr-narrated")
    os.makedirs(clips_dir, exist_ok=True)
    motions = ["in", "out", "right", "up"]
    clip_paths = []
    for i, scene in enumerate(manifest):
        clip = os.path.join(clips_dir, f"clip-{i+1:02d}.mp4")
        clip_paths.append(clip)
        if os.path.exists(clip):
            continue
        if i + 1 == ANIM_SCENE:
            # The code animation is 24fps; re-encode to 30fps so xfade's
            # timebases match the Ken Burns clips.
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", ANIM_FILE,
                 "-vf", "fps=30,format=yuv420p",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-preset", "medium", "-crf", "20", clip],
                check=True)
            print(f"clip {i+1}/12: code animation re-encoded to 30fps", flush=True)
            continue
        img = os.path.join(scenes_dir, scene["file"])
        render_clip(img, clip, durs[i], motions[i % len(motions)])
        print(f"clip {i+1}/12 done ({durs[i]:.1f}s)", flush=True)

    # Scene start times in the dissolved timeline.
    starts, acc = [], 0.0
    for d in durs:
        starts.append(acc)
        acc += d - FADE
    total = acc + FADE
    print(f"total video: {total:.1f}s", flush=True)

    ass_path = os.path.join(HERE, ".clips", "bishr-narrated", "captions.ass")
    write_ass(ass_path, starts, narr_durs)

    # Build the ffmpeg command: 12 video inputs + 12 audio inputs.
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for c in clip_paths:
        cmd += ["-i", c]
    for p in narr:
        cmd += ["-i", p]
    n = len(clip_paths)
    filters = []
    prev = "[0:v]"
    for k in range(1, n):
        out = f"[x{k}]" if k < n - 1 else "[vout]"
        filters.append(f"{prev}[{k}:v]xfade=transition=fade"
                       f":duration={FADE}:offset={starts[k]:.3f}{out}")
        prev = out
    for i in range(n):
        delay = int((starts[i] + NARR_OFFSET) * 1000)
        filters.append(f"[{n + i}:a]adelay={delay}|{delay}[a{i}]")
    filters.append("".join(f"[a{i}]" for i in range(n))
                   + f"amix=inputs={n}:normalize=0[aout]")
    cmd += ["-filter_complex", ";".join(filters),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            os.path.join(HERE, "video", args.out)]
    print("Assembling video + narration...", flush=True)
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print("ASSEMBLE FAILED", flush=True)
        sys.exit(1)
    print(f"DONE -> video/{args.out}", flush=True)

    # Burn Arabic captions with Pillow (libass rendered tofu here).
    final = os.path.join(HERE, "video", args.out)
    tmp = final + ".nocap.mp4"
    os.replace(final, tmp)
    subprocess.run([sys.executable, os.path.join(HERE, "captions.py"),
                    "--ass", ass_path, "--video", tmp, "--out", final],
                   check=True)
    os.remove(tmp)
    print(f"DONE -> video/{args.out} (with captions)", flush=True)


if __name__ == "__main__":
    main()
