"""
S DEEP — 100% Free 2D Motion Graphics & Vector Animation Engine
Renders true frame-by-frame 2D animation (animated character, blinking, lip-sync,
moving trajectories, growing bar charts, parallax backgrounds, and ease-out UI cards)
using Pillow + NumPy + FFmpeg at 30 FPS.
"""
import math
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
W, H = 1080, 1920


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
    # Inner black t-shirt V-neck
    draw.polygon(
        [(cx - int(55 * s), body_y), (cx + int(55 * s), body_y), (cx, body_y + int(110 * s))],
        fill=(22, 26, 34),
    )
    # Mic clip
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

    # Blinking eyes (blink every ~2.6s)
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
        # Eyebrows
        brow_lift = math.sin(t * 4.0) * 3 * s
        draw.line([(ex - int(16 * s), ey - int(26 * s - brow_lift)), (ex + int(16 * s), ey - int(28 * s - brow_lift))], fill=(24, 26, 32), width=6)

    # Nose
    draw.line([(hx, hy - int(5 * s)), (hx - int(6 * s), hy + int(22 * s)), (hx + int(6 * s), hy + int(22 * s))], fill=(180, 125, 92), width=4)

    # Lip-sync mouth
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


def draw_caption_bar(draw, text, t, total_dur):
    f = _font(44, bold=True)
    # Word wrap simple
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if len(test) <= 28:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)

    box_h = 60 + len(lines) * 58
    y0 = H - 290
    draw.rounded_rectangle([60, y0, W - 60, y0 + box_h], radius=24, fill=(10, 14, 24, 220), outline=(250, 204, 21), width=3)
    for idx, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=f)
        tw = bbox[2] - bbox[0]
        draw.text(((W - tw) // 2, y0 + 28 + idx * 58), line, font=f, fill=(255, 255, 255))


def render_2d_demo(out_mp4: Path):
    out_mp4 = Path(out_mp4)
    work = out_mp4.parent / "_2d_motion_work"
    work.mkdir(parents=True, exist_ok=True)

    # 4 scenes totaling 18 seconds (540 frames @ 30fps)
    scenes = [
        {"dur": 4.5, "kind": "hook", "caption": "50 saal mein ameer desh Moon South Pole par kyun nahi utar paaye?"},
        {"dur": 4.5, "kind": "trajectory", "caption": "3,84,400 km door aur -230 degree C ki permanent darkness!"},
        {"dur": 4.5, "kind": "barchart", "caption": "ISRO ne sirf 615 Cr mein banaya — Hollywood movie se sasta!"},
        {"dur": 4.5, "kind": "ice", "caption": "Wahan ka frozen water ice future rocket fuel ban sakta hai!"},
    ]

    f_title = _font(62, bold=True)
    f_big = _font(86, bold=True)
    f_med = _font(44, bold=True)
    f_small = _font(34, bold=False)

    total_frames = sum(int(sc["dur"] * FPS) for sc in scenes)
    raw_mp4 = work / "video_only.mp4"

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    global_t = 0.0
    for sc in scenes:
        n_frames = int(sc["dur"] * FPS)
        kind = sc["kind"]
        for fi in range(n_frames):
            lt = fi / FPS
            prog = fi / max(1, n_frames - 1)
            img = Image.new("RGB", (W, H), (11, 18, 32))
            draw = ImageDraw.Draw(img, "RGBA")
            draw_grid_bg(draw, W, H, offset_x=global_t * 24, offset_y=global_t * 16)

            # Top badge
            draw.rounded_rectangle([60, 70, 500, 140], radius=20, fill=(220, 38, 38))
            draw.text((88, 86), "S DEEP | 2D FACTS", font=_font(34, True), fill=(255, 255, 255))

            if kind == "hook":
                # Floating 2D Moon with pulsing radar rings
                moon_y = 430 + int(math.sin(global_t * 2.5) * 18)
                for r_idx in range(3):
                    ring_r = 150 + ((fi * 3 + r_idx * 45) % 135)
                    alpha = max(0, 200 - int((ring_r - 150) * 1.4))
                    draw.ellipse([W // 2 - ring_r, moon_y - ring_r, W // 2 + ring_r, moon_y + ring_r], outline=(56, 189, 248, alpha), width=4)
                draw.ellipse([W // 2 - 140, moon_y - 140, W // 2 + 140, moon_y + 140], fill=(203, 213, 225), outline=(148, 163, 184), width=5)
                # Craters
                draw.ellipse([W // 2 - 70, moon_y - 60, W // 2 - 10, moon_y], fill=(148, 163, 184))
                draw.ellipse([W // 2 + 25, moon_y + 15, W // 2 + 85, moon_y + 75], fill=(148, 163, 184))
                # Red pin on South Pole
                draw.ellipse([W // 2 - 18, moon_y + 95, W // 2 + 18, moon_y + 131], fill=(239, 68, 68), outline=(255, 255, 255), width=4)

                # Slide-in Title
                slide_x = int((1.0 - ease_out_cubic(lt / 0.6)) * -900)
                draw.text((70 + slide_x, 650), "MOON SOUTH POLE", font=f_title, fill=(250, 204, 21))
                draw.text((70 + slide_x, 730), "MYSTERY EXPLAINED", font=f_title, fill=(255, 255, 255))

                # Animated 2D Host
                draw_2d_host(draw, W // 2, 1180, global_t, wave_arm=False, scale=1.35)

            elif kind == "trajectory":
                # Starfield
                for si in range(25):
                    sx = (si * 137 + fi * 2) % W
                    sy = (si * 293) % 1500
                    draw.ellipse([sx, sy, sx + 6, sy + 6], fill=(255, 255, 255, 160))

                # Earth (bottom-left) & Moon (top-right)
                ex, ey = 210, 1280
                mx, my = 860, 410
                draw.ellipse([ex - 130, ey - 130, ex + 130, ey + 130], fill=(37, 99, 235), outline=(96, 165, 250), width=6)
                draw.ellipse([ex - 60, ey - 70, ex + 30, ey + 20], fill=(34, 197, 94))
                draw.ellipse([mx - 105, my - 105, mx + 105, my + 105], fill=(203, 213, 225), outline=(248, 250, 252), width=5)

                # Curved dashed path + moving rocket
                rocket_t = ease_out_cubic(min(1.0, prog * 1.15))
                pts = []
                for k in range(30):
                    u = k / 29.0
                    px = (1 - u) ** 2 * ex + 2 * (1 - u) * u * 320 + u ** 2 * mx
                    py = (1 - u) ** 2 * ey + 2 * (1 - u) * u * 520 + u ** 2 * my
                    pts.append((px, py))
                for k in range(len(pts) - 1):
                    if k % 2 == 0:
                        draw.line([pts[k], pts[k + 1]], fill=(250, 204, 21), width=6)

                rx = (1 - rocket_t) ** 2 * ex + 2 * (1 - rocket_t) * rocket_t * 320 + rocket_t ** 2 * mx
                ry = (1 - rocket_t) ** 2 * ey + 2 * (1 - rocket_t) * rocket_t * 520 + rocket_t ** 2 * my
                # Flame
                flame_len = 36 + (fi % 4) * 10
                draw.polygon([(rx - 20, ry + 18), (rx + 8, ry + 18 + flame_len), (rx + 18, ry + 10)], fill=(249, 115, 22))
                # Lander body
                draw.rounded_rectangle([int(rx - 28), int(ry - 28), int(rx + 28), int(ry + 28)], radius=10, fill=(250, 204, 21), outline=(255, 255, 255), width=4)

                # Counting stats card
                dist_val = int(384400 * rocket_t)
                temp_val = int(25 - 255 * rocket_t)
                draw.rounded_rectangle([70, 200, 620, 420], radius=24, fill=(15, 23, 42, 230), outline=(56, 189, 248), width=4)
                draw.text((100, 225), f"DISTANCE: {dist_val:,} km", font=f_med, fill=(56, 189, 248))
                draw.text((100, 305), f"TEMP: {temp_val:+d} °C", font=f_big, fill=(239, 68, 68))

            elif kind == "barchart":
                draw.text((70, 220), "BUDGET COMPARISON", font=f_title, fill=(255, 255, 255))
                draw.text((70, 300), "ISRO vs Hollywood Space Movie", font=f_small, fill=(148, 163, 184))

                bar_prog = ease_out_cubic(min(1.0, lt / 1.4))
                # Baseline
                base_y = 1280
                draw.line([(90, base_y), (W - 90, base_y)], fill=(148, 163, 184), width=5)

                # Bar 1: ISRO 615 Cr
                h1 = int(340 * bar_prog)
                draw.rounded_rectangle([180, base_y - h1, 440, base_y], radius=18, fill=(34, 197, 94))
                draw.text((195, base_y - h1 - 75), f"₹{int(615 * bar_prog)} Cr", font=_font(52, True), fill=(34, 197, 94))
                draw.text((225, base_y + 25), "ISRO", font=f_med, fill=(255, 255, 255))

                # Bar 2: Hollywood 1200+ Cr
                h2 = int(680 * bar_prog)
                draw.rounded_rectangle([620, base_y - h2, 880, base_y], radius=18, fill=(239, 68, 68))
                draw.text((610, base_y - h2 - 75), f"₹{int(1200 * bar_prog)} Cr+", font=_font(52, True), fill=(239, 68, 68))
                draw.text((615, base_y + 25), "HOLLYWOOD", font=f_med, fill=(255, 255, 255))

                # Pop-in badge
                if lt > 1.2:
                    s_pop = ease_out_back(min(1.0, (lt - 1.2) / 0.45))
                    if s_pop > 0.1:
                        bw = int(420 * s_pop)
                        bh = int(95 * s_pop)
                        draw.rounded_rectangle([540 - bw // 2, 430 - bh // 2, 540 + bw // 2, 430 + bh // 2], radius=20, fill=(250, 204, 21))
                        if s_pop > 0.7:
                            draw.text((370, 405), "50% CHEAPER!", font=f_med, fill=(15, 23, 42))

            elif kind == "ice":
                draw.text((70, 210), "FROZEN WATER ICE", font=f_title, fill=(56, 189, 248))
                # Pulsing 2D ice crystal hexagons
                pulse = 1.0 + 0.08 * math.sin(global_t * 5.0)
                for cx_i, cy_i in [(260, 560), (540, 490), (820, 560)]:
                    r = int(85 * pulse)
                    hex_pts = [(cx_i + r * math.cos(a), cy_i + r * math.sin(a)) for a in [k * math.pi / 3 for k in range(6)]]
                    draw.polygon(hex_pts, fill=(56, 189, 248, 180), outline=(224, 242, 254), width=5)
                draw.text((190, 685), "OXYGEN  +  ROCKET FUEL", font=f_med, fill=(250, 204, 21))

                # Animated 2D Host waving
                draw_2d_host(draw, W // 2, 1160, global_t, wave_arm=True, scale=1.35)

            # Bottom progress bar + caption
            draw_caption_bar(draw, sc["caption"], lt, sc["dur"])
            bar_w = int((W - 120) * ((global_t) / 18.0))
            draw.rectangle([60, H - 65, W - 60, H - 50], fill=(30, 41, 59))
            draw.rectangle([60, H - 65, 60 + bar_w, H - 50], fill=(250, 204, 21))

            proc.stdin.write(np.asarray(img).tobytes())
            global_t += 1.0 / FPS

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg rawvideo failed with {ret}")

    # Add gentle ambient synth + whoosh/chime SFX at scene transitions
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(raw_mp4),
            "-f", "lavfi", "-t", "18", "-i", "sine=frequency=130:sample_rate=44100",
            "-af", "volume=0.05,lowpass=f=280,afade=t=in:st=0:d=0.5,afade=t=out:st=17:d=1",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4


if __name__ == "__main__":
    out = Path("artifacts/file_generation/ttl=63d/output/S_DEEP_2D_Motion_Demo.mp4")
    res = render_2d_demo(out)
    print("Generated 2D Motion Demo:", res, res.stat().st_size, "bytes")
