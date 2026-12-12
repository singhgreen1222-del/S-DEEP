#!/usr/bin/env python3
"""Script JSON -> Hindi voice -> host photo + charts -> captions -> MP4 (intro/outro included)."""
import argparse, asyncio, json, os, re, subprocess, time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIZES = {"short": (1080, 1920), "long": (1920, 1080)}
FPS, PAD, CARD = 30, 0.35, 2.0
LABELS = {"^NSEI": "NIFTY 50", "^BSESN": "SENSEX", "^NSEBANK": "BANK NIFTY"}
DISCLAIMER = "Educational content only. Not investment advice."
YELLOW = (250, 204, 21)


def run(cmd, cwd=None):
    subprocess.run([str(c) for c in cmd], check=True, cwd=cwd)


def media_duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=nokey=1:noprint_wrappers=1", str(path)])
    return float(out.decode().strip())


# ---------------- voice ----------------
def split_chunks(text, limit=180):
    parts = [p.strip() for p in re.split(r"(?<=[।.?!])\s+", text) if p.strip()]
    chunks, cur = [], ""
    for p in parts:
        if len(cur) + len(p) + 1 <= limit:
            cur = (cur + " " + p).strip()
        else:
            if cur:
                chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    return chunks


_xtts = None


def tts_xtts(text, out_wav, ref):
    """Clone voice from reference.wav (XTTS-v2). Model license: non-commercial."""
    global _xtts
    import soundfile as sf
    if _xtts is None:
        import torch
        from TTS.api import TTS
        _xtts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cuda" if torch.cuda.is_available() else "cpu")
    sr = _xtts.synthesizer.output_sample_rate
    wavs = []
    for ch in split_chunks(text):
        wavs.append(np.array(_xtts.tts(text=ch, speaker_wav=str(ref), language="hi")))
        wavs.append(np.zeros(int(sr * 0.25)))
    sf.write(str(out_wav), np.concatenate(wavs), sr)



def _phonetic_hi(text):
    subs = {
        r"\bSEBI\b": "सेबी", r"\bRBI\b": "आरबीआई", r"\bFIIs?\b": "एफआईआई",
        r"\bDIIs?\b": "डीआईआई", r"\bGDP\b": "जीडीपी", r"\bIPO\b": "आईपीओ",
        r"\bNSE\b": "एनएसई", r"\bBSE\b": "बीएसई", r"\bEMI\b": "ईएमआई",
        r"\bKYC\b": "केवाईसी", r"\bMCX\b": "एमसीएक्स", r"\bCR\b": "करोड़",
    }
    for pat, rep in subs.items():
        text = re.sub(pat, rep, text, flags=re.I)
    return text



def tts_gemini(text, out_wav):
    """Natural human-like Hindi/Hinglish voice using existing GEMINI_API_KEY (free tier) + silence trim + 1.08x pacing."""
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise RuntimeError("No GEMINI_API_KEY")
    import base64, urllib.request
    payload = json.dumps({
        "contents": [{"parts": [{"text": "Speak in a deep, authoritative, warm Indian Hindi/Hinglish male YouTuber voice (bhari, clear, confident storytelling tone): " + _phonetic_hi(text)}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}}
        }
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={key}",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    raw_pcm = Path(out_wav).with_name(Path(out_wav).stem + "_gem.pcm")
    raw_pcm.write_bytes(base64.b64decode(b64))
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", raw_pcm,
        "-af", "silenceremove=start_periods=1:start_silence=0.1:start_threshold=-45dB,atempo=1.08,loudnorm=I=-15:TP=-1.5:LRA=9",
        str(out_wav),
    ])


_V5_CHARS = [
    ("Arjun", 314159, "Arjun, a 32-year-old Indian man with warm medium-brown skin, short neat black hair, light trimmed beard, thin round-framed glasses, wearing a casual navy blue linen shirt"),
    ("Meera", 271828, "Meera, a 30-year-old Indian woman with wheatish-brown skin, shoulder-length wavy black hair, sharp attentive eyes, wearing a tailored charcoal blazer over an ivory kurta"),
]


