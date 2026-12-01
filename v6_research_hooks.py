#!/usr/bin/env python3
"""
S DEEP V6 - Stage 1: Research, Outlier Finder & Hook Bank (100% Free)
Uses YouTube Data API v3 (free quota) + official RBI/SEBI RSS feeds.
"""
import json
import os
import statistics
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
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


def fetch_rss_topics(feeds: list[str], limit_per_feed: int = 5) -> list[dict]:
    items = []
    for url in feeds:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "S-DEEP-V6/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:limit_per_feed]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                if title:
                    items.append({
                        "title": title,
                        "source_url": link,
                        "pub_date": pub_date,
                        "fetched_at": datetime.now(timezone.utc).isoformat(),
                    })
        except Exception as exc:
            print(f"[warn] RSS fetch skipped for {url}: {exc}")
    return items


def find_youtube_outliers(api_key: str, query: str = "Nifty RBI SEBI share market shorts", multiplier: float = 3.0) -> list[dict]:
    if not api_key:
        print("[info] YT_API_KEY not set; skipping YouTube outlier scan.")
        return []
    try:
        params = urllib.parse.urlencode({
            "part": "snippet",
            "q": query,
            "type": "video",
            "videoDuration": "short",
            "order": "viewCount",
            "maxResults": 12,
            "regionCode": "IN",
            "key": api_key,
        })
        search_url = f"https://www.googleapis.com/youtube/v3/search?{params}"
        with urllib.request.urlopen(search_url, timeout=15) as resp:
            search_data = json.loads(resp.read().decode("utf-8"))

        video_ids = [it["id"]["videoId"] for it in search_data.get("items", []) if it.get("id", {}).get("videoId")]
        if not video_ids:
            return []

        stats_params = urllib.parse.urlencode({
            "part": "statistics,snippet",
            "id": ",".join(video_ids),
            "key": api_key,
        })
        stats_url = f"https://www.googleapis.com/youtube/v3/videos?{stats_params}"
        with urllib.request.urlopen(stats_url, timeout=15) as resp:
            stats_data = json.loads(resp.read().decode("utf-8"))

        videos = []
        for v in stats_data.get("items", []):
            views = int(v.get("statistics", {}).get("viewCount", 0))
            videos.append({
                "video_id": v["id"],
                "title": v["snippet"]["title"],
                "channel": v["snippet"]["channelTitle"],
                "views": views,
                "url": f"https://www.youtube.com/shorts/{v['id']}",
            })

        if not videos:
            return []
        median_views = max(1, statistics.median(v["views"] for v in videos))
        outliers = []
        for v in videos:
            ratio = round(v["views"] / median_views, 2)
            if ratio >= multiplier:
                v["outlier_ratio"] = ratio
                outliers.append(v)
        return sorted(outliers, key=lambda x: x["views"], reverse=True)
    except Exception as exc:
        print(f"[warn] YouTube outlier scan error: {exc}")
        return []


def update_hook_bank(outliers: list[dict]) -> list[dict]:
    bank_path = DATA_DIR / "hook-bank.json"
    bank = load_json(bank_path, [])
    existing_ids = {h.get("video_id") for h in bank}
    for out in outliers:
        if out["video_id"] not in existing_ids:
            bank.append({
                "video_id": out["video_id"],
                "hook_title": out["title"],
                "channel": out["channel"],
                "views": out["views"],
                "outlier_ratio": out["outlier_ratio"],
                "url": out["url"],
                "saved_at": datetime.now(timezone.utc).isoformat(),
            })
    save_json(bank_path, bank[-100:])
    return bank


