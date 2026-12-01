#!/usr/bin/env python3
"""
S DEEP V6 - Stage 5: Post-Publish Loop (100% Free)
- Drafts Hinglish replies to comments into data/reply-drafts.json (safe autoPost: false default)
- Evaluates Day+3 video performance vs channel median:
  - Hit (>= 3x): queues 3 remix hooks in data/remix-queue.json
  - Flop (<= 0.5x): saves rule in data/lessons.json
"""
import json
import os
import statistics
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


def load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def draft_comment_replies(video_id: str, config: dict) -> list[dict]:
    api_key = os.getenv("YT_API_KEY", "").strip()
    if not api_key or not video_id:
        return []

    keywords = [k.upper() for k in config.get("reply", {}).get("guideKeywords", ["GUIDE", "LINK"])]
    guide_link = config.get("reply", {}).get("guideLink", "https://youtube.com/@sdeepworldwide")
    drafts = load_json(DATA_DIR / "reply-drafts.json", [])
    seen_ids = {d.get("comment_id") for d in drafts}

    try:
        params = urllib.parse.urlencode({
            "part": "snippet",
            "videoId": video_id,
            "maxResults": 15,
            "key": api_key,
        })
        url = f"https://www.googleapis.com/youtube/v3/commentThreads?{params}"
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        for item in data.get("items", []):
            top = item["snippet"]["topLevelComment"]
            cid = top["id"]
            if cid in seen_ids:
                continue
            text = top["snippet"]["textDisplay"]
            author = top["snippet"]["authorDisplayName"]
            upper = text.upper()
            if any(kw in upper for kw in keywords):
                reply_text = f"Dhanyavaad {author}! Educational data aur updates yahan dekh sakte hain: {guide_link} (Educational only, not investment advice)."
            else:
                reply_text = f"Shukriya {author} ji! Apna feedback zaroor batayein — agla topic kis par chahiye?"
            drafts.append({
                "comment_id": cid,
                "video_id": video_id,
                "author": author,
                "comment": text,
                "draft_reply": reply_text,
                "status": "draft",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        save_json(DATA_DIR / "reply-drafts.json", drafts[-100:])
    except Exception as exc:
        print(f"[warn] Comment draft error: {exc}")
    return drafts


def evaluate_day3_performance(published_records: list[dict], config: dict) -> dict:
    if not published_records:
        return {"evaluated": 0, "hits": 0, "flops": 0}

    hit_mult = float(config.get("research", {}).get("outlierMultiplier", 3.0))
    flop_mult = float(config.get("research", {}).get("flopMultiplier", 0.5))
    views_list = [max(1, int(r.get("views", 0))) for r in published_records]
    median_views = max(1, statistics.median(views_list))

    remix_queue = load_json(DATA_DIR / "remix-queue.json", [])
    lessons = load_json(DATA_DIR / "lessons.json", [])
    hits, flops = 0, 0

    for rec in published_records:
        ratio = round(rec.get("views", 0) / median_views, 2)
        if ratio >= hit_mult:
            hits += 1
            remix_queue.append({
                "source_title": rec.get("title"),
                "ratio": ratio,
                "remix_hooks": [
                    f"Part 2: {rec.get('title')} ka hidden data jo sabne miss kiya",
                    f"30 seconds mein samjhein: {rec.get('title')} aapke portfolio par kya asar dalega",
                    f"Kya {rec.get('title')} agle hafte bhi chalega? Real RBI/SEBI numbers",
                ],
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        elif ratio <= flop_mult:
            flops += 1
            lessons.append({
                "source_title": rec.get("title"),
                "style": rec.get("style", "unknown"),
                "ratio": ratio,
                "rule": f"Avoid weak opening or low-urgency framing like '{rec.get('title')}' (ratio {ratio}x).",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })

    save_json(DATA_DIR / "remix-queue.json", remix_queue[-50:])
    save_json(DATA_DIR / "lessons.json", lessons[-50:])
    return {"evaluated": len(published_records), "hits": hits, "flops": flops, "median_views": median_views}


def run_stage5(config: dict) -> dict:
    published = load_json(DATA_DIR / "published_history.json", [])
    latest_vid = published[-1]["video_id"] if published else ""
    drafts = draft_comment_replies(latest_vid, config)
    eval_res = evaluate_day3_performance(published, config)
    summary = {
        "stage": "post_publish_loop",
        "reply_drafts_total": len(drafts),
        "analytics_eval": eval_res,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    save_json(DATA_DIR / "v6_stage5_latest.json", summary)
    print(f"[Stage 5] Drafts={len(drafts)} Evaluated={eval_res['evaluated']} Hits={eval_res['hits']} Flops={eval_res['flops']}")
    return summary
