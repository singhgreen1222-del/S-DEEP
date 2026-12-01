#!/usr/bin/env python3
"""
S DEEP V6 Orchestrator CLI (100% Free)
Ties V6 autonomous stages around existing pipeline.py & make_video.py without modifying pipeline.py.
Commands: plan | run | qa | approve <ep> | tick | status
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from v6_research_hooks import run_stage1
from v6_factcheck_style import run_stage2
from v6_frame_qa import run_stage3_qa
from v6_telegram_approval import send_telegram_approval, approve_local
from v6_post_publish import run_stage5


def load_config() -> dict:
    p = Path("v6_config.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def cmd_plan(cfg: dict):
    s1 = run_stage1(cfg)
    topic = s1["selected_strategy"]["topic"]
    run_stage2(Path("data/latest_script.txt"), cfg, source_url=topic.get("source_url", ""))


def cmd_run(cfg: dict):
    s1 = run_stage1(cfg)
    topic = s1["selected_strategy"]["topic"]

    if Path("pipeline.py").exists():
        print("[V6] Running existing pipeline.py (untouched)...")
        subprocess.run([sys.executable, "pipeline.py"], check=False)

    s2 = run_stage2(Path("data/latest_script.txt"), cfg, source_url=topic.get("source_url", ""))

    if Path("make_video.py").exists():
        print("[V6] Running make_video.py...")
        subprocess.run([sys.executable, "make_video.py"], check=False)

    video_path = Path("output/latest_short.mp4")
    qa = run_stage3_qa(video_path)
    qa_text = f"ContactSheet={qa['contact_sheet_ok']}, LUFS={qa['audio'].get('integrated_lufs')}"
    send_telegram_approval("latest", topic["title"], s2["selected_style"], qa_text)


def cmd_status():
    for fname in ["v6_stage1_latest.json", "v6_stage2_latest.json", "v6_stage3_qa_latest.json", "v6_stage5_latest.json"]:
        p = Path("data") / fname
        print(f"{fname}: {'OK' if p.exists() else 'pending'}")


def main():
    parser = argparse.ArgumentParser(description="S DEEP V6 Orchestrator")
    parser.add_argument("command", choices=["plan", "run", "qa", "approve", "tick", "status"])
    parser.add_argument("target", nargs="?", default="latest")
    args = parser.parse_args()
    cfg = load_config()

    if args.command == "plan":
        cmd_plan(cfg)
    elif args.command == "run":
        cmd_run(cfg)
    elif args.command == "qa":
        run_stage3_qa(Path("output/latest_short.mp4"))
    elif args.command == "approve":
        approve_local(args.target, "approved")
    elif args.command == "tick":
        run_stage5(cfg)
    elif args.command == "status":
        cmd_status()


if __name__ == "__main__":
    main()
