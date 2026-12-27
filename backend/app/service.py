from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .analyzer import (
    analyze_game_heuristic,
    analyze_pitch_sample,
    build_custom_pitch,
    build_radar_insights,
    compute_game_scores,
    extract_ai_tags,
    synthesize_daily_brief,
)
from .config import AI_DIR, BOARD_META, LLM_API_KEY, PLATFORMS, PLATFORM_MAP, classify_size_tier, format_size_mb
from .db import MiniGameRadarDB, utc_now_iso
from .scrapers import scrape_appstore, scrape_game4399, scrape_wechat

BJ_TZ = timezone(timedelta(hours=8))


def today_bj() -> str:
    return datetime.now(BJ_TZ).strftime("%Y-%m-%d")


def _compute_streak_days(history: list[dict[str, Any]], available_dates_asc: list[str], target_date: str) -> int:
    present = {h["date"] for h in history}
    if target_date not in present:
        return 0
    try:
        idx = available_dates_asc.index(target_date)
    except ValueError:
        return 1
    streak = 0
    while idx >= 0 and available_dates_asc[idx] in present:
        streak += 1
        idx -= 1
    return streak


def _load_json_if_exists(path: Path) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


class MiniGameRadarService:
    """High-level orchestration for live scraping, delta tracking, viral breakdown AI payloads, and static export."""

    def __init__(self, db: MiniGameRadarDB | None = None) -> None:
        self.db = db or MiniGameRadarDB()

    def run_live_scrape(self, snapshot_date: str | None = None) -> dict[str, Any]:
        snap_date = snapshot_date or today_bj()
        started_at = utc_now_iso()
        all_records: list[dict[str, Any]] = []
        platform_summary: dict[str, Any] = {}

        jobs = [
            ("wechat", scrape_wechat),
            ("game4399", lambda: scrape_game4399(cached_lookup=self.db.get_cached_game)),
            ("appstore", scrape_appstore),
        ]

        for pkey, fn in jobs:
            try:
                recs, errs = fn()
                all_records.extend(recs)
                boards_hit = sorted({r["board_key"] for r in recs})
                platform_summary[pkey] = {
                    "ok": len(recs) > 0,
                    "records": len(recs),
                    "boards": boards_hit,
                    "errors": errs[:5],
                }
            except Exception as exc:
                platform_summary[pkey] = {
                    "ok": False,
                    "records": 0,
                    "boards": [],
                    "errors": [str(exc)],
                }

        inserted = self.db.upsert_games_and_snapshots(snap_date, all_records)
        finished_at = utc_now_iso()
        status = "ok" if inserted > 0 else "failed"
        self.db.record_scrape_run(
            snapshot_date=snap_date,
            started_at=started_at,
            finished_at=finished_at,
            total_records=inserted,
            platform_summary=platform_summary,
            status=status,
        )

        if inserted > 0:
            payload = self.build_dashboard_payload(snapshot_date=snap_date, include_analyses=False)
            if not payload.get("daily_brief"):
                brief = synthesize_daily_brief(snap_date, payload["kpis"], payload["insights"])
                self.db.save_daily_brief(snap_date, brief.get("engine", "radar-heuristic-v1"), brief)

        return {
            "snapshot_date": snap_date,
            "total_records": inserted,
            "started_at": started_at,
            "finished_at": finished_at,
            "platform_summary": platform_summary,
            "status": status,
        }

    def _load_curated_ai_assets(self) -> tuple[dict[str, Any], dict[str, Any] | None, list[dict[str, Any]] | None]:
        analyses = _load_json_if_exists(AI_DIR / "game_analyses.json")
        brief = _load_json_if_exists(AI_DIR / "daily_brief.json")
        pitches_doc = _load_json_if_exists(AI_DIR / "daily_pitches.json")
        pitches = pitches_doc.get("pitches") if isinstance(pitches_doc, dict) else None
        return (analyses if isinstance(analyses, dict) else {}), (brief if isinstance(brief, dict) else None), pitches

    def build_dashboard_payload(
        self,
        snapshot_date: str | None = None,
        *,
        include_analyses: bool = True,
    ) -> dict[str, Any]:
        dates = self.db.get_snapshot_dates(limit=30)
        if not dates:
            return {
                "meta": {
                    "snapshot_date": snapshot_date or today_bj(),
                    "prev_snapshot_date": None,
                    "history_days": 0,
                    "available_dates": [],
                    "generated_at": utc_now_iso(),
                    "llm_enabled": bool(LLM_API_KEY),
                    "platform_health": {},
                },
                "kpis": {
                    "total_games": 0,
                    "total_entries": 0,
                    "movers_up": 0,
                    "new_entries": 0,
                    "dropped_count": 0,
                    "active_platforms": 0,
                    "top_category": "-",
                    "top_mechanic": "-",
                },
                "platforms": PLATFORMS,
                "entries": [],
                "game_analyses": {} if include_analyses else None,
                "daily_brief": None,
                "insights": {
                    "category_distribution": [],
                    "mechanic_radar": [],
                    "blue_ocean_combos": [],
                    "platform_category_matrix": {"categories": [], "rows": []},
                    "cross_board_dominators": [],
                    "dark_horses": [],
                    "dropped_games": [],
                    "ai_pitches": [],
                },
            }

        target_date = snapshot_date if snapshot_date in dates else dates[0]
        target_idx = dates.index(target_date)
        prev_date = dates[target_idx + 1] if target_idx + 1 < len(dates) else None
        week_ago_date = dates[min(target_idx + 7, len(dates) - 1)] if target_idx + 1 < len(dates) else None
        if week_ago_date == target_date:
            week_ago_date = None

        raw_entries = self.db.get_entries_for_date(target_date)
        prev_entries_raw = self.db.get_entries_for_date(prev_date) if prev_date else []
        week_entries_raw = self.db.get_entries_for_date(week_ago_date) if week_ago_date else []
        prev_rank_map = self.db.get_previous_rank_map(prev_date) if prev_date else {}
        history_map = self.db.get_history_for_date_window(target_date, limit_dates=30)
        available_dates_asc = sorted(d for d in dates if d <= target_date)

        # Count how many boards each game_uid appears on
        board_counts = Counter(e["game_uid"] for e in raw_entries)
        curated_analyses, curated_brief, curated_pitches = self._load_curated_ai_assets()
        db_cached_ai = self.db.get_all_cached_ai()

        enriched_entries: list[dict[str, Any]] = []
        game_analyses: dict[str, dict[str, Any]] = {}

        movers_up = 0
        new_entries = 0

        for e in raw_entries:
            plat_key = e["platform"]
            board_key = e["board_key"]
            uid = e["game_uid"]
            pmeta = PLATFORM_MAP.get(plat_key, {})
            bmeta = BOARD_META.get((plat_key, board_key), {})
            prev_rank = prev_rank_map.get((plat_key, board_key, uid))
            if not prev_date:
                rank_delta = 0
                delta_status = "flat"
            elif prev_rank is None:
                rank_delta = 0
                delta_status = "new"
                new_entries += 1
            else:
                rank_delta = prev_rank - int(e["rank_pos"])
                if rank_delta > 0:
                    delta_status = "up"
                    movers_up += 1
                elif rank_delta < 0:
                    delta_status = "down"
                else:
                    delta_status = "flat"

            hist = history_map.get((plat_key, board_key, uid), [])
            streak = _compute_streak_days(hist, available_dates_asc, target_date)
            ai_tags = extract_ai_tags(e)
            bcount = board_counts[uid]
            scores = compute_game_scores(
                e,
                board_count=bcount,
                rank_delta=rank_delta,
                delta_status=delta_status,
                streak_days=streak,
                ai_tags=ai_tags,
            )

            signal_badge = ""
            if bcount >= 2:
                signal_badge = f"{bcount}榜霸屏"
            elif board_key == "newgame" and e["rank_pos"] <= 10:
                signal_badge = "新游黑马"
            elif delta_status == "new":
                signal_badge = "新晋入榜"
            elif rank_delta >= 3:
                signal_badge = f"飙升+{rank_delta}"

            # Check if deep curated AI analysis exists (by uid or by title match)
            has_deep_ai = uid in curated_analyses or e["title"] in curated_analyses or uid in db_cached_ai

            size_mb = float(e.get("size_mb") or 0)
            size_text = str(e.get("size_text") or "").strip() or (format_size_mb(size_mb) if size_mb > 0 else "免下载")
            size_source = str(e.get("size_source") or "")
            size_tier = classify_size_tier(size_mb)

            entry_obj = {
                **e,
                "size_mb": size_mb,
                "size_text": size_text,
                "size_source": size_source,
                "size_tier": size_tier,
                "platform_name": pmeta.get("name", plat_key),
                "platform_short": pmeta.get("short", plat_key),
                "badge_color": pmeta.get("badge_color", "#059669"),
                "board_name": bmeta.get("name", board_key),
                "is_new_board": bool(bmeta.get("is_new", False)),
                "prev_rank": prev_rank,
                "rank_delta": rank_delta,
                "delta_status": delta_status,
                "streak_days": streak,
                "board_count": bcount,
                "history": hist[-14:],
                "ai_tags": ai_tags,
                "ai_score": scores["ai_score"],
                "dimensions": scores["dimensions"],
                "signal_badge": signal_badge,
                "has_deep_ai": has_deep_ai,
            }
            enriched_entries.append(entry_obj)

            if include_analyses and uid not in game_analyses:
                ai_doc = curated_analyses.get(uid) or curated_analyses.get(e["title"]) or db_cached_ai.get(uid)
                if ai_doc:
                    merged = {**analyze_game_heuristic(entry_obj, scores), **ai_doc}
                else:
                    merged = analyze_game_heuristic(entry_obj, scores)
                merged["dimensions"] = scores["dimensions"]
                merged["ai_score"] = scores["ai_score"]
                merged["history"] = hist
                game_analyses[uid] = merged

        # Decorate prev_entries for dropped check
        prev_decorated = []
        for pe in prev_entries_raw:
            pm = PLATFORM_MAP.get(pe["platform"], {})
            bm = BOARD_META.get((pe["platform"], pe["board_key"]), {})
            prev_decorated.append(
                {
                    **pe,
                    "platform_short": pm.get("short", pe["platform"]),
                    "board_name": bm.get("name", pe["board_key"]),
                }
            )

        insights = build_radar_insights(
            enriched_entries,
            prev_entries=prev_decorated,
            week_ago_entries=week_entries_raw,
            curated_pitches=curated_pitches,
        )

        unique_uids = {e["game_uid"] for e in enriched_entries}
        active_plats = {e["platform"] for e in enriched_entries}
        top_cat = insights["category_distribution"][0]["category"] if insights["category_distribution"] else "-"
        top_mech = insights["mechanic_radar"][0]["tag"] if insights["mechanic_radar"] else "-"

        kpis = {
            "total_games": len(unique_uids),
            "total_entries": len(enriched_entries),
            "movers_up": movers_up,
            "new_entries": new_entries,
            "dropped_count": len(insights["dropped_games"]),
            "active_platforms": len(active_plats),
            "top_category": top_cat,
            "top_mechanic": top_mech,
        }

        daily_brief = curated_brief or self.db.get_daily_brief(target_date) or synthesize_daily_brief(target_date, kpis, insights)
        latest_run = self.db.get_latest_scrape_run(target_date) or self.db.get_latest_scrape_run()
        platform_health = latest_run.get("platform_summary", {}) if latest_run else {}

        return {
            "meta": {
                "snapshot_date": target_date,
                "prev_snapshot_date": prev_date,
                "history_days": len(dates),
                "available_dates": dates,
                "generated_at": utc_now_iso(),
                "llm_enabled": bool(LLM_API_KEY),
                "platform_health": platform_health,
            },
            "kpis": kpis,
            "platforms": PLATFORMS,
            "entries": enriched_entries,
            "game_analyses": game_analyses if include_analyses else None,
            "daily_brief": daily_brief,
            "insights": insights,
        }

    def get_single_game_analysis(self, game_uid: str) -> dict[str, Any] | None:
        payload = self.build_dashboard_payload(include_analyses=True)
        return (payload.get("game_analyses") or {}).get(game_uid)

    def generate_custom_pitch(self, platform: str, category: str, tags: list[str]) -> dict[str, Any]:
        payload = self.build_dashboard_payload(include_analyses=False)
        return build_custom_pitch(platform, category, tags, payload.get("entries") or [])

    def analyze_pitch(self, text: str) -> dict[str, Any]:
        return analyze_pitch_sample(text)

    def export_markdown_report(self, snapshot_date: str | None = None) -> str:
        payload = self.build_dashboard_payload(snapshot_date=snapshot_date, include_analyses=False)
        meta = payload["meta"]
        kpis = payload["kpis"]
        ins = payload["insights"]
        brief = payload.get("daily_brief") or {}

        lines = [
            f"# 小游雷达 · 热门小程序游戏每日数据简报（{meta['snapshot_date']}）",
            "",
        ]
        if brief.get("headline"):
            lines.append(f"> **{brief['headline']}**")
            if brief.get("market_pulse"):
                lines.append(f"> {brief['market_pulse']}")
            lines.append("")

        lines.extend(
            [
                f"- 覆盖生态源：**{kpis['active_platforms']}** 个（微信小游戏 / 4399小游戏 / iOS双端对照）",
                f"- 监控在榜去重热游：**{kpis['total_games']}** 款（共 {kpis['total_entries']} 条榜单记录）",
                f"- 今日领跑分类：**{kpis['top_category']}** ｜ 最热机制标签：**{kpis['top_mechanic']}**",
                "",
                "## 一、小游戏热门分类占比分布",
                "",
                "| 玩法分类 | 在榜游戏数 | 占比 | 7日变化 | 平均AI爆火分 | 主导变现 | 主阵地 |",
                "|---|---:|---:|---:|---:|---|---|",
            ]
        )
        for c in ins["category_distribution"]:
            d7 = f"{c['share_delta_7d']:+.1f}%" if c["share_delta_7d"] is not None else "-"
            lines.append(
                f"| {c['category']} | {c['count']} | {c['share']}% | {d7} | {c['avg_ai_score']} | {c['dominant_monetization']} | {c['dominant_platform']} |"
            )

        lines.extend(["", "## 二、蓝海机制共现组合 Top 6", ""])
        for i, combo in enumerate(ins["blue_ocean_combos"][:6], 1):
            bms = "、".join(f"《{b['title']}》" for b in combo["benchmarks"][:2])
            lines.append(
                f"{i}. **{combo['pair']}**（{combo['competition_label']} · 机会分 {combo['blue_ocean_index']} · 仅 {combo['supply_count']} 款 · 主阵地：{combo['dominant_platform']}）— 对标：{bms}"
            )

        lines.extend(["", "## 三、多榜霸屏强穿透爆款", ""])
        for d in ins["cross_board_dominators"][:8]:
            lines.append(
                f"- **《{d['title']}》**（{d['category']} · {d['monetization']} · 最高第 {d['best_rank']} 名 · AI分 {d['ai_score']}）— 登榜：{' / '.join(d['boards'])}"
            )

        lines.extend(["", "## 四、高机会立项建议", ""])
        for p in ins["ai_pitches"][:4]:
            lines.append(f"### {p['title']}（{p['target_platform']} · 机会分 {p['opportunity_score']}）")
            lines.append(f"- **融合公式**：{p['formula']}")
            lines.append(f"- **黄金前3分钟**：{p['hook_3min']}")
            lines.append("")

        return "\n".join(lines)
