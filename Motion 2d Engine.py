"""
S DEEP — 100% Free 2D Motion Graphics & Vector Animation Engine
Renders true frame-by-frame 2D animation (animated character, blinking, lip-sync,
moving trajectories, growing bar charts, parallax backgrounds, and ease-out UI cards)
using Pillow + NumPy + FFmpeg at 30 FPS.
"""
import math
import re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
SIZES = {"short": (1080, 1920), "long": (1920, 1080)}


def _font(size, bold=True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * ((t - 1) ** 3) + c1 * ((t - 1) ** 2)


def draw_grid_bg(draw, w, h, offset_x=0, offset_y=0, bg=(11, 18, 32), grid_col=(22, 36, 60)):
    draw.rectangle([0, 0, w, h], fill=bg)
    step = 90
    ox = int(offset_x) % step
    oy = int(offset_y) % step
    for x in range(ox, w, step):
        draw.line([(x, 0), (x, h)], fill=grid_col, width=2)
    for y in range(oy, h, step):
        draw.line([(0, y), (w, y)], fill=grid_col, width=2)


def draw_2d_host(draw, cx, cy, t, wave_arm=False, scale=1.0):
    """Draws an expressive 2D vector educator with blinking eyes, lip-sync, and arm motion."""
    s = scale
    bob = math.sin(t * 3.5) * 6 * s

    # Shoulders & olive jacket
    body_y = cy + int(115 * s + bob * 0.5)
    draw.rounded_rectangle(
        [cx - int(155 * s), body_y, cx + int(155 * s), body_y + int(320 * s)],
        radius=int(70 * s),
        fill=(56, 78, 58),
        outline=(25, 35, 28),
        width=4,
    )
    draw.polygon(
        [(cx - int(55 * s), body_y), (cx + int(55 * s), body_y), (cx, body_y + int(110 * s))],
        fill=(22, 26, 34),
    )
    draw.rectangle([cx - int(18 * s), body_y + int(85 * s), cx - int(4 * s), body_y + int(108 * s)], fill=(230, 180, 40))

    # Neck
    draw.rectangle([cx - int(32 * s), cy + int(55 * s + bob), cx + int(32 * s), body_y + int(15 * s)], fill=(214, 158, 120))

    # Head
    hx, hy = cx, cy + int(bob)
    rx, ry = int(88 * s), int(105 * s)
    draw.ellipse([hx - rx, hy - ry, hx + rx, hy + ry], fill=(224, 168, 128), outline=(40, 28, 22), width=4)

    # Hair
    draw.chord([hx - rx - int(6 * s), hy - ry - int(14 * s), hx + rx + int(6 * s), hy + int(5 * s)], 180, 360, fill=(24, 26, 32))
    draw.ellipse([hx - int(72 * s), hy - ry - int(22 * s), hx + int(65 * s), hy - int(42 * s)], fill=(24, 26, 32))

    # Blinking eyes
    blink = (t % 2.6) > 2.45
    for side in (-1, 1):
        ex = hx + side * int(34 * s)
        ey = hy - int(12 * s)
        if blink:
            draw.line([(ex - int(14 * s), ey), (ex + int(14 * s), ey)], fill=(25, 25, 30), width=5)
        else:
            draw.ellipse([ex - int(14 * s), ey - int(16 * s), ex + int(14 * s), ey + int(16 * s)], fill=(255, 255, 255))
            draw.ellipse([ex - int(7 * s), ey - int(8 * s), ex + int(7 * s), ey + int(8 * s)], fill=(25, 28, 35))
            draw.ellipse([ex - int(3 * s), ey - int(5 * s), ex + int(1 * s), ey - int(1 * s)], fill=(255, 255, 255))
        brow_lift = math.sin(t * 4.0) * 3 * s
        draw.line([(ex - int(16 * s), ey - int(26 * s - brow_lift)), (ex + int(16 * s), ey - int(28 * s - brow_lift))], fill=(24, 26, 32), width=6)

    # Nose & Lip-sync mouth
    draw.line([(hx, hy - int(5 * s)), (hx - int(6 * s), hy + int(22 * s)), (hx + int(6 * s), hy + int(22 * s))], fill=(180, 125, 92), width=4)
    mouth_open = abs(math.sin(t * 11.5)) * 16 * s
    mx, my = hx, hy + int(52 * s)
    draw.ellipse(
        [mx - int(24 * s), my - int(4 * s), mx + int(24 * s), my + int(6 * s + mouth_open)],
        fill=(140, 48, 52),
        outline=(40, 20, 20),
        width=3,
    )
    if mouth_open > 6 * s:
        draw.rectangle([mx - int(14 * s), my - int(2 * s), mx + int(14 * s), my + int(4 * s)], fill=(248, 248, 248))

    # Gesturing / Waving right arm
    arm_angle = math.sin(t * (7.0 if wave_arm else 4.2)) * (0.45 if wave_arm else 0.22)
    ax0, ay0 = cx + int(135 * s), body_y + int(45 * s)
    ax1 = ax0 + int(math.cos(-0.6 + arm_angle) * 125 * s)
    ay1 = ay0 + int(math.sin(-0.6 + arm_angle) * 125 * s)
    draw.line([(ax0, ay0), (ax1, ay1)], fill=(56, 78, 58), width=int(38 * s))
    draw.ellipse([ax1 - int(22 * s), ay1 - int(22 * s), ax1 + int(22 * s), ay1 + int(22 * s)], fill=(224, 168, 128), outline=(40, 28, 22), width=3)


def _wrap_lines(text, max_chars=24):
    words = (text or "").split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if len(test) <= max_chars:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:3]


