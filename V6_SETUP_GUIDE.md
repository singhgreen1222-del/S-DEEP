# S DEEP V6 Setup Guide (100% Free Edition)

**BitsLogicReelAutomation** se inspired **S DEEP V6** aapke existing `singhgreen1222-del/S-DEEP` repo mein **100% free** autonomous 14-node pipeline add karta hai — bina `pipeline.py` ko badle.

## Files Included in `S_DEEP_V6.zip`
- `index.html` — Mobile-first **V6 Node-Graph Studio PWA** (GitHub Pages par host karein).
- `v6_orchestrator.py` — Main CLI (`plan`, `run`, `qa`, `approve`, `tick`, `status`).
- `v6_research_hooks.py` — Stage 1: Free YouTube outlier scan + RBI/SEBI RSS + `data/hook-bank.json`.
- `v6_factcheck_style.py` — Stage 2: SEBI compliance & fact-check gate + A/B style rotation.
- `v6_frame_qa.py` — Stage 3: Free FFmpeg 3×3 contact sheet + `-14 LUFS` audio check.
- `v6_telegram_approval.py` — Stage 4: Free Telegram 1-tap Approve / Edit / Skip bot.
- `v6_post_publish.py` — Stage 5: Comment reply drafter (`autoPost: false`) + Day+3 Hit/Flop Remix & Lesson engine.
- `v6_config.json` — Channel, schedule, style, aur QA settings.
- `.github/workflows/v6_autonomous.yml` — Daily `06:00 AM IST` run + 6-hourly tick workflow.

## Quick Setup (Android / GitHub)
1. **Repo mein upload karein**: `S_DEEP_V6.zip` ko unzip karke sabhi files apne `singhgreen1222-del/S-DEEP` repo ki root mein (aur `v6_autonomous.yml` ko `.github/workflows/` mein) upload karke **Commit changes** karein.
2. **Optional Free Secrets** (*Settings → Secrets and variables → Actions*):
   - `YT_API_KEY` (Google Cloud Console free YouTube Data API v3 key)
   - `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` (@BotFather se 100% free)
3. **Test karein**: GitHub **Actions → S DEEP V6 Autonomous Pipeline → Run workflow** (`mode: plan` ya `run`) chalayein, ya Studio PWA ke **Sync & Setup** tab se 1-click trigger karein.
