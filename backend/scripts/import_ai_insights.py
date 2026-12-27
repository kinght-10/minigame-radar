#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.db import MiniGameRadarDB


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate & import ai/*.json into SQLite cache")
    parser.add_argument("--ai-dir", default=str(ROOT / "ai"))
    args = parser.parse_args()
    ai_dir = Path(args.ai_dir)
    db = MiniGameRadarDB()

    brief_path = ai_dir / "daily_brief.json"
    if brief_path.exists():
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        snap = brief.get("snapshot_date") or "latest"
        db.save_daily_brief(snap, brief.get("engine", "antigravity-cloud-agent"), brief)
        print(f"[import] daily_brief ({snap}) imported.")

    analyses_path = ai_dir / "game_analyses.json"
    if analyses_path.exists():
        analyses = json.loads(analyses_path.read_text(encoding="utf-8"))
        count = 0
        for uid, doc in analyses.items():
            if isinstance(doc, dict):
                db.save_game_ai(uid, doc.get("engine", "antigravity-cloud-agent"), doc)
                count += 1
        print(f"[import] game_analyses imported: {count} items.")

    pitches_path = ai_dir / "daily_pitches.json"
    if pitches_path.exists():
        pdoc = json.loads(pitches_path.read_text(encoding="utf-8"))
        pitches = pdoc.get("pitches", []) if isinstance(pdoc, dict) else []
        print(f"[import] daily_pitches validated: {len(pitches)} pitches.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
