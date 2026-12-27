#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.service import MiniGameRadarService


def _post_json(url: str, body: dict) -> None:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        resp.read()


def main() -> int:
    feishu = os.getenv("FEISHU_WEBHOOK_URL", "").strip()
    dingtalk = os.getenv("DINGTALK_WEBHOOK_URL", "").strip()
    wecom = os.getenv("WECOM_WEBHOOK_URL", "").strip()
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if not any([feishu, dingtalk, wecom, (tg_token and tg_chat)]):
        print("[notify] No webhook configured; skipping notification.")
        return 0

    service = MiniGameRadarService()
    payload = service.build_dashboard_payload(include_analyses=False)
    site_url = os.getenv("MINIGAME_RADAR_SITE_URL", "").strip()
    brief = payload.get("daily_brief") or {}
    kpis = payload["kpis"]
    text = (
        f"🎮 小游雷达日报 ({payload['meta']['snapshot_date']})\n"
        f"{brief.get('headline', '')}\n"
        f"在榜热游：{kpis['total_games']} 款 | 领跑分类：{kpis['top_category']} | 最热机制：{kpis['top_mechanic']}\n"
        f"{brief.get('opportunity_call', '')}"
        + (f"\n查看完整榜单：{site_url}" if site_url else "")
    )

    if feishu:
        _post_json(feishu, {"msg_type": "text", "content": {"text": text}})
    if dingtalk:
        _post_json(dingtalk, {"msgtype": "text", "text": {"content": text}})
    if wecom:
        _post_json(wecom, {"msgtype": "text", "text": {"content": text}})
    if tg_token and tg_chat:
        _post_json(f"https://api.telegram.org/bot{tg_token}/sendMessage", {"chat_id": tg_chat, "text": text})
    print("[notify] Webhook notification sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
