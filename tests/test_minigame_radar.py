from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from backend.app.analyzer import analyze_pitch_sample, build_custom_pitch, extract_ai_tags
from backend.app.config import classify_size_tier, estimate_wechat_size, format_size_mb, infer_monetization, normalize_category
from backend.app.db import MiniGameRadarDB
from backend.app.service import MiniGameRadarService


class MiniGameRadarTests(unittest.TestCase):
    def test_category_and_monetization_normalization(self) -> None:
        self.assertEqual(normalize_category("", [], "向僵尸开炮"), "塔防割草")
        self.assertEqual(normalize_category("", [], "疯狂水世界"), "SLG策略")
        self.assertEqual(normalize_category("", [], "捞火锅啊"), "消除解谜")
        self.assertEqual(normalize_category("", [], "QQ经典农场"), "模拟经营")
        self.assertEqual(infer_monetization("向僵尸开炮"), "混变(IAP+IAA)")
        self.assertEqual(infer_monetization("羊了个羊：星球"), "IAA广告")
        self.assertEqual(infer_monetization("无尽冬日"), "IAP内购")

    def test_size_helpers(self) -> None:
        self.assertEqual(format_size_mb(12.51), "12.5 MB")
        self.assertEqual(format_size_mb(2048.0), "2.00 GB")
        self.assertEqual(classify_size_tier(18.0), "超轻 (<30MB)")
        self.assertEqual(classify_size_tier(68.0), "轻中度 (30-150MB)")
        self.assertEqual(classify_size_tier(512.0), "中重度 (150MB-1GB)")
        self.assertEqual(classify_size_tier(3294.1), "重度 (>1GB)")
        mb, txt, src = estimate_wechat_size("消除解谜", "IAA广告")
        self.assertGreater(mb, 0)
        self.assertIn("MB", txt)
        self.assertEqual(src, "estimated_wechat")

    def test_pitch_xray_diagnostic(self) -> None:
        res = analyze_pitch_sample(
            "竖屏单手3秒上手，开局肉鸽三选一清屏割草，第3分钟看激励视频复活，微信群好友排行裂变，国潮题材差异化。"
        )
        self.assertGreaterEqual(res["overall_score"], 75.0)
        self.assertTrue(len(res["style_tags"]) >= 2)
        self.assertTrue(len(res["suggestions"]) >= 1)

    def test_db_and_dashboard_payload(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = MiniGameRadarDB(Path(td) / "test.db")
            service = MiniGameRadarService(db=db)
            sample_records = [
                {
                    "game_uid": "wechat:wx31a9c726536cdacc",
                    "platform": "wechat",
                    "external_id": "wx31a9c726536cdacc",
                    "board_key": "bestsell",
                    "rank_pos": 1,
                    "title": "向僵尸开炮",
                    "developer": "海南盛昌",
                    "raw_category": "休闲益智",
                    "sub_category": "肉鸽塔防",
                    "category": "塔防割草",
                    "monetization": "混变(IAP+IAA)",
                    "tags": ["肉鸽", "塔防"],
                    "abstract": "竖屏肉鸽塔防",
                    "icon_url": "",
                    "game_url": "",
                    "heat_text": "畅销指数 #1",
                    "heat_value": 100.0,
                },
                {
                    "game_uid": "wechat:wx427f355f753d30c9",
                    "platform": "wechat",
                    "external_id": "wx427f355f753d30c9",
                    "board_key": "popular",
                    "rank_pos": 2,
                    "title": "捞火锅啊",
                    "developer": "测试团队",
                    "raw_category": "消除",
                    "sub_category": "美食排序消除",
                    "category": "消除解谜",
                    "monetization": "IAA广告",
                    "tags": ["消除"],
                    "abstract": "火锅食材排序消除",
                    "icon_url": "",
                    "game_url": "",
                    "heat_text": "人气指数 #2",
                    "heat_value": 97.6,
                },
            ]
            inserted = db.upsert_games_and_snapshots("2026-12-27", sample_records)
            self.assertEqual(inserted, 2)

            payload = service.build_dashboard_payload(include_analyses=True)
            self.assertEqual(payload["kpis"]["total_games"], 2)
            self.assertIn("wechat:wx31a9c726536cdacc", payload["game_analyses"])
            self.assertIn("why_viral", payload["game_analyses"]["wechat:wx31a9c726536cdacc"])
            self.assertTrue(len(extract_ai_tags(sample_records[0])) >= 1)

            pitch = build_custom_pitch("wechat_iaa", "消除解谜", ["排序/堆叠消除", "ASMR解压收纳"], payload["entries"])
            self.assertIn("title", pitch)
            self.assertIn("prompt", pitch)

    def test_ai_json_files_valid(self) -> None:
        ai_dir = Path(__file__).resolve().parents[1] / "ai"
        for fname in ("daily_brief.json", "daily_pitches.json", "game_analyses.json"):
            data = json.loads((ai_dir / fname).read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)


if __name__ == "__main__":
    unittest.main()