def fetch_ai_visual(prompt, out_img, w, h, scene_idx=0, scene_text=""):
    """Fetch free 3D animated Indian storytelling character visual (Pollinations.ai) with 3x retry."""
    import urllib.parse, urllib.request
    cname, cseed, cdesc = _V5_CHARS[scene_idx % len(_V5_CHARS)]
    if re.search(r"\b(rbi|sebi|analyst|report|data|meera)\b", scene_text or "", re.I):
        cname, cseed, cdesc = _V5_CHARS[1]
    ctx = (prompt or scene_text or "Indian stock market analysis").strip()[:140]
    full_prompt = (
        f"Photorealistic 3D animated storytelling style, Pixar and Unreal Engine 5 realism, single unified frame. "
        f"{cdesc}, expressive storytelling pose and facial expression, in an authentic modern Indian environment "
        f"(Mumbai financial office or Indian home study), illustrating: {ctx}. "
        f"Cinematic lighting, ultra detailed, no text overlay, no collage, no watermark"
    )
    agnes_key = os.environ.get("AGNES_API_KEY", "").strip()
    if agnes_key:
        try:
            import base64
            sz = "768x1344" if h > w else "1344x768"
            payload = json.dumps({"model": "agnes-image-2.1-flash", "prompt": full_prompt, "size": sz}).encode("utf-8")
            req = urllib.request.Request(
                "https://apihub.agnes-ai.com/v1/images/generations",
                data=payload,
                headers={"Authorization": f"Bearer {agnes_key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=45) as r:
                res = json.loads(r.read().decode("utf-8"))
            d0 = (res.get("data") or [{}])[0]
            if d0.get("b64_json"):
                Path(out_img).write_bytes(base64.b64decode(d0["b64_json"]))
                print(f"  ✓ Agnes 3D Character ({cname}) saved: {Path(out_img).name}")
                return str(out_img)
            if d0.get("url"):
                with urllib.request.urlopen(d0["url"], timeout=45) as ir:
                    Path(out_img).write_bytes(ir.read())
                print(f"  ✓ Agnes 3D Character ({cname}) saved: {Path(out_img).name}")
                return str(out_img)
        except Exception as ae:
            print(f"  ! Agnes image fallback ({ae})")
    q = urllib.parse.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{q}?width={w}&height={h}&nologo=true&seed={cseed + scene_idx * 7}"
    for attempt in range(3):
        try:
            if attempt > 0:
                time.sleep(4 * attempt)
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=45) as r:
                raw = r.read()
            if len(raw) > 5000:
                Path(out_img).write_bytes(raw)
                print(f"  ✓ 3D Character ({cname}) visual saved: {Path(out_img).name}")
                return str(out_img)
        except Exception as e:
            print(f"  ! AI visual retry {attempt+1}/3 ({e})")
            if "402" in str(e):
                break
            if "429" in str(e):
                time.sleep(4)
    # Graceful fallback: reuse previously fetched AI character image in same work folder if available
    prev_imgs = sorted(Path(out_img).parent.glob("ai_*.jpg"))
    if prev_imgs:
        print(f"  ↺ Reusing {prev_imgs[-1].name} due to Pollinations rate limit")
        return str(prev_imgs[-1])
    return None

def tts_piper(text, out_wav, model="hi_IN-pratham-medium"):
    raw_wav = Path(out_wav).with_name(Path(out_wav).stem + "_raw.wav")
    spoken = _phonetic_hi(text)
    # Use lighter Rohan model if downloaded, else Pratham with +9% pitch lift & clarity EQ (removes heavy "data speaker" bass)
    chosen = model
    subprocess.run(
        ["piper", "--model", chosen, "--length_scale", "0.90", "--output_file", str(raw_wav)],
        input=spoken.encode("utf-8"),
        check=True,
    )
    af = "aresample=22050,bass=g=2,loudnorm=I=-15:TP=-1.5:LRA=9"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw_wav, "-af", af, str(out_wav)])

def tts_edge(text, out_mp3, voice):
    import edge_tts
    asyncio.run(edge_tts.Communicate(text, voice).save(str(out_mp3)))


def tts_gtts(text, out_mp3):
    from gtts import gTTS
    gTTS(text=text, lang="hi").save(str(out_mp3))


def tts_test(text, out_wav):
    """Dry-run: quiet tone, no internet/model needed. Pipeline test ke liye."""
    dur = max(1.5, len(text.split()) / 2.6)
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=220:duration={dur:.2f}",
         "-af", "volume=0.05", "-ar", "44100", out_wav])


def synth(engine, text, base, ref, voice):
    if engine == "xtts":
        if not ref or not Path(ref).exists():
            raise RuntimeError("reference.wav nahi mila (Voice tab mein banao)")
        p = Path(str(base) + ".wav"); tts_xtts(text, p, ref)
    elif engine == "test":
        p = Path(str(base) + ".wav"); tts_test(text, p)
    else:
        p = Path(str(base) + ".mp3")
        if engine == "piper":
            p = base.with_suffix(".wav")
            try:
                tts_piper(text, p)
            except Exception as e:
                print(f"  ! piper fail ({e}); trying gemini-tts")
                try:
                    tts_gemini(text, p)
                except Exception as ge:
                    print(f"  ! gemini-tts fail ({ge}); gTTS fallback")
                    p = base.with_suffix(".mp3")
                    tts_gtts(text, p)
        elif engine == "gtts":
            tts_gtts(text, p)
        else:
            try:
                tts_edge(text, p, voice)
            except Exception as e:  # cloud IP par kabhi block hota hai
                print(f"  ! edge-tts fail ({e}); gTTS fallback")
                tts_gtts(text, p)
    return p


