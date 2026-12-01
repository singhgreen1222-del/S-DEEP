#!/usr/bin/env python3
"""
S DEEP V6 - Stage 4: 1-Tap Telegram Approval Bot (100% Free)
Sends rendered Short + contact sheet to Telegram with Approve / Edit / Skip buttons.
Falls back to local data/approvals/<ep>.json if Telegram credentials are absent.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

APPROVAL_DIR = Path("data/approvals")
APPROVAL_DIR.mkdir(parents=True, exist_ok=True)


def send_telegram_approval(episode_id: str, title: str, style: str, qa_summary: str) -> dict:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    record = {
        "episode_id": episode_id,
        "title": title,
        "style": style,
        "qa_summary": qa_summary,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (APPROVAL_DIR / f"{episode_id}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")

    if not token or not chat_id:
        print(f"[Stage 4] Telegram not configured; saved local approval ticket: data/approvals/{episode_id}.json")
        return {"sent": False, "fallback": str(APPROVAL_DIR / f"{episode_id}.json")}

    payload = json.dumps({
        "chat_id": chat_id,
        "text": f"🎬 *S DEEP V6 Ready for Approval*\n*Episode:* `{episode_id}`\n*Title:* {title}\n*Style:* `{style}`\n*QA:* {qa_summary}",
        "parse_mode": "Markdown",
        "reply_markup": {
            "inline_keyboard": [[
                {"text": "✅ Approve", "callback_data": f"approve:{episode_id}"},
                {"text": "✏️ Edit", "callback_data": f"edit:{episode_id}"},
                {"text": "⏭ Skip", "callback_data": f"skip:{episode_id}"},
            ]]
        },
    }).encode("utf-8")

    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return {"sent": True, "response": json.loads(resp.read().decode("utf-8"))}
    except Exception as exc:
        print(f"[warn] Telegram send failed: {exc}")
        return {"sent": False, "error": str(exc)}


def approve_local(episode_id: str, decision: str = "approved") -> dict:
    p = APPROVAL_DIR / f"{episode_id}.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"episode_id": episode_id}
    data["status"] = decision
    data["decided_at"] = datetime.now(timezone.utc).isoformat()
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"[Stage 4] Episode {episode_id} marked '{decision}'")
    return data
