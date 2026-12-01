#!/usr/bin/env python3
"""
S DEEP V6 - Stage 2: Fact-Check Gate & Style Rotator (100% Free)
Wraps around existing pipeline.py output without modifying pipeline.py.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

FORBIDDEN_PROMISES = [
    "guaranteed return",
    "100% profit",
    "pakka munafa",
    "sure shot",
    "buy now",
    "risk free return",
]


def fact_check_script(script_text: str, source_url: str = "") -> dict:
    issues = []
    lower = script_text.lower()

    for phrase in FORBIDDEN_PROMISES:
        if phrase in lower:
            issues.append(f"Compliance flag: contains '{phrase}' (SEBI educational rule violation)")

    if "educational" not in lower and "not financial advice" not in lower and "sebi" not in lower:
        issues.append("Missing explicit educational/non-SEBI disclaimer")

    numbers = re.findall(r"(?:₹\s?[\d,\.]+|\d+(?:\.\d+)?%)", script_text)
    if numbers and not source_url:
        issues.append(f"Numeric claims found ({len(numbers)}) without primary source_url attached")

    passed = len([i for i in issues if "Compliance flag" in i]) == 0
    return {
        "passed": passed,
        "issues": issues,
        "numeric_claims_count": len(numbers),
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def rotate_style(config: dict) -> str:
    styles = config.get("style", {}).get("rotation", ["box-world", "neon-finance", "chapters-pro"])
    state_path = DATA_DIR / "style_state.json"
    idx = 0
    if state_path.exists():
        try:
            idx = (json.loads(state_path.read_text(encoding="utf-8")).get("index", -1) + 1) % len(styles)
        except Exception:
            idx = 0
    selected = styles[idx]
    state_path.write_text(json.dumps({"index": idx, "selected": selected}, indent=2), encoding="utf-8")
    return selected


def run_stage2(script_path: Path, config: dict, source_url: str = "") -> dict:
    text = script_path.read_text(encoding="utf-8") if script_path.exists() else ""
    fc = fact_check_script(text, source_url=source_url)
    style = rotate_style(config)
    result = {
        "stage": "factcheck_and_style",
        "fact_check": fc,
        "selected_style": style,
    }
    (DATA_DIR / "v6_stage2_latest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[Stage 2] Passed={fc['passed']} Style={style} Issues={len(fc['issues'])}")
    return result


if __name__ == "__main__":
    cfg = json.loads(Path("v6_config.json").read_text(encoding="utf-8")) if Path("v6_config.json").exists() else {}
    run_stage2(Path("data/latest_script.txt"), cfg)