# ---------------- visuals ----------------
def font(size):
    for name in ["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def chart_box(mode):
    return (1190, 110, 1880, 640) if mode == "long" else (40, 1010, 1040, 1470)


def full_box(mode):
    return (150, 110, 1770, 830) if mode == "long" else (30, 230, 1050, 1350)


def make_chart(symbol, out_png, bw, bh):
    try:
        import yfinance as yf
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        df = yf.download(symbol, period="6mo", interval="1d", progress=False, auto_adjust=True)
        if df is None or df.empty:
            print(f"  ! {symbol}: data nahi mila, chart skip")
            return False
        close = df["Close"].squeeze().dropna()
        col = "#22c55e" if close.iloc[-1] >= close.iloc[0] else "#ef4444"
        fig, ax = plt.subplots(figsize=(bw / 100, bh / 100), dpi=100)
        fig.patch.set_facecolor("#0b1226"); ax.set_facecolor("#0b1226")
        ax.plot(close.index, close.values, color=col, linewidth=3)
        ax.fill_between(close.index, close.values, close.values.min(), color=col, alpha=0.15)
        ax.set_title(f"{LABELS.get(symbol, symbol)} | last close {close.iloc[-1]:,.0f} | as of {close.index[-1].date()}",
                     color="white", fontsize=15, pad=10)
        ax.tick_params(colors="#cbd5e1", labelsize=11)
        for s in ax.spines.values():
            s.set_color("#334155")
        ax.grid(alpha=0.15); fig.autofmt_xdate(); fig.tight_layout()
        fig.savefig(out_png, facecolor=fig.get_facecolor()); plt.close(fig)
        return True
    except Exception as e:
        print(f"  ! chart error ({symbol}): {e}")
        return False


def gradient(w, h):
    t = np.linspace(0, 1, h)[:, None, None]
    c0, c1 = np.array([8, 14, 32]), np.array([18, 36, 72])
    return Image.fromarray(np.repeat((c0 + (c1 - c0) * t).astype("uint8"), w, axis=1))


def load_host(path):
    im = Image.open(path)
    if im.mode == "RGBA":
        bg = Image.new("RGB", im.size, (12, 20, 40)); bg.paste(im, mask=im.split()[3]); return bg
    return im.convert("RGB")


def cover(img, w, h, cx=0.5, cy=0.0):
    iw, ih = img.size
    s = max(w / iw, h / ih)
    r = img.resize((int(iw * s) + 1, int(ih * s) + 1), Image.LANCZOS)
    x, y = int((r.width - w) * cx), int((r.height - h) * cy)
    return r.crop((x, y, x + w, y + h))


def bottom_shade(img, frac=0.38, maxa=205):
    w, h = img.size
    hh = int(h * frac)
    a = np.repeat(np.linspace(0, maxa, hh).astype("uint8")[:, None], w, axis=1)
    layer = Image.new("RGBA", (w, hh), (0, 0, 0, 255)); layer.putalpha(Image.fromarray(a))
    img.paste(layer, (0, h - hh), layer)


def paste_fit(img, pic, box, outline=True):
    x0, y0, x1, y1 = box
    p = pic.copy(); p.thumbnail((x1 - x0, y1 - y0))
    x, y = x0 + (x1 - x0 - p.width) // 2, y0 + (y1 - y0 - p.height) // 2
    img.paste(p, (x, y))
    if outline:
        ImageDraw.Draw(img).rectangle([x - 2, y - 2, x + p.width + 2, y + p.height + 2], outline=YELLOW, width=3)


def _draw_cinematic_bg(w, h, scene_idx=0):
    accents = [(0, 208, 156), (250, 204, 21), (56, 189, 248), (244, 63, 94)]
    acc = accents[scene_idx % len(accents)]
    img = gradient(w, h)
    d = ImageDraw.Draw(img)
    # Subtle financial grid
    for x in range(0, w, 90):
        d.line([(x, 0), (x, h)], fill=(18, 28, 54), width=1)
    for y in range(0, h, 90):
        d.line([(0, y), (w, y)], fill=(18, 28, 54), width=1)
    # Procedural cinematic candlestick silhouettes in background
    import random
    rng = random.Random(101 + scene_idx * 17)
    n_bars = 14 if w < h else 24
    step = w // (n_bars + 1)
    base_y = int(h * 0.62)
    for bi in range(1, n_bars + 1):
        cx = bi * step
        bh = rng.randint(60, 220)
        dy = rng.randint(-120, 120)
        up = rng.random() > 0.42
        col = (16, 75, 58) if up else (78, 24, 38)
        d.line([(cx, base_y + dy - bh // 2 - 40), (cx, base_y + dy + bh // 2 + 40)], fill=col, width=4)
        d.rectangle([cx - 14, base_y + dy - bh // 2, cx + 14, base_y + dy + bh // 2], fill=col)
    # Top glow bar
    d.rectangle([0, 0, w, 10], fill=acc)
    return img, acc


def make_frame(mode, layout, chart_png, host_path, out_png, headline="", stat="", scene_idx=0, total_scenes=1, ai_img_path=None):
    w, h = SIZES[mode]
    img, acc = _draw_cinematic_bg(w, h, scene_idx=scene_idx)
    if ai_img_path and Path(ai_img_path).exists():
        try:
            ai_im = cover(Image.open(ai_img_path).convert("RGB"), w, h, cx=0.5, cy=0.15)
            img = Image.blend(ai_im, img, 0.06)
        except Exception:
            pass
    d = ImageDraw.Draw(img)
    if chart_png:
        paste_fit(img, Image.open(chart_png).convert("RGB"), full_box(mode), outline=True)
    elif not ai_img_path:
        # Cinematic Visual AI Key-Point Card (only when no AI 3D character image is present)
        pad_x = 60 if mode == "short" else 160
        cy0 = int(h * 0.28) if mode == "short" else int(h * 0.22)
        cy1 = int(h * 0.68) if mode == "short" else int(h * 0.72)
        d.rounded_rectangle([pad_x, cy0, w - pad_x, cy1], radius=28, fill=(13, 21, 44), outline=acc, width=4)
        badge = f"KEY POINT {scene_idx + 1}/{max(1, total_scenes)}"
        bf = font(28)
        bw = d.textlength(badge, font=bf) + 42
        d.rounded_rectangle([pad_x + 36, cy0 + 34, pad_x + 36 + bw, cy0 + 84], radius=12, fill=acc)
        d.text((pad_x + 36 + bw / 2, cy0 + 59), badge, font=bf, fill=(10, 14, 28), anchor="mm")
        if stat:
            sf = font(68 if mode == "short" else 74)
            d.text((pad_x + 40, cy0 + 112), str(stat).upper()[:18], font=sf, fill=acc, stroke_width=4, stroke_fill=(0, 0, 0))
        rom = (headline if all(ord(c) < 128 for c in (headline or "")) else dev_to_roman(headline or "S DEEP Finance")).upper()
        words = rom.split()
        lines, cur = [], ""
        max_chars = 18 if mode == "short" else 34
        for wd in words:
            if len((cur + " " + wd).strip()) <= max_chars:
                cur = (cur + " " + wd).strip()
            else:
                if cur:
                    lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        hf = font(52 if mode == "short" else 58)
        ty = cy0 + (210 if stat else 130)
        for ln in lines[:4]:
            d.text((pad_x + 40, ty), ln, font=hf, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
            ty += 76
    bottom_shade(img, frac=0.28, maxa=190)
    d = ImageDraw.Draw(img)
    # Glassmorphism live data card overlay when AI 3D scene + stat are present
    if ai_img_path and stat:
        gx0 = 64
        gy0 = int(h * 0.68) if mode == "short" else int(h * 0.64)
        gx1, gy1 = min(w - 64, 600), gy0 + 140
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rounded_rectangle([gx0, gy0, gx1, gy1], radius=18, fill=(15, 20, 30, 215), outline=acc + (255,), width=3)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        d = ImageDraw.Draw(img)
        d.text((gx0 + 22, gy0 + 18), "MARKET SIGNAL", font=font(24), fill=acc)
        d.text((gx0 + 22, gy0 + 52), str(stat)[:22], font=font(44), fill=(255, 255, 255))
        if headline:
            d.text((gx0 + 22, gy0 + 108), str(headline)[:38], font=font(22), fill=(203, 213, 225))
    d.text((64, 72), "S DEEP", font=font(46), fill=YELLOW, stroke_width=3, stroke_fill=(0, 0, 0))
    if mode == "long":
        d.text((w - 40, 44), DISCLAIMER, font=font(24), fill=(203, 213, 225), anchor="ra", stroke_width=2, stroke_fill=(0, 0, 0))
    else:
        d.text((w // 2, h - 42), DISCLAIMER, font=font(26), fill=(203, 213, 225), anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
    # Top progress bar
    prog_w = int(w * (scene_idx + 1) / max(1, total_scenes))
    d.rectangle([0, 0, w, 12], fill=(24, 34, 64))
    d.rectangle([0, 0, prog_w, 12], fill=acc)
    img.save(out_png)


def card_clip(mode, title, sub, base):
    w, h = SIZES[mode]
    img = gradient(w, h); d = ImageDraw.Draw(img)
    tf = font(96 if mode == "long" else 68)
    words = str(title).split()
    lines, cur = [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=tf) <= w - 120:
            cur = t
        else:
            if cur: lines.append(cur)
            cur = wd
    if cur: lines.append(cur)
    yy = h // 2 - 40 - (len(lines[:3]) - 1) * 42
    for ln in lines[:3]:
        d.text((w // 2, yy), ln, font=tf, fill=YELLOW, anchor="mm")
        yy += 84
    d.text((w // 2, yy + 30), sub, font=font(40 if mode == "long" else 34), fill=(255, 255, 255), anchor="mm")
    png, clip = base.with_suffix(".png"), base.with_suffix(".mp4")
    img.save(png)
    run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", FPS, "-t", CARD, "-i", png,
         "-f", "lavfi", "-t", CARD, "-i", "anullsrc=r=44100:cl=stereo", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-r", FPS, "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-shortest", clip])
    return clip.name


THEMES = {"bullish": ((6, 38, 26), (34, 197, 94)), "gold": ((34, 24, 4), (250, 204, 21)),
          "alert": ((46, 8, 10), (239, 68, 68)), "blue": ((6, 20, 52), (59, 130, 246))}


def _fit_text(d, text, maxw, maxh):
    words = text.upper().split()
    for sz in range(150, 56, -6):
        f = font(sz); lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= maxw:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) <= 3 and all(d.textlength(l, font=f) <= maxw for l in lines) and len(lines) * sz * 1.08 <= maxh:
            return f, lines, sz
    return font(56), lines[:3], 56


def make_thumb(host_path, text, out_jpg, badge="S DEEP", theme="gold"):
    """1280x720 click-worthy thumbnail: big stroked headline, host face, glow, badge, rising arrow."""
    from PIL import ImageChops, ImageFilter
    W, H = 1280, 720
    bg0, acc = THEMES.get(theme, THEMES["gold"])
    img = Image.new("RGB", (W, H), bg0)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse([640, 40, 1260, 700], fill=tuple(int(c * 0.6) for c in acc))
    img = ImageChops.add(img, glow.filter(ImageFilter.GaussianBlur(110)))
    if host_path:
        host = load_host(host_path); iw, ih = host.size
        crop = host.crop((int(iw * 0.18), 0, int(iw * 0.80), int(ih * 0.80)))
        crop = crop.resize((int(crop.width * H / crop.height), H), Image.LANCZOS)
        x = W - crop.width + 40
        fade = np.ones((H, crop.width), dtype="float32") * 255
        fw = 170
        fade[:, :fw] = np.linspace(0, 255, fw)[None, :]
        img.paste(crop, (x, 0), Image.fromarray(fade.astype("uint8")))
    d = ImageDraw.Draw(img)
    # rising arrow motif (bottom-left)
    pts = [(50, 690), (200, 640), (300, 665), (470, 560), (560, 590), (700, 470)]
    if theme == "alert":  # girta hua arrow
        pts = [(x, 1160 - y) for x, y in pts]
    d.line(pts, fill=acc, width=10, joint="curve")
    ex, ey = pts[-1]; sg = 1 if theme != "alert" else -1
    d.polygon([(ex, ey), (ex - 50, ey + 8 * sg), (ex - 12, ey + 42 * sg)], fill=acc)
    # headline
    f, lines, sz = _fit_text(d, text or "S DEEP", 640, 430)
    y = 150 + (430 - len(lines) * sz * 1.08) / 2
    for i, ln in enumerate(lines):
        col = acc if i % 2 == 1 or len(lines) == 1 else (255, 255, 255)
        d.text((50, y), ln, font=f, fill=col, stroke_width=9, stroke_fill=(0, 0, 0))
        y += sz * 1.08
    # badge
    bf = font(40); bt = (badge or "S DEEP").upper()[:16]
    bw = d.textlength(bt, font=bf) + 50
    d.rounded_rectangle([48, 40, 48 + bw, 112], radius=16, fill=acc)
    d.text((48 + bw / 2, 76), bt, font=bf, fill=(0, 0, 0), anchor="mm")
    # brand + border
    d.text((W - 40, H - 36), "S DEEP", font=font(46), fill=(255, 255, 255), anchor="rm", stroke_width=5, stroke_fill=(0, 0, 0))
    d.rectangle([0, 0, W - 1, H - 1], outline=acc, width=8)
    img.save(out_jpg, quality=90)


# ---------------- captions ----------------

_CONS = {
    "क":"k","ख":"kh","ग":"g","घ":"gh","ङ":"n","च":"ch","छ":"chh","ज":"j","झ":"jh","ञ":"n",
    "ट":"t","ठ":"th","ड":"d","ढ":"dh","ण":"n","त":"t","थ":"th","द":"d","ध":"dh","न":"n",
    "प":"p","फ":"ph","ब":"b","भ":"bh","म":"m","य":"y","र":"r","ल":"l","व":"v",
    "श":"sh","ष":"sh","स":"s","ह":"h","क़":"q","ख़":"kh","ग़":"gh","ज़":"z","ड़":"r","ढ़":"rh","फ़":"f",
}
_VOW_IND = {
    "अ":"a","आ":"aa","इ":"i","ई":"ee","उ":"u","ऊ":"oo","ऋ":"ri","ए":"e","ऐ":"ai","ओ":"o","औ":"au","अं":"am","अः":"ah",
}
_MATRA = {
    "ा":"a","ि":"i","ी":"ee","ु":"u","ू":"oo","ृ":"ri","े":"e","ै":"ai","ो":"o","ौ":"au","ं":"n","ँ":"n","ः":"h","्":"",
}
_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_HI_POWER = {"SEBI","RBI","NIFTY","SENSEX","BANK","CRORE","LAKH","IPO","GDP","FII","DII","TRAINING","NETWORK","RECORD","ALERT","BREAKING","REPORT","MARKET","PROFIT","LOSS","HIGH","LOW","RATE","EMI","FREE","GOVERNANCE","CORPORATE","INVESTMENT","BADI","KHABAR","SHURU"}

def dev_to_roman(text):
    text = text.translate(_DIGITS)
    out = []
    words = text.split()
    for w in words:
        if all(ord(c) < 128 for c in w):
            out.append(w)
            continue
        res, i, n = [], 0, len(w)
        while i < n:
            ch = w[i]
            if ch in _VOW_IND:
                res.append(_VOW_IND[ch])
            elif ch in _CONS:
                c_rom = _CONS[ch]
                nxt = w[i + 1] if i + 1 < n else ""
                if nxt == "़" and i + 2 < n:
                    c_rom = _CONS.get(ch + nxt, c_rom)
                    i += 1
                    nxt = w[i + 1] if i + 1 < n else ""
                if nxt in _MATRA:
                    res.append(c_rom + _MATRA[nxt])
                    i += 1
                elif nxt == "्":
                    res.append(c_rom)
                    i += 1
                else:
                    res.append(c_rom + ("a" if i + 1 < n and w[i + 1] in _CONS else ""))
            elif ch in _MATRA:
                res.append(_MATRA[ch])
            else:
                res.append(ch)
            i += 1
        out.append("".join(res))
    return " ".join(out)

def ass_time(t):
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"

def highlight_ass_line(line, dur_sec=2.5):
    rom = dev_to_roman(line)
    words = rom.split()
    if not words:
        return ""
    total_cs = max(20, int(round(dur_sec * 100)))
    weights = [max(1, len(w)) for w in words]
    tw = sum(weights)
    parts = []
    for w, wt in zip(words, weights):
        k_cs = max(8, int(round(total_cs * wt / tw)))
        clean = re.sub(r"[^A-Za-z0-9%₹]", "", w).upper()
        if clean in _HI_POWER or any(ch.isdigit() for ch in w) or "%" in w or "₹" in w:
            parts.append(rf"{{\k{k_cs}\c&H00D4FF&\b1}}{w.upper()}{{\c&HFFFFFF&\b1}}")
        else:
            parts.append(rf"{{\k{k_cs}}}{w}")
    return " ".join(parts)

def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def caption_lines(text, per):
    words = text.split()
    return [" ".join(words[i:i + per]) for i in range(0, len(words), per)] or [text]



def fetch_pexels_broll(query, out_mp4):
    """Optional free Pexels HD stock B-roll fallback if PEXELS_API_KEY is set."""
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return None
    try:
        import urllib.request, urllib.parse
        req = urllib.request.Request(
            f"https://api.pexels.com/videos/search?query={urllib.parse.quote(query[:60])}&per_page=1&orientation=landscape",
            headers={"Authorization": key, "User-Agent": "S-DEEP-V5/1.0"}
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        vids = data.get("videos") or []
        if vids:
            files = sorted(vids[0].get("video_files") or [], key=lambda x: x.get("width", 0), reverse=True)
            if files and files[0].get("link"):
                with urllib.request.urlopen(files[0]["link"], timeout=45) as vr:
                    Path(out_mp4).write_bytes(vr.read())
                return str(out_mp4)
    except Exception:
        pass
    return None


def _gen_pop_sfx(out_wav):
    """Synthesize a clean subtle pop/chime SFX using ffmpeg lavfi (100% free)."""
    try:
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", "0.18",
            "-i", "sine=frequency=880:sample_rate=44100",
            "-af", "afade=t=in:st=0:d=0.02,afade=t=out:st=0.05:d=0.13,volume=0.22",
            str(out_wav)
        ])
        return str(out_wav)
    except Exception:
        return None


def extract_short_from_long(long_mp4, out_short_mp4, start_sec=15, dur=45):
    """Auto-cut a 45s 9:16 Short (1080x1920) from a finished 16:9 Long video."""
    try:
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-ss", str(start_sec), "-t", str(dur),
            "-i", str(long_mp4),
            "-vf", "scale=1920:1080,crop=608:1080:(1920-608)/2:0,scale=1080:1920",
            "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-c:a", "aac", "-b:a", "192k",
            str(out_short_mp4)
        ])
        return True
    except Exception:
        return False

# ---------------- main renderer ----------------
def render_video(cfg, slug, out_dir, engine="piper", ref=None, voice="hi-IN-MadhurNeural",
                 host=None, music=None, intro=True, log=print):
    mode = cfg.get("mode", "short")
    w, h = SIZES[mode]
    out_dir = Path(out_dir)
    work = out_dir / f"{slug}_work"
    work.mkdir(parents=True, exist_ok=True)
    clips, srt, t, n, chapters = [], [], 0.0, 1, []
    if intro:
        clips.append(card_clip(mode, (cfg.get("title") or "S DEEP")[:26], cfg.get("subtitle") or "S DEEP | Educational & Facts", work / "intro")); t += CARD
    charts, frames, scenes = {}, {}, cfg["scenes"]
    for i, sc in enumerate(scenes):
        log(f"[{slug}] scene {i + 1}/{len(scenes)}")
        if sc.get("chapter"):
            chapters.append([round(t, 1) if chapters else 0.0, sc["chapter"]])
        if engine == "heygen":
            from avatar_provider import render_scene
            avatar_clip = work / f"avatar_scene{i}.mp4"
            ratio = "9:16" if mode == "short" else "16:9"
            render_scene(
                sc["text"], avatar_clip, aspect_ratio=ratio,
                title=cfg.get("title", "S DEEP"),
                motion_prompt=os.environ.get(
                    "HEYGEN_MOTION_PROMPT",
                    "Speak naturally to camera with subtle head movement, warm expression and restrained hand gestures."
                ),
                engine_type=os.environ.get("HEYGEN_ENGINE", "heygen-avatar-6"),
            )
            # Normalize provider output so concat demuxer sees identical dimensions/codecs
            # across scenes, regardless of the provider's internal encoding profile.
            normalized_clip = work / f"clip{i}.mp4"
            run([
                "ffmpeg", "-y", "-loglevel", "error", "-i", avatar_clip,
                "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                "-r", FPS, "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                "-ar", "44100", "-ac", "2", "-movflags", "+faststart", normalized_clip
            ])
            # Provider returns a finished talking-head clip with its own synchronized audio.
            dur = media_duration(normalized_clip)
            clips.append(normalized_clip.name)
            lines = caption_lines(sc.get("caption") or sc["text"], 5 if mode == "short" else 8)
            weights = [len(l) for l in lines]; tw, tt = sum(weights), t
            for l, wt in zip(lines, weights):
                d_ = dur * wt / tw
                srt.append(f"{n}\n{srt_time(tt)} --> {srt_time(tt + d_)}\n{l}\n"); n += 1; tt += d_
            t += dur
            continue
        audio = synth(engine, sc["text"], work / f"a{i}", ref, voice)
        dur = media_duration(audio)
        sym = sc.get("chart")
        layout = sc.get("layout") or ("host_chart" if sym else "host")
        chart_png = None
        if sym:
            key = (sym, layout)
            if key not in charts:
                b = full_box(mode) if layout == "chart_full" else chart_box(mode)
                p = work / f"chart{len(charts)}.png"
                charts[key] = p if make_chart(sym, p, b[2] - b[0], b[3] - b[1]) else None
            chart_png = charts[key]
            if chart_png is None:
                layout = "host"
        ai_img = None
        if sc.get("ai_image_path") and Path(sc["ai_image_path"]).exists():
            ai_img = Path(sc["ai_image_path"])
        elif engine != "test" and layout != "chart_full":
            ai_img = fetch_ai_visual(sc.get("visual_prompt") or sc.get("headline") or "", work / f"ai_{i}.jpg", w, h, scene_idx=i, scene_text=sc.get("text", ""))
        fk = (i, layout, str(chart_png), str(ai_img))
        if fk not in frames:
            fp = work / f"frame{len(frames)}.png"
            make_frame(mode, layout, chart_png, None, fp, headline=sc.get("headline") or sc.get("caption") or sc["text"][:80], stat=sc.get("stat", ""), scene_idx=i, total_scenes=len(scenes), ai_img_path=ai_img)
            frames[fk] = fp
        total = dur + PAD
        clip = work / f"clip{i}.mp4"
        if os.environ.get("STYLE", "2d").lower() == "2d" and not sc.get("ai_image_path") and not chart_png:
            try:
                from motion_2d_engine import render_2d_scene_clip
                render_2d_scene_clip(sc, audio, dur, PAD, clip, mode=mode, scene_idx=i, total_scenes=len(scenes))
                clips.append(clip.name)
                lines = caption_lines(sc.get("caption") or sc["text"], 5 if mode == "short" else 8)
                weights = [len(l) for l in lines]; tw, tt = sum(weights), t
                for l, wt in zip(lines, weights):
                    d_ = dur * wt / tw
                    srt.append(f"{n}\n{srt_time(tt)} --> {srt_time(tt + d_)}\n{l}\n"); n += 1; tt += d_
                t += total
                continue
            except Exception as _e2d:
                log(f"[{slug}] 2D fallback to standard frame: {_e2d}")
        n_frames = max(1, int(round(total * int(FPS))))
        # Dynamic motion-image camera choreography (alternating push-in, pan-right, zoom-out, pan-left)
        _m = i % 4
        if _m == 0:
            zp = f"scale=iw*1.16:ih*1.16,zoompan=z='min(zoom+0.0018,1.16)':d={n_frames}:x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*0.25':s={w}x{h}:fps={FPS}"
        elif _m == 1:
            zp = f"scale=iw*1.18:ih*1.18,zoompan=z='1.12':d={n_frames}:x='(iw-iw/zoom)*on/{max(1,n_frames)}':y='(ih-ih/zoom)*0.25':s={w}x{h}:fps={FPS}"
        elif _m == 2:
            zp = f"scale=iw*1.16:ih*1.16,zoompan=z='max(1.15-0.0016*on,1.0)':d={n_frames}:x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*0.25':s={w}x{h}:fps={FPS}"
        else:
            zp = f"scale=iw*1.18:ih*1.18,zoompan=z='1.12':d={n_frames}:x='(iw-iw/zoom)*(1-on/{max(1,n_frames)})':y='(ih-ih/zoom)*0.25':s={w}x{h}:fps={FPS}"
        run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", FPS, "-i", frames[fk], "-i", audio,
             "-vf", zp, "-af", f"apad=pad_dur={PAD}", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "fast",
             "-pix_fmt", "yuv420p", "-r", FPS, "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", clip])
        clips.append(clip.name)
        lines = caption_lines(sc["text"], 5 if mode == "short" else 8)
        weights = [len(l) for l in lines]; tw, tt = sum(weights), t
        for l, wt in zip(lines, weights):
            d_ = dur * wt / tw
            srt.append(f"{n}\n{srt_time(tt)} --> {srt_time(tt + d_)}\n{l}\n"); n += 1; tt += d_
        t += total
    if intro:
        clips.append(card_clip(mode, "Like | Subscribe", "@sdeepworldwide", work / "outro"))

    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {w}",
        f"PlayResY: {h}",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,DejaVu Sans,{46 if mode == 'short' else 42},&H00FFFFFF,&H0000D4FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,1,2,40,40,{120 if mode == 'short' else 55},1",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for block in srt:
        parts = block.strip().splitlines()
        if len(parts) >= 3 and "-->" in parts[1]:
            st_s, en_s = [x.strip().replace(",", ".") for x in parts[1].split("-->")]
            st_sec = sum(float(x) * m for x, m in zip(st_s.split(":"), (3600, 60, 1)))
            en_sec = sum(float(x) * m for x, m in zip(en_s.split(":"), (3600, 60, 1)))
            ass_lines.append(f"Dialogue: 0,{ass_time(st_sec)},{ass_time(en_sec)},Default,,0,0,0,,{highlight_ass_line(' '.join(parts[2:]), max(0.5, en_sec - st_sec))}")
    (work / "subs.ass").write_text("\n".join(ass_lines), encoding="utf-8")
    (work / "subs.srt").write_text("\n".join(srt), encoding="utf-8")
    (work / "chapters.json").write_text(json.dumps(chapters, ensure_ascii=False), encoding="utf-8")
    (out_dir / f"{slug}.srt").write_text("\n".join(srt), encoding="utf-8")
    (work / "list.txt").write_text("".join(f"file '{c}'\n" for c in clips), encoding="utf-8")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy",
         "joined.mp4"], cwd=work)

    vf = "subtitles=subs.ass"
    out = (out_dir / f"{slug}.mp4").resolve()
    enc = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", FPS,
           "-c:a", "aac", "-b:a", "192k"]
    if music and Path(music).exists():
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", "joined.mp4", "-stream_loop", "-1", "-i",
             Path(music).resolve(), "-filter_complex",
             f"[0:v]{vf}[v];[1:a]volume=0.10[m];[m][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=50:release=300[duck];[0:a][duck]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.0:LRA=7[a]",
             "-map", "[v]", "-map", "[a]", *enc, out], cwd=work)
    else:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", "5", "-i", "sine=frequency=110:sample_rate=44100", "-af", "volume=0.025,lowpass=f=220", "ambient.wav"], cwd=work)
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", "joined.mp4", "-stream_loop", "-1", "-i", "ambient.wav",
             "-filter_complex", f"[0:v]{vf}[v];[1:a][0:a]sidechaincompress=threshold=0.03:ratio=5:attack=50:release=300[duck];[0:a][duck]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.0:LRA=7[a]",
             "-map", "[v]", "-map", "[a]", *enc, out], cwd=work)

    # V5: Auto YouTube chapters, pinned comment, and Long-to-Short auto cut
    if chapters:
        ch_lines = []
        for ts, lbl in chapters:
            mm, ss = divmod(int(ts), 60)
            ch_lines.append(f"{mm:02d}:{ss:02d} {lbl}")
        (out_dir / f"{slug}_chapters.txt").write_text("\n".join(ch_lines), encoding="utf-8")
    srcs = "\n".join(cfg.get("sources") or [])
    pinned = f"Aapka is par kya view hai? Comment mein zaroor batayein!\n\nSources:\n{srcs}" if srcs else "Aapka is par kya view hai? Comment mein zaroor batayein!"
    (out_dir / f"{slug}_pinned_comment.txt").write_text(pinned, encoding="utf-8")
    if mode == "long" and media_duration(out) > 60:
        extract_short_from_long(out, out_dir / f"{slug}_auto_short.mp4", start_sec=15, dur=45)
    final = media_duration(out)
    msg = f"DONE {out.name} ({final / 60:.1f} min, {w}x{h}, {FPS}fps)"
    if mode == "long" and not 18 * 60 <= final <= 22 * 60:
        msg += "  ! 18-22 min target se bahar"
    if mode == "short" and final > 180:
        msg += "  ! 3 min se lamba (Short nahi ginega)"
    log(msg)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("--engine", choices=["xtts", "edge", "gtts", "test", "heygen"], default="piper")
    ap.add_argument("--ref"); ap.add_argument("--voice", default="hi-IN-MadhurNeural")
    ap.add_argument("--host"); ap.add_argument("--music"); ap.add_argument("--out", default="out")
    a = ap.parse_args()
    render_video(json.loads(Path(a.script).read_text(encoding="utf-8")), Path(a.script).stem, a.out,
                 a.engine, a.ref, a.voice, a.host, a.music)