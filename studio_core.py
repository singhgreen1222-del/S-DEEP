"""Kahani Auto core: script (Gemini) -> images -> Hindi voice (edge-tts) -> zoom/pan clips -> final mp4."""
import asyncio, base64, json, os, subprocess, time, urllib.parse
import requests

TEXT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
IMG_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
API = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


def retry(fn, tries=3, wait=3):
    for i in range(tries):
        try:
            return fn()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(wait * (i + 1))


def write_script(topic, n, key, style):
    prompt = (
        f"Write an ORIGINAL Hindi folk-style moral story on this topic: {topic}\n"
        f"Exactly {n} scenes. For each scene give: 'narration' (Hindi, Devanagari, 1-2 short sentences, spoken style) and "
        f"'image_prompt' (English, {style}). In EVERY image_prompt re-describe the main characters the same way "
        f"(age, clothes, colours) so they look consistent. No text, logos or watermarks in images.\n"
        'Return JSON only: {"title": "...", "scenes": [{"narration": "...", "image_prompt": "..."}]}'
    )
    def call():
        r = requests.post(API.format(TEXT_MODEL), params={"key": key}, timeout=120, json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}})
        r.raise_for_status()
        return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
    d = retry(call)
    return d["title"], d["scenes"]


def gen_image(prompt, path, provider, key, W, H, seed=1):
    def call():
        if provider == "gemini":
            r = requests.post(API.format(IMG_MODEL), params={"key": key}, timeout=180, json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}})
            r.raise_for_status()
            for p in r.json()["candidates"][0]["content"]["parts"]:
                if "inlineData" in p:
                    open(path, "wb").write(base64.b64decode(p["inlineData"]["data"]))
                    return
            raise RuntimeError("Gemini ne image nahi di")
        url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
        r = requests.get(url, params={"width": W, "height": H, "seed": seed, "nologo": "true"}, timeout=240)
        r.raise_for_status()
        open(path, "wb").write(r.content)
    retry(call)


def tts(text, voice, path):
    import edge_tts
    retry(lambda: asyncio.run(edge_tts.Communicate(text, voice).save(path)))


def run(cmd, cwd=None):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if p.returncode:
        raise RuntimeError(p.stderr[-800:])
    return p.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).strip())


def render_scene(img, audio, out, W, H, idx):
    d = duration(audio) + 0.4
    frames = max(1, int(d * 30))
    inc = 0.25 / frames
    z = f"min(1+{inc}*on,1.25)" if idx % 2 == 0 else f"max(1.25-{inc}*on,1.0)"
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps=30,format=yuv420p")
    run(["ffmpeg", "-y", "-i", img, "-i", audio, "-vf", vf, "-af", "apad", "-t", f"{d:.2f}",
         "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-ar", "44100", "-ac", "2", out])
    return d


def srt_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h:02}:{m:02}:{int(s):02},{int((s % 1) * 1000):03}"


def make_video(scenes, outdir, W, H, voice, provider, key, burn=False, progress=lambda p, m: None):
    os.makedirs(outdir, exist_ok=True)
    clips, srt, t0 = [], [], 0.0
    n = len(scenes)
    for i, s in enumerate(scenes):
        progress(i / n, f"Scene {i+1}/{n}: photo")
        img, aud, clip = (os.path.join(outdir, f"{i:02}{e}") for e in (".jpg", ".mp3", ".mp4"))
        if not os.path.exists(img):
            gen_image(s["image_prompt"], img, provider, key, W, H, seed=i + 7)
        progress(i / n + .3 / n, f"Scene {i+1}/{n}: awaaz")
        tts(s["narration"], voice, aud)
        progress(i / n + .6 / n, f"Scene {i+1}/{n}: clip")
        d = render_scene(img, aud, clip, W, H, i)
        srt.append(f"{i+1}\n{srt_time(t0)} --> {srt_time(t0+d-0.1)}\n{s['narration']}\n")
        t0 += d
        clips.append(clip)
    lst = os.path.join(outdir, "list.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(c)}'\n" for c in clips))
    final = os.path.join(outdir, "final.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", final])
    open(os.path.join(outdir, "sub.srt"), "w", encoding="utf-8").write("\n".join(srt))
    if burn:
        try:
            run(["ffmpeg", "-y", "-i", "final.mp4", "-vf",
                 "subtitles=sub.srt:force_style='FontName=Noto Sans Devanagari,Fontsize=16,Outline=2,Alignment=2,MarginV=50'",
                 "-c:a", "copy", "final_sub.mp4"], cwd=outdir)
            final = os.path.join(outdir, "final_sub.mp4")
        except Exception:
            pass
    progress(1.0, "Video taiyar")
    return final, os.path.join(outdir, "sub.srt")
