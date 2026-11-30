#!/usr/bin/env python3
"""Code-rendered 2D animation for حكاية — real motion drawn from scratch.

No still images, no AI video site: every frame is drawn with Pillow from the
script (flat-vector style, muted earthy palette, figures from behind,
featureless, modest) and encoded with FFmpeg. The GitHub repo IS the tool:
write the scene in the script, run this, get a moving video.

Usage:
    python3 animate.py --scene running --seconds 6 --out video/bishr-run-anim.mp4

Scenes:
    running  — Bishr runs barefoot through a Baghdad street at night
"""

import argparse
import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageDraw

W, H = 1080, 1920
FPS = 24

# --- muted warm earthy night palette ---------------------------------------
SKY_TOP = (18, 25, 48)
SKY_MID = (44, 38, 62)
SKY_HORIZON = (96, 66, 58)
STAR = (245, 233, 200)
MOON = (242, 223, 167)
FAR_BUILD = (46, 38, 58)
NEAR_BUILD = (38, 30, 44)
NEAR_BUILD2 = (52, 40, 38)
LIT_WIN = (242, 178, 92)
DARK_WIN = (26, 22, 34)
GROUND = (62, 48, 40)
COBBLE = (84, 66, 54)
COBBLE_D = (52, 40, 33)
ROBE = (138, 111, 82)
ROBE_D = (104, 82, 60)
SKIN = (232, 195, 154)
HAIR = (43, 33, 24)
LANTERN = (242, 190, 100)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_sky(rng):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = lerp(SKY_TOP, SKY_MID, t) if t < 0.6 else lerp(SKY_MID, SKY_HORIZON, (t - 0.6) / 0.4)
        d.line([(0, y), (W, y)], fill=c)
    # stars (fixed positions, twinkle is drawn per-frame)
    stars = [(rng.randint(40, W - 40), rng.randint(40, 700), rng.randint(1, 3))
             for _ in range(70)]
    # crescent moon
    d.ellipse([760, 150, 930, 320], fill=MOON)
    d.ellipse([800, 130, 950, 300], fill=lerp(SKY_TOP, SKY_MID, 0.12))
    return img, stars


