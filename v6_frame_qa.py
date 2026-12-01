#!/usr/bin/env python3
"""
S DEEP V6 - Stage 3: Contact Sheet & Audio/Frame QA (100% Free via FFmpeg)
Generates a 3x3 contact sheet and verifies audio loudness (-14 LUFS) & video integrity.
"""
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


def generate_contact_sheet(video_path: Path, out_jpg: Path) -> bool:
    if not video_path.exists():
        print(f"[warn] Video not found for contact sheet: {video_path}")
        return False
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-vf", "select='not(mod(n,45))',scale=360:640,tile=3x3",
        "-frames:v", "1", str(out_jpg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0 and out_jpg.exists()


def check_audio_loudness(video_path: Path) -> dict:
    if not video_path.exists():
        return {"ok": False, "reason": "missing_video"}
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-af", "ebur128=framelog=verbose",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    m = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", res.stderr)
    lufs = float(m.group(1)) if m else None
    return {
        "ok": lufs is not None and -18.0 <= lufs <= -10.0,
        "integrated_lufs": lufs,
    }


def run_stage3_qa(video_path: Path) -> dict:
    contact_jpg = DATA_DIR / f"{video_path.stem}_contact_sheet.jpg"
    sheet_ok = generate_contact_sheet(video_path, contact_jpg)
    audio = check_audio_loudness(video_path)
    report = {
        "stage": "frame_and_audio_qa",
        "video": str(video_path),
        "contact_sheet": str(contact_jpg) if sheet_ok else None,
        "contact_sheet_ok": sheet_ok,
        "audio": audio,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    (DATA_DIR / "v6_stage3_qa_latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[Stage 3 QA] ContactSheet={sheet_ok} LUFS={audio.get('integrated_lufs')}")
    return report


if __name__ == "__main__":
    run_stage3_qa(Path("output/latest_short.mp4"))
