from __future__ import annotations

import json
import re
from typing import Any

from ..config import KNOWN_GAME_OVERRIDES, estimate_wechat_size, format_size_mb, infer_monetization, normalize_category
from .http_utils import fetch_text

NEXT_DATA_RE = re.compile(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)

WECHAT_RANK_PAGES = [
    ("bestsell", "https://sj.qq.com/wechat-game/best-sell-game-rank"),
    ("popular", "https://sj.qq.com/wechat-game/popular-game-rank"),
    ("newgame", "https://sj.qq.com/wechat-game/new-game-rank"),
]

CATEGORY_CARD_MAP = {
    "YYB_HOME_WECHAT_GAME_CATEGORY_1": "休闲小游戏",
    "YYB_HOME_WECHAT_GAME_CATEGORY_2": "角色小游戏",
    "YYB_HOME_WECHAT_GAME_CATEGORY_3": "棋牌小游戏",
    "YYB_HOME_WECHAT_GAME_CATEGORY_4": "竞技小游戏",
    "YYB_HOME_WECHAT_GAME_CATEGORY_5": "动作小游戏",
    "YYB_HOME_WECHAT_GAME_CATEGORY_7": "其他小游戏",
}


def _extract_next_components(html: str) -> list[dict[str, Any]]:
    m = NEXT_DATA_RE.search(html)
    if not m:
        return []
    data = json.loads(m.group(1))
    return (
        data.get("props", {})
        .get("pageProps", {})
        .get("dynamicCardResponse", {})
        .get("data", {})
        .get("components", [])
    )


def _normalize_item(item: dict[str, Any], board_key: str, rank_pos: int, channel_hint: str = "") -> dict[str, Any] | None:
    title = str(item.get("name") or "").strip()
    pkg = str(item.get("pkg_name") or item.get("app_id") or "").strip()
    if not title or not pkg:
        return None

    raw_tags = [t.strip() for t in str(item.get("tags") or "").split(",") if t.strip()]
    if channel_hint and channel_hint not in raw_tags:
        raw_tags.append(channel_hint)

    developer = str(item.get("developer") or item.get("operator") or "").strip()
    icon = str(item.get("icon") or "").strip()
    intro = str(item.get("editor_intro") or item.get("show_text") or "").strip()
    category = normalize_category(channel_hint, raw_tags, title, intro)
    monetization = infer_monetization(title, board_key=board_key, category=category, platform="wechat")
    sub_genre = KNOWN_GAME_OVERRIDES.get(title, {}).get("sub_genre") or (raw_tags[0] if raw_tags else category)

    raw_bytes = int(str(item.get("apk_size") or "0").strip() or "0")
    if raw_bytes > 0:
        size_mb = round(raw_bytes / (1024 * 1024), 2)
        size_text = format_size_mb(size_mb)
        size_source = "measured"
    else:
        size_mb, size_text, size_source = estimate_wechat_size(category, monetization, title)

    # Synthetic normalized heat index derived from official rank position
    heat_val = round(max(10.0, 100.0 - (rank_pos - 1) * 2.4), 1)
    heat_prefix = {
        "bestsell": "畅销指数",
        "popular": "人气指数",
        "newgame": "新游势能",
        "featured": "频道热度",
    }.get(board_key, "热度")

    return {
        "game_uid": f"wechat:{pkg}",
        "platform": "wechat",
        "external_id": pkg,
        "board_key": board_key,
        "rank_pos": rank_pos,
        "title": title,
        "developer": developer or "微信小游戏团队",
        "raw_category": channel_hint or (raw_tags[0] if raw_tags else ""),
        "sub_category": sub_genre,
        "category": category,
        "monetization": monetization,
        "tags": raw_tags,
        "abstract": intro or f"{sub_genre} · 微信小游戏{heat_prefix}热门在榜作品",
        "icon_url": icon,
        "game_url": f"https://sj.qq.com/appdetail/{pkg}",
        "size_mb": size_mb,
        "size_text": size_text,
        "size_source": size_source,
        "heat_text": f"{heat_prefix} #{rank_pos}",
        "heat_value": heat_val,
    }


def scrape_wechat() -> tuple[list[dict[str, Any]], list[str]]:
    """Scrape live WeChat Mini-Game rankings from Tencent App Store (sj.qq.com/wechat-game)."""
    records: list[dict[str, Any]] = []
    errors: list[str] = []

    for board_key, url in WECHAT_RANK_PAGES:
        try:
            html = fetch_text(url)
            comps = _extract_next_components(html)
            items = comps[0].get("data", {}).get("itemData", []) if comps else []
            rank = 0
            for it in items:
                rank += 1
                rec = _normalize_item(it, board_key=board_key, rank_pos=rank)
                if rec:
                    records.append(rec)
        except Exception as exc:
            errors.append(f"wechat/{board_key}: {exc}")

    # Also aggregate the 6 official WeChat mini-game category channels into 'featured'
    try:
        home_html = fetch_text("https://sj.qq.com/wechat-game")
        comps = _extract_next_components(home_html)
        seen_featured: set[str] = set()
        rank = 0
        for comp in comps:
            cid = comp.get("cardId", "")
            if cid not in CATEGORY_CARD_MAP:
                continue
            ch_label = CATEGORY_CARD_MAP[cid]
            for it in comp.get("data", {}).get("itemData", []):
                pkg = str(it.get("pkg_name") or it.get("app_id") or "").strip()
                if not pkg or pkg in seen_featured:
                    continue
                seen_featured.add(pkg)
                rank += 1
                rec = _normalize_item(it, board_key="featured", rank_pos=rank, channel_hint=ch_label)
                if rec:
                    records.append(rec)
    except Exception as exc:
        errors.append(f"wechat/featured: {exc}")

    return records, errors