def make_building_strip(color, color2, lit_ratio, rng, seed_h=3840):
    """A tall facade strip (left+right buildings, street gap in the middle).
    Height is 2x the screen so it loops while scrolling down."""
    img = Image.new("RGBA", (W, seed_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # left and right building blocks
    d.rectangle([0, 0, 330, seed_h], fill=color + (255,))
    d.rectangle([750, 0, W, seed_h], fill=color2 + (255,))
    # parapet tops
    for y0 in range(0, seed_h, 640):
        d.rectangle([0, y0, 330, y0 + 26], fill=color2 + (255,))
        d.rectangle([750, y0, W, y0 + 26], fill=color + (255,))
        # arched windows
        for wx, wy in [(60, y0 + 90), (190, y0 + 200), (830, y0 + 120), (950, y0 + 260)]:
            lit = rng.random() < lit_ratio
            fill = LIT_WIN + (255,) if lit else DARK_WIN + (255,)
            d.rectangle([wx, wy, wx + 70, wy + 150], fill=fill)
            d.pieslice([wx, wy - 35, wx + 70, wy + 35], 180, 360, fill=fill)
        # arched door
        dx = 90 if (y0 // 640) % 2 == 0 else 830
        d.rectangle([dx, y0 + 420, dx + 130, y0 + 640], fill=DARK_WIN + (255,))
        d.pieslice([dx, y0 + 355, dx + 130, y0 + 485], 180, 360, fill=DARK_WIN + (255,))
    return img


def make_ground_strip(rng, seed_h=3840):
    img = Image.new("RGB", (W, seed_h), GROUND)
    d = ImageDraw.Draw(img)
    # cobblestones
    for y in range(0, seed_h, 90):
        for x in range(-40, W + 40, 130):
            off = 65 if (y // 90) % 2 else 0
            c = COBBLE if rng.random() < 0.6 else COBBLE_D
            d.rounded_rectangle([x + off, y + 8, x + off + 115, y + 82], radius=28, fill=c)
    # side walk edges
    d.rectangle([0, 0, 60, seed_h], fill=(48, 38, 32))
    d.rectangle([W - 60, 0, W, seed_h], fill=(48, 38, 32))
    return img


LANTERNS = [  # (x, y on screen, phase)
    (300, 420, 0.0), (800, 560, 1.3), (260, 900, 2.1), (830, 1150, 0.7),
]


def draw_lanterns(overlay, t):
    d = ImageDraw.Draw(overlay)
    for x, y, ph in LANTERNS:
        glow = 0.55 + 0.35 * math.sin(t * 3.0 + ph)
        r = int(90 * glow)
        for rr, a in [(r, 26), (int(r * 0.66), 40), (int(r * 0.4), 70)]:
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(242, 190, 100, a))
        d.line([(x, y - 70), (x, y - 26)], fill=(30, 24, 20, 255), width=6)
        d.rounded_rectangle([x - 22, y - 26, x + 22, y + 34], radius=10, fill=LANTERN + (255,))
        d.rectangle([x - 30, y - 34, x + 30, y - 22], fill=(60, 44, 28, 255))


def draw_man(d, cx, base_y, phase, t):
    """Bishr from behind, running. phase = 2*pi * steps, ~3 steps/sec."""
    bob = -abs(math.sin(phase)) * 16
    sway = math.sin(phase) * 22
    # feet: alternating bare feet
    fl_y = base_y + math.sin(phase) * 46
    fr_y = base_y + math.sin(phase + math.pi) * 46
    fl_x = cx - 42 + math.sin(phase) * 14
    fr_x = cx + 42 - math.sin(phase) * 14
    # shins from robe hem to feet
    d.line([(cx - 30, base_y - 90 + bob), (fl_x, fl_y - 14)], fill=SKIN, width=20)
    d.line([(cx + 30, base_y - 90 + bob), (fr_x, fr_y - 14)], fill=SKIN, width=20)
    # feet
    for fx, fy in [(fl_x, fl_y), (fr_x, fr_y)]:
        d.ellipse([fx - 26, fy - 16, fx + 26, fy + 16], fill=SKIN)
    # robe (sways with the run)
    hem_l = base_y - 80 + bob + math.sin(phase) * 8
    hem_r = base_y - 80 + bob - math.sin(phase) * 8
    d.polygon([
        (cx - 95, 1080 + bob), (cx + 95, 1080 + bob),
        (cx + 118 + sway, hem_r), (cx - 118 + sway, hem_l),
    ], fill=ROBE)
    d.line([(cx, 1090 + bob), (cx + sway * 0.5, hem_l)], fill=ROBE_D, width=6)
    # arms swinging opposite to the legs
    for side, ph in [(-1, 0), (1, math.pi)]:
        sx = cx + side * 92
        hx = cx + side * 118 + math.sin(phase + ph) * 34
        hy = 1240 + bob + math.cos(phase + ph) * 26
        d.line([(sx, 1100 + bob), (hx, hy)], fill=ROBE, width=30)
        d.ellipse([hx - 14, hy - 12, hx + 14, hy + 12], fill=SKIN)
    # head from behind: hair covers the back of the head
    hy = 1005 + bob
    d.ellipse([cx - 58, hy - 58, cx + 58, hy + 58], fill=SKIN)
    d.pieslice([cx - 60, hy - 62, cx + 60, hy + 62], 180, 360, fill=HAIR)
    d.ellipse([cx - 60, hy - 62, cx + 60, hy - 6], fill=HAIR)


def render_running(seconds, frames_dir):
    rng = random.Random(7)
    sky, stars = make_sky(rng)
    far = make_building_strip(FAR_BUILD, (58, 48, 66), 0.25, rng)
    near = make_building_strip(NEAR_BUILD, NEAR_BUILD2, 0.4, rng)
    ground = make_ground_strip(rng)
    os.makedirs(frames_dir, exist_ok=True)
    n = int(seconds * FPS)
    dust = []  # (x, y, born_t)
    for i in range(n):
        t = i / FPS
        phase = 2 * math.pi * 2.8 * t  # ~2.8 running steps per second
        img = sky.copy()
        d = ImageDraw.Draw(img)
        # twinkling stars
        for sx, sy, sr in stars:
            a = 0.4 + 0.6 * abs(math.sin(t * 2 + sx))
            d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr],
                      fill=tuple(int(c * a) for c in STAR))
        # scrolling facades (parallax) — world moves down as he runs forward
        far_off = int((t * 60) % 1920)
        near_off = int((t * 150) % 1920)
        ground_off = int((t * 340) % 1920)
        img.paste(far, (0, far_off - 1920), far)
        img.paste(far, (0, far_off), far)
        img.paste(near, (0, near_off - 1920), near)
        img.paste(near, (0, near_off), near)
        # ground at the bottom
        g = ground.crop((0, ground_off, W, ground_off + 700))
        img.paste(g, (0, H - 700))
        # lantern glow
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_lanterns(overlay, t)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        d = ImageDraw.Draw(img)
        # dust puffs at foot strikes
        if abs(math.sin(phase)) < 0.12:
            dust.append((540 + random.randint(-50, 50), 1560, t))
        dust = [(x, y, b) for (x, y, b) in dust if t - b < 0.6]
        for x, y, b in dust:
            age = (t - b) / 0.6
            r = int(14 + age * 46)
            d.ellipse([x - r, y - r - age * 40, x + r, y + r - age * 40],
                      fill=(150, 128, 105))
        draw_man(d, 540, 1560, phase, t)
        img.save(os.path.join(frames_dir, f"frame_{i:04d}.png"))
        if i % 48 == 0:
            print(f"frame {i}/{n}", flush=True)
    print(f"frames done: {n}")


def encode(frames_dir, out_path):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-framerate", str(FPS), "-i", os.path.join(frames_dir, "frame_%04d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           out_path]
    subprocess.run(cmd, check=True)
    print("DONE ->", out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="running", choices=["running"])
    ap.add_argument("--seconds", type=float, default=6)
    ap.add_argument("--out", default="video/bishr-run-anim.mp4")
    args = ap.parse_args()
    frames_dir = os.path.join(".frames", args.scene)
    render_running(args.seconds, frames_dir)
    encode(frames_dir, args.out)


if __name__ == "__main__":
    main()