def render_2d_scene_clip(sc: dict, audio_path: Path, dur: float, pad: float, out_clip: Path,
                         mode: str = "short", scene_idx: int = 0, total_scenes: int = 5):
    """Renders any pipeline scene as a true 2D motion-graphics clip synced to audio_path."""
    w, h = SIZES[mode]
    total = dur + pad
    n_frames = max(1, int(round(total * FPS)))
    headline = (sc.get("headline") or sc.get("chapter") or "FACTS & EXPLAINER").upper()[:46]
    stat = (sc.get("stat") or "").strip()
    kind_cycle = scene_idx % 4

    f_title = _font(58 if mode == "short" else 64, bold=True)
    f_big = _font(84 if mode == "short" else 92, bold=True)
    f_med = _font(42 if mode == "short" else 46, bold=True)
    f_badge = _font(32, bold=True)

    raw_mp4 = out_clip.with_suffix(".raw.mp4")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    m_num = re.search(r"(\d[\d,\.]*)", stat or sc.get("text", ""))
    target_val = float(m_num.group(1).replace(",", "")) if m_num else 100.0

    for fi in range(n_frames):
        lt = fi / FPS
        prog = fi / max(1, n_frames - 1)
        img = Image.new("RGB", (w, h), (11, 18, 32))
        draw = ImageDraw.Draw(img, "RGBA")
        draw_grid_bg(draw, w, h, offset_x=lt * 26 + scene_idx * 40, offset_y=lt * 16)

        # Top badge
        draw.rounded_rectangle([60, 65, 520, 130], radius=18, fill=(220, 38, 38))
        draw.text((86, 78), "S DEEP | 2D EXPLAINER", font=f_badge, fill=(255, 255, 255))

        # Slide-in headline
        slide_x = int((1.0 - ease_out_cubic(lt / 0.5)) * -700)
        hl_lines = _wrap_lines(headline, 20 if mode == "short" else 34)
        hl_y = 185 if mode == "short" else 160
        for idx, line in enumerate(hl_lines):
            draw.text((65 + slide_x, hl_y + idx * 68), line, font=f_title, fill=(250, 204, 21))

        if kind_cycle == 0:
            # 2D Animated Host + Pulsing Radar Rings
            rx, ry = (w // 2, 560) if mode == "short" else (int(w * 0.72), 450)
            for r_i in range(3):
                ring_r = 100 + ((fi * 3 + r_i * 45) % 135)
                alpha = max(0, 200 - int((ring_r - 100) * 1.4))
                draw.ellipse([rx - ring_r, ry - ring_r, rx + ring_r, ry + ring_r], outline=(56, 189, 248, alpha), width=4)
            draw.ellipse([rx - 95, ry - 95, rx + 95, ry + 95], fill=(30, 58, 138), outline=(56, 189, 248), width=5)
            if stat:
                sw = draw.textbbox((0, 0), stat[:14], font=f_med)[2]
                draw.text((rx - sw // 2, ry - 24), stat[:14], font=f_med, fill=(255, 255, 255))
            hx, hy = (w // 2, 1140) if mode == "short" else (int(w * 0.28), 540)
            draw_2d_host(draw, hx, hy, lt + scene_idx, wave_arm=False, scale=1.25 if mode == "short" else 1.1)

        elif kind_cycle == 1:
            # 2D Animated Curved Trajectory + Counting Stat Box
            p0 = (170, 1220) if mode == "short" else (240, 760)
            p1 = (w // 2, 540) if mode == "short" else (w // 2, 300)
            p2 = (w - 170, 520) if mode == "short" else (w - 240, 420)
            draw.ellipse([p0[0] - 85, p0[1] - 85, p0[0] + 85, p0[1] + 85], fill=(37, 99, 235), outline=(96, 165, 250), width=5)
            draw.ellipse([p2[0] - 75, p2[1] - 75, p2[0] + 75, p2[1] + 75], fill=(203, 213, 225), outline=(255, 255, 255), width=5)
            u_cur = ease_out_cubic(min(1.0, prog * 1.15))
            pts = [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u ** 2 * p2[0],
                    (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u ** 2 * p2[1]) for u in [k / 28.0 for k in range(29)]]
            for k in range(0, len(pts) - 1, 2):
                draw.line([pts[k], pts[k + 1]], fill=(250, 204, 21), width=6)
            mx = (1 - u_cur) ** 2 * p0[0] + 2 * (1 - u_cur) * u_cur * p1[0] + u_cur ** 2 * p2[0]
            my = (1 - u_cur) ** 2 * p0[1] + 2 * (1 - u_cur) * u_cur * p1[1] + u_cur ** 2 * p2[1]
            draw.rounded_rectangle([int(mx - 26), int(my - 26), int(mx + 26), int(my + 26)], radius=10, fill=(250, 204, 21), outline=(255, 255, 255), width=4)
            cur_val = int(target_val * u_cur)
            box_y = 420 if mode == "short" else 340
            draw.rounded_rectangle([70, box_y, 640, box_y + 165], radius=22, fill=(15, 23, 42, 230), outline=(56, 189, 248), width=4)
            draw.text((100, box_y + 35), stat if stat else f"{cur_val:,}", font=f_big, fill=(56, 189, 248))

        elif kind_cycle == 2:
            # 2D Animated Bar Comparison
            bar_prog = ease_out_cubic(min(1.0, lt / 1.2))
            base_y = 1280 if mode == "short" else 820
            draw.line([(90, base_y), (w - 90, base_y)], fill=(148, 163, 184), width=5)
            h1 = int((340 if mode == "short" else 280) * bar_prog)
            h2 = int((620 if mode == "short" else 440) * bar_prog)
            x1 = 180 if mode == "short" else 420
            x2 = 620 if mode == "short" else 1080
            draw.rounded_rectangle([x1, base_y - h1, x1 + 260, base_y], radius=18, fill=(34, 197, 94))
            draw.rounded_rectangle([x2, base_y - h2, x2 + 260, base_y], radius=18, fill=(239, 68, 68))
            draw.text((x1 + 35, base_y + 24), "FACT A", font=f_med, fill=(255, 255, 255))
            draw.text((x2 + 35, base_y + 24), "FACT B", font=f_med, fill=(255, 255, 255))
            if stat and lt > 0.8:
                s_pop = ease_out_back(min(1.0, (lt - 0.8) / 0.4))
                if s_pop > 0.4:
                    draw.rounded_rectangle([w // 2 - 220, 420, w // 2 + 220, 510], radius=18, fill=(250, 204, 21))
                    draw.text((w // 2 - 180, 440), stat[:18], font=f_med, fill=(15, 23, 42))

        else:
            # 2D Pulsing Fact Hexagons + Waving Host
            pulse = 1.0 + 0.08 * math.sin(lt * 5.0)
            centers = [(260, 560), (540, 490), (820, 560)] if mode == "short" else [(1120, 430), (1400, 360), (1660, 430)]
            for cx_i, cy_i in centers:
                r = int(80 * pulse)
                hex_pts = [(cx_i + r * math.cos(a), cy_i + r * math.sin(a)) for a in [k * math.pi / 3 for k in range(6)]]
                draw.polygon(hex_pts, fill=(56, 189, 248, 175), outline=(224, 242, 254), width=5)
            hx, hy = (w // 2, 1140) if mode == "short" else (int(w * 0.28), 540)
            draw_2d_host(draw, hx, hy, lt + scene_idx, wave_arm=True, scale=1.25 if mode == "short" else 1.1)

        # Bottom progress bar
        bar_w = int((w - 120) * ((scene_idx + prog) / max(1, total_scenes)))
        draw.rectangle([60, h - 65, w - 60, h - 50], fill=(30, 41, 59))
        draw.rectangle([60, h - 65, 60 + bar_w, h - 50], fill=(250, 204, 21))

        proc.stdin.write(np.asarray(img).tobytes())

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg rawvideo failed in render_2d_scene_clip")

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(raw_mp4), "-i", str(audio_path),
            "-af", f"apad=pad_dur={pad}", "-t", f"{total:.3f}",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            str(out_clip),
        ],
        check=True,
    )
    raw_mp4.unlink(missing_ok=True)
    return out_clip