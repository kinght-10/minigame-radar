from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class MiniGameRadarDB:
    """SQLite repository for mini-games, daily ranking snapshots, and AI viral analyses."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS games (
                    game_uid TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    developer TEXT NOT NULL DEFAULT '',
                    raw_category TEXT NOT NULL DEFAULT '',
                    sub_category TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT '',
                    monetization TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    abstract TEXT NOT NULL DEFAULT '',
                    icon_url TEXT NOT NULL DEFAULT '',
                    game_url TEXT NOT NULL DEFAULT '',
                    size_mb REAL NOT NULL DEFAULT 0,
                    size_text TEXT NOT NULL DEFAULT '',
                    size_source TEXT NOT NULL DEFAULT '',
                    first_seen_date TEXT NOT NULL,
                    last_seen_date TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rank_snapshots (
                    snapshot_date TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    board_key TEXT NOT NULL,
                    rank_pos INTEGER NOT NULL,
                    game_uid TEXT NOT NULL,
                    heat_text TEXT NOT NULL DEFAULT '',
                    heat_value REAL NOT NULL DEFAULT 0,
                    captured_at TEXT NOT NULL,
                    PRIMARY KEY (snapshot_date, platform, board_key, rank_pos),
                    FOREIGN KEY (game_uid) REFERENCES games(game_uid)
                );

                CREATE INDEX IF NOT EXISTS idx_snapshots_game_board
                    ON rank_snapshots(game_uid, platform, board_key, snapshot_date);

                CREATE INDEX IF NOT EXISTS idx_snapshots_date_platform
                    ON rank_snapshots(snapshot_date, platform, board_key);

                CREATE TABLE IF NOT EXISTS game_ai_cache (
                    game_uid TEXT PRIMARY KEY,
                    engine TEXT NOT NULL DEFAULT 'heuristic',
                    analysis_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scrape_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_date TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL,
                    total_records INTEGER NOT NULL DEFAULT 0,
                    platform_summary_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'ok'
                );

                CREATE TABLE IF NOT EXISTS daily_ai_briefs (
                    snapshot_date TEXT PRIMARY KEY,
                    engine TEXT NOT NULL DEFAULT 'radar-heuristic-v1',
                    brief_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            # Safe schema migration for existing SQLite files persisted on data branch
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(games)").fetchall()}
            if "size_mb" not in cols:
                conn.execute("ALTER TABLE games ADD COLUMN size_mb REAL NOT NULL DEFAULT 0")
            if "size_text" not in cols:
                conn.execute("ALTER TABLE games ADD COLUMN size_text TEXT NOT NULL DEFAULT ''")
            if "size_source" not in cols:
                conn.execute("ALTER TABLE games ADD COLUMN size_source TEXT NOT NULL DEFAULT ''")

    def get_cached_game(self, game_uid: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM games WHERE game_uid = ?", (game_uid,)).fetchone()
            return dict(row) if row else None

    def upsert_games_and_snapshots(
        self,
        snapshot_date: str,
        records: list[dict[str, Any]],
        captured_at: str | None = None,
    ) -> int:
        ts = captured_at or utc_now_iso()
        if not records:
            return 0
        with self.connect() as conn:
            platforms_seen = {r["platform"] for r in records}
            for platform in platforms_seen:
                conn.execute(
                    "DELETE FROM rank_snapshots WHERE snapshot_date = ? AND platform = ?",
                    (snapshot_date, platform),
                )

            inserted = 0
            for r in records:
                tags_json = json.dumps(r.get("tags", []), ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO games (
                        game_uid, platform, external_id, title, developer,
                        raw_category, sub_category, category, monetization, tags_json,
                        abstract, icon_url, game_url, size_mb, size_text, size_source,
                        first_seen_date, last_seen_date, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(game_uid) DO UPDATE SET
                        title = CASE WHEN excluded.title != '' THEN excluded.title ELSE games.title END,
                        developer = CASE WHEN excluded.developer != '' THEN excluded.developer ELSE games.developer END,
                        raw_category = CASE WHEN excluded.raw_category != '' THEN excluded.raw_category ELSE games.raw_category END,
                        sub_category = CASE WHEN excluded.sub_category != '' THEN excluded.sub_category ELSE games.sub_category END,
                        category = CASE WHEN excluded.category != '' THEN excluded.category ELSE games.category END,
                        monetization = CASE WHEN excluded.monetization != '' THEN excluded.monetization ELSE games.monetization END,
                        tags_json = CASE WHEN excluded.tags_json != '[]' THEN excluded.tags_json ELSE games.tags_json END,
                        abstract = CASE WHEN excluded.abstract != '' THEN excluded.abstract ELSE games.abstract END,
                        icon_url = CASE WHEN excluded.icon_url != '' THEN excluded.icon_url ELSE games.icon_url END,
                        game_url = CASE WHEN excluded.game_url != '' THEN excluded.game_url ELSE games.game_url END,
                        size_mb = CASE WHEN excluded.size_mb > 0 THEN excluded.size_mb ELSE games.size_mb END,
                        size_text = CASE WHEN excluded.size_text != '' THEN excluded.size_text ELSE games.size_text END,
                        size_source = CASE WHEN excluded.size_source != '' THEN excluded.size_source ELSE games.size_source END,
                        last_seen_date = excluded.last_seen_date,
                        updated_at = excluded.updated_at
                    """,
                    (
                        r["game_uid"],
                        r["platform"],
                        r.get("external_id", ""),
                        r["title"],
                        r.get("developer", ""),
                        r.get("raw_category", ""),
                        r.get("sub_category", ""),
                        r.get("category", "消除解谜"),
                        r.get("monetization", "混变(IAP+IAA)"),
                        tags_json,
                        r.get("abstract", ""),
                        r.get("icon_url", ""),
                        r.get("game_url", ""),
                        float(r.get("size_mb", 0) or 0),
                        str(r.get("size_text", "") or ""),
                        str(r.get("size_source", "") or ""),
                        snapshot_date,
                        snapshot_date,
                        ts,
                    ),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO rank_snapshots (
                        snapshot_date, platform, board_key, rank_pos, game_uid,
                        heat_text, heat_value, captured_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        snapshot_date,
                        r["platform"],
                        r["board_key"],
                        int(r["rank_pos"]),
                        r["game_uid"],
                        r.get("heat_text", ""),
                        float(r.get("heat_value", 0) or 0),
                        ts,
                    ),
                )
                inserted += 1
        return inserted

    def record_scrape_run(
        self,
        snapshot_date: str,
        started_at: str,
        finished_at: str,
        total_records: int,
        platform_summary: dict[str, Any],
        status: str = "ok",
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO scrape_runs (
                    snapshot_date, started_at, finished_at, total_records, platform_summary_json, status
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_date,
                    started_at,
                    finished_at,
                    total_records,
                    json.dumps(platform_summary, ensure_ascii=False),
                    status,
                ),
            )

    def get_snapshot_dates(self, limit: int = 30) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT snapshot_date FROM rank_snapshots ORDER BY snapshot_date DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [r["snapshot_date"] for r in rows]

    def get_latest_scrape_run(self, snapshot_date: str | None = None) -> dict[str, Any] | None:
        with self.connect() as conn:
            if snapshot_date:
                row = conn.execute(
                    "SELECT * FROM scrape_runs WHERE snapshot_date = ? ORDER BY id DESC LIMIT 1",
                    (snapshot_date,),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM scrape_runs ORDER BY id DESC LIMIT 1").fetchone()
            if not row:
                return None
            out = dict(row)
            out["platform_summary"] = json.loads(out.pop("platform_summary_json") or "{}")
            return out

    def get_entries_for_date(self, snapshot_date: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    rs.snapshot_date, rs.platform, rs.board_key, rs.rank_pos,
                    rs.game_uid, rs.heat_text, rs.heat_value, rs.captured_at,
                    g.external_id, g.title, g.developer, g.raw_category, g.sub_category,
                    g.category, g.monetization, g.tags_json, g.abstract, g.icon_url,
                    g.game_url, g.size_mb, g.size_text, g.size_source, g.first_seen_date, g.last_seen_date
                FROM rank_snapshots rs
                JOIN games g ON g.game_uid = rs.game_uid
                WHERE rs.snapshot_date = ?
                ORDER BY rs.platform, rs.board_key, rs.rank_pos ASC
                """,
                (snapshot_date,),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["tags"] = json.loads(item.pop("tags_json") or "[]")
                result.append(item)
            return result

    def get_previous_rank_map(self, prev_date: str) -> dict[tuple[str, str, str], int]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT platform, board_key, game_uid, rank_pos FROM rank_snapshots WHERE snapshot_date = ?",
                (prev_date,),
            ).fetchall()
            return {(r["platform"], r["board_key"], r["game_uid"]): int(r["rank_pos"]) for r in rows}

    def get_history_for_date_window(self, end_date: str, limit_dates: int = 30) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
        with self.connect() as conn:
            dates = [
                r["snapshot_date"]
                for r in conn.execute(
                    "SELECT DISTINCT snapshot_date FROM rank_snapshots WHERE snapshot_date <= ? ORDER BY snapshot_date DESC LIMIT ?",
                    (end_date, limit_dates),
                ).fetchall()
            ]
            if not dates:
                return {}
            placeholders = ",".join("?" for _ in dates)
            rows = conn.execute(
                f"""
                SELECT snapshot_date, platform, board_key, game_uid, rank_pos
                FROM rank_snapshots
                WHERE snapshot_date IN ({placeholders})
                ORDER BY snapshot_date ASC
                """,
                dates,
            ).fetchall()
            hist: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
            for r in rows:
                key = (r["platform"], r["board_key"], r["game_uid"])
                hist.setdefault(key, []).append({"date": r["snapshot_date"], "rank": int(r["rank_pos"])})
            return hist

    def save_game_ai(self, game_uid: str, engine: str, analysis: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO game_ai_cache (game_uid, engine, analysis_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(game_uid) DO UPDATE SET
                    engine = excluded.engine,
                    analysis_json = excluded.analysis_json,
                    updated_at = excluded.updated_at
                """,
                (game_uid, engine, json.dumps(analysis, ensure_ascii=False), utc_now_iso()),
            )

    def get_all_cached_ai(self) -> dict[str, dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT game_uid, engine, analysis_json FROM game_ai_cache").fetchall()
            out: dict[str, dict[str, Any]] = {}
            for r in rows:
                parsed = json.loads(r["analysis_json"] or "{}")
                parsed.setdefault("engine", r["engine"])
                out[r["game_uid"]] = parsed
            return out

    def save_daily_brief(self, snapshot_date: str, engine: str, brief: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_ai_briefs (snapshot_date, engine, brief_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(snapshot_date) DO UPDATE SET
                    engine = excluded.engine,
                    brief_json = excluded.brief_json,
                    updated_at = excluded.updated_at
                """,
                (snapshot_date, engine, json.dumps(brief, ensure_ascii=False), utc_now_iso()),
            )

    def get_daily_brief(self, snapshot_date: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT engine, brief_json FROM daily_ai_briefs WHERE snapshot_date = ?",
                (snapshot_date,),
            ).fetchone()
            if not row:
                return None
            data = json.loads(row["brief_json"] or "{}")
            data.setdefault("engine", row["engine"])
            return data
