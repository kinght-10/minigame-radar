#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.config import FRONTEND_DIR
from backend.app.service import MiniGameRadarService


def build_static_site(output_dir: Path, *, do_scrape: bool = False) -> Path:
    service = MiniGameRadarService()
    if do_scrape or not service.db.get_snapshot_dates(limit=1):
        res = service.run_live_scrape()
        print(f"[scrape] date={res['snapshot_date']} total={res['total_records']} status={res['status']}")

    if output_dir.exists():
        shutil.rmtree(output_dir)
    shutil.copytree(FRONTEND_DIR, output_dir)

    data_out = output_dir / "data"
    snaps_out = data_out / "snapshots"
    games_out = data_out / "games"
    snaps_out.mkdir(parents=True, exist_ok=True)
    games_out.mkdir(parents=True, exist_ok=True)

    full_payload = service.build_dashboard_payload(include_analyses=True)
    game_analyses = full_payload.get("game_analyses") or {}

    # 1. Lightweight summary.json for fast initial paint
    summary_payload = {k: v for k, v in full_payload.items() if k != "game_analyses"}
    summary_payload["meta"] = {**summary_payload["meta"], "sharded_games": True}
    (data_out / "summary.json").write_text(
        json.dumps(summary_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # 2. Platform-sharded game analyses (lazy loaded when opening viral breakdown drawer)
    shards: dict[str, dict] = defaultdict(dict)
    for uid, analysis in game_analyses.items():
        plat = uid.split(":", 1)[0]
        shards[plat][uid] = analysis
    for plat, shard_map in shards.items():
        (games_out / f"{plat}.json").write_text(
            json.dumps(shard_map, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    # 3. Full radar.json for complete snapshot export
    (data_out / "radar.json").write_text(
        json.dumps(full_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # 4. Per-date historical lightweight snapshots (up to 30 days)
    for dt in full_payload["meta"].get("available_dates", [])[:30]:
        snap_payload = service.build_dashboard_payload(snapshot_date=dt, include_analyses=False)
        snap_payload["meta"] = {**snap_payload["meta"], "sharded_games": True}
        (snaps_out / f"{dt}.json").write_text(
            json.dumps(snap_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    md_report = service.export_markdown_report()
    (data_out / "report.md").write_text(md_report, encoding="utf-8")

    summary_kb = (data_out / "summary.json").stat().st_size / 1024
    print(
        f"[build] static site ready at {output_dir} "
        f"(games={full_payload['kpis']['total_games']}, entries={full_payload['kpis']['total_entries']}, "
        f"summary={summary_kb:.1f}KB, shards={len(shards)})"
    )
    return output_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="构建分片加速的纯静态小游戏数据雷达站点")
    parser.add_argument("--output", default=str(ROOT / "dist"), help="输出目录（默认 dist）")
    parser.add_argument("--scrape", action="store_true", help="构建前先执行一次实时榜单抓取")
    args = parser.parse_args()
    build_static_site(Path(args.output), do_scrape=args.scrape)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
