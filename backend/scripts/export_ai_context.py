#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.service import MiniGameRadarService


def main() -> int:
    parser = argparse.ArgumentParser(description="Export compact AI context for Antigravity Cloud Agent")
    parser.add_argument("--output", default=str(ROOT / "data" / "ai_context.json"))
    args = parser.parse_args()
    service = MiniGameRadarService()
    payload = service.build_dashboard_payload(include_analyses=False)
    ctx = {
        "snapshot_date": payload["meta"]["snapshot_date"],
        "kpis": payload["kpis"],
        "category_distribution": payload["insights"]["category_distribution"],
        "mechanic_radar": payload["insights"]["mechanic_radar"][:10],
        "blue_ocean_combos": payload["insights"]["blue_ocean_combos"][:6],
        "cross_board_dominators": payload["insights"]["cross_board_dominators"][:8],
        "dark_horses": payload["insights"]["dark_horses"][:8],
        "top_entries": [
            {
                "game_uid": e["game_uid"],
                "title": e["title"],
                "platform": e["platform_short"],
                "board": e["board_name"],
                "rank": e["rank_pos"],
                "category": e["category"],
                "monetization": e["monetization"],
                "ai_tags": e["ai_tags"],
                "ai_score": e["ai_score"],
            }
            for e in payload["entries"][:45]
        ],
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ctx, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[export] wrote AI context to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
