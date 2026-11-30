#!/usr/bin/env python3
"""
hikaya-video: turn a folder of still story images into a lively vertical video.

How it works (the Claude Code way — code renders the video, no AI video credits):
  1. Every image in scenes/ becomes a short clip with slow Ken Burns motion
     (zoom in / zoom out / pan, alternating so it never feels static).
  2. Clips are joined with dissolve (xfade) transitions instead of hard cuts.
  3. Output is a vertical 9:16 MP4 (1080x1920, 30fps, H.264), no watermark.

Usage:
  python3 build_video.py                  # renders video/malik-36.mp4 from scenes/
  python3 build_video.py --dur 2.0        # 2 seconds per image
  python3 build_video.py --fade 0.5       # 0.5s dissolve between scenes
  python3 build_video.py --story stories/bishr --out bishr-8.mp4
      # renders one story folder (its scenes/ + scenes.json) into video/

A story folder holds a script (script.md: narration + scene plan) and the
scenes it uses. Write the script, run the command, get the video.
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "video")
FPS = 30


def load_manifest(manifest_path, scenes_dir):
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            return json.load(f)
    # Fallback: every image in the scenes dir, alphabetical order.
    files = sorted(f for f in os.listdir(scenes_dir)
                   if f.lower().endswith((".webp", ".jpg", ".jpeg", ".png")))
    return [{"file": f} for f in files]


def render_clip(img, clip, dur, motion):
    frames = int(FPS * dur)
    if motion == "in":        # slow zoom in, centered
        z = "min(zoom+0.0012,1.18)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif motion == "out":     # slow zoom out
        z = "if(eq(on,0),1.18,max(zoom-0.0012,1.0))"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif motion == "right":   # pan right
        z = "min(zoom+0.0008,1.12)"
        x, y = "iw/2-(iw/zoom/2)+on*2", "ih/2-(ih/zoom/2)"
    else:                     # pan up
        z = "min(zoom+0.0008,1.12)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)-on*2"
    vf = (f"scale=2160:3840,zoompan=z='{z}':x='{x}':y='{y}'"
          f":d={frames}:s=1080x1920:fps={FPS}")
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", img,
           "-vf", vf, "-t", str(dur), "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20", clip]
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print(f"FAILED: {img}", flush=True)
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dur", type=float, default=1.5, help="seconds per image")
    ap.add_argument("--fade", type=float, default=0.4, help="dissolve seconds")
    ap.add_argument("--out", default="malik-36.mp4", help="output file name")
    ap.add_argument("--story", default=None,
                    help="story folder with scenes/ + scenes.json, e.g. stories/bishr")
    args = ap.parse_args()

    if args.story:
        story_dir = os.path.join(HERE, args.story)
        scenes_dir = os.path.join(story_dir, "scenes")
        manifest_path = os.path.join(story_dir, "scenes.json")
        clips_dir = os.path.join(HERE, ".clips", os.path.basename(args.story.rstrip("/")))
    else:
        scenes_dir = os.path.join(HERE, "scenes")
        manifest_path = os.path.join(HERE, "scenes.json")
        clips_dir = os.path.join(HERE, ".clips", "malik")

    os.makedirs(clips_dir, exist_ok=True)
    os.makedirs(OUTDIR, exist_ok=True)
    manifest = load_manifest(manifest_path, scenes_dir)
    print(f"{len(manifest)} scenes", flush=True)

    motions = ["in", "out", "right", "up"]
    clip_paths = []
    for i, scene in enumerate(manifest):
        img = os.path.join(scenes_dir, scene["file"])
        clip = os.path.join(clips_dir, f"clip-{i+1:02d}.mp4")
        clip_paths.append(clip)
        if os.path.exists(clip):
            continue
        motion = scene.get("motion", motions[i % len(motions)])
        render_clip(img, clip, args.dur, motion)
        print(f"clip {i+1}/{len(manifest)} done", flush=True)

    # Dissolve chain: offset_k = k * (dur - fade)
    step = args.dur - args.fade
    filters, prev = [], "[0:v]"
    for k in range(1, len(clip_paths)):
        out = f"[x{k}]" if k < len(clip_paths) - 1 else "[vout]"
        filters.append(f"{prev}[{k}:v]xfade=transition=fade"
                       f":duration={args.fade}:offset={step * k:.3f}{out}")
        prev = out
    final = os.path.join(OUTDIR, args.out)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for c in clip_paths:
        cmd += ["-i", c]
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "medium", "-crf", "20",
            "-movflags", "+faststart", final]
    print("Assembling with dissolves...", flush=True)
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print("ASSEMBLE FAILED", flush=True)
        sys.exit(1)
    print(f"DONE -> {final}", flush=True)


if __name__ == "__main__":
    main()