EVERGREEN_PILLAR_TOPICS = {
    "Mutual Funds & SIP": {
        "title": "SIP Step-Up vs Normal SIP: ₹5,000/month se 15 saal mein kitna farq padta hai?",
        "source_url": "https://www.amfiindia.com/",
        "pub_date": "evergreen"
    },
    "FD & Debt Safety": {
        "title": "Bank FD vs Liquid Fund: Tax, Lock-in aur DICGC ₹5 Lakh Insurance rule samjhein",
        "source_url": "https://www.dicgc.org.in/",
        "pub_date": "evergreen"
    },
    "Insurance & Risk": {
        "title": "Term Insurance vs Endowment Policy: Sahi cover aur claim settlement ratio kaise check karein?",
        "source_url": "https://irdai.gov.in/",
        "pub_date": "evergreen"
    },
    "Financial Literacy": {
        "title": "6-Month Emergency Fund kahan rakhein: Savings Account, Sweep-in FD ya Liquid Fund?",
        "source_url": "https://www.rbi.org.in/",
        "pub_date": "evergreen"
    }
}

def pick_next_topic(rss_items: list[dict], config: dict = None) -> dict:
    content_map_path = DATA_DIR / "content-map.json"
    lessons_path = DATA_DIR / "lessons.json"
    made = set(load_json(content_map_path, []))
    lessons = load_json(lessons_path, [])

    chosen = None
    for item in rss_items:
        if item["title"] not in made:
            chosen = item
            break

    pillars = (config or {}).get("research", {}).get("contentPillars", [])
    pillar_state_path = DATA_DIR / "pillar_state.json"
    p_idx = 0
    if pillars:
        if pillar_state_path.exists():
            try:
                p_idx = (json.loads(pillar_state_path.read_text(encoding="utf-8")).get("index", -1) + 1) % len(pillars)
            except Exception:
                p_idx = 0
        active_pillar = pillars[p_idx]["name"]
        save_json(pillar_state_path, {"index": p_idx, "pillar": active_pillar})
    else:
        active_pillar = "Share Market & RBI/SEBI"

    if active_pillar in EVERGREEN_PILLAR_TOPICS and EVERGREEN_PILLAR_TOPICS[active_pillar]["title"] not in made:
        chosen = EVERGREEN_PILLAR_TOPICS[active_pillar]
    elif not chosen:
        chosen = {
            "title": "Indian Market & RBI/SEBI Key Update",
            "source_url": "https://www.rbi.org.in/",
            "pub_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        }

    return {
        "topic": chosen,
        "active_lessons_count": len(lessons),
        "recent_lessons": lessons[-3:],
    }


def run_stage1(config: dict) -> dict:
    yt_key = os.getenv("YT_API_KEY", "").strip()
    rss_feeds = config.get("research", {}).get("rssFeeds", [])
    multiplier = float(config.get("research", {}).get("outlierMultiplier", 3.0))

    rss_items = fetch_rss_topics(rss_feeds)
    pillars = config.get("research", {}).get("contentPillars", [])
    query = pillars[0]["query"] if pillars else "Nifty RBI SEBI share market shorts"
    if (DATA_DIR / "pillar_state.json").exists():
        try:
            idx = json.loads((DATA_DIR / "pillar_state.json").read_text(encoding="utf-8")).get("index", 0)
            if pillars:
                query = pillars[(idx + 1) % len(pillars)]["query"]
        except Exception:
            pass
    outliers = find_youtube_outliers(yt_key, query=query, multiplier=multiplier)
    hook_bank = update_hook_bank(outliers)
    strategy = pick_next_topic(rss_items, config)

    result = {
        "stage": "research_and_strategy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "rss_count": len(rss_items),
        "outliers_found": len(outliers),
        "hook_bank_total": len(hook_bank),
        "selected_strategy": strategy,
    }
    save_json(DATA_DIR / "v6_stage1_latest.json", result)
    print(f"[Stage 1] RSS={len(rss_items)} Outliers={len(outliers)} Topic='{strategy['topic']['title']}'")
    return result


if __name__ == "__main__":
    cfg = load_json(Path("v6_config.json"), {})
    run_stage1(cfg)
