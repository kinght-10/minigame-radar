from __future__ import annotations

import re
from typing import Any

from ..config import infer_monetization, normalize_category
from .http_utils import fetch_text

ITEM_RE = re.compile(
    r'<li>\s*<a[^>]+href="(/flash/(\d+)\.htm)"[^>]*>\s*'
    r'<img[^>]+alt="([^"]+)"[^>]+src="([^"]+)"[^>]*>\s*<b>([^<]+)</b>\s*</a>\s*'
    r'<em><a[^>]*>([^<]*)</a></em>\s*<em>([^<]*)</em>',
    re.S,
)


def _parse_4399_page(url: str, board_key: str, limit: int = 25) -> list[dict[str, Any]]:
    html = fetch_text(url, encoding="gb18030")
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    rank = 0
    for href, gid, alt, img, bold_name, raw_cat, pub_date in ITEM_RE.findall(html):
        if gid in seen:
            continue
        seen.add(gid)
        title = (bold_name or alt).strip()
        if not title:
            continue
        rank += 1
        icon = img.strip()
        if icon.startswith("//"):
            icon = "https:" + icon
        raw_cat_clean = raw_cat.strip()
        tags = [raw_cat_clean] if raw_cat_clean else ["经典小游戏"]
        category = normalize_category(raw_cat_clean, tags, title)
        monetization = infer_monetization(title, board_key=board_key, category=category, platform="game4399")
        heat_val = round(max(12.0, 96.0 - (rank - 1) * 2.1), 1)
        records.append(
            {
                "game_uid": f"game4399:{gid}",
                "platform": "game4399",
                "external_id": gid,
                "board_key": board_key,
                "rank_pos": rank,
                "title": title,
                "developer": "4399小游戏生态",
                "raw_category": raw_cat_clean,
                "sub_category": raw_cat_clean or category,
                "category": category,
                "monetization": monetization,
                "tags": tags,
                "abstract": f"4399 {raw_cat_clean or '人气'}小游戏 · 更新于 {pub_date.strip() or '近期'}",
                "icon_url": icon,
                "game_url": f"https://www.4399.com{href}",
                "heat_text": f"人气 #{rank}",
                "heat_value": heat_val,
            }
        )
        if rank >= limit:
            break
    return records


def scrape_game4399() -> tuple[list[dict[str, Any]], list[str]]:
    """Scrape live 4399 mini-game hot rankings."""
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    sources = [
        ("hot", "https://www.4399.com/flash/zph.htm"),
        ("composite", "https://www.4399.com/top/top-9.htm"),
    ]
    for board_key, url in sources:
        try:
            records.extend(_parse_4399_page(url, board_key=board_key, limit=25))
        except Exception as exc:
            errors.append(f"game4399/{board_key}: {exc}")
    return records, errors
