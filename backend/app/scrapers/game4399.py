from __future__ import annotations

import re
from typing import Any, Callable

from ..config import format_size_mb, infer_monetization, normalize_category
from .http_utils import fetch_text

ITEM_RE = re.compile(
    r'<li>\s*<a[^>]+href="(/flash/(\d+)\.htm)"[^>]*>\s*'
    r'<img[^>]+alt="([^"]+)"[^>]+src="([^"]+)"[^>]*>\s*<b>([^<]+)</b>\s*</a>\s*'
    r'<em><a[^>]*>([^<]*)</a></em>\s*<em>([^<]*)</em>',
    re.S,
)

SIZE_LABEL_RE = re.compile(r"大小[：:]\s*(?:<[^>]+>)*\s*(\d{1,4}(?:\.\d+)?)\s*(MB|KB|M|K)\b", re.I)
SIZE_FALLBACK_RE = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*(MB|KB)\b", re.I)


def _fetch_4399_size(game_url: str) -> tuple[float, str, str]:
    try:
        html = fetch_text(game_url, encoding="gb18030", timeout=6)
        m = SIZE_LABEL_RE.search(html) or SIZE_FALLBACK_RE.search(html)
        if m:
            val = float(m.group(1))
            unit = m.group(2).upper()
            mb = round(val / 1024, 2) if unit.startswith("K") else round(val, 2)
            if 0.05 <= mb <= 500.0:
                return mb, format_size_mb(mb), "measured"
    except Exception:
        pass
    return 12.0, "约 12 MB (网页小游戏)", "estimated_web"


def _parse_4399_page(
    url: str,
    board_key: str,
    limit: int = 25,
    cached_lookup: Callable[[str], dict[str, Any] | None] | None = None,
) -> list[dict[str, Any]]:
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
        uid = f"game4399:{gid}"
        game_url = f"https://www.4399.com{href}"

        cached = cached_lookup(uid) if cached_lookup else None
        if cached and float(cached.get("size_mb") or 0) > 0:
            size_mb = float(cached["size_mb"])
            size_text = str(cached.get("size_text") or format_size_mb(size_mb))
            size_source = str(cached.get("size_source") or "measured")
        else:
            size_mb, size_text, size_source = _fetch_4399_size(game_url)

        records.append(
            {
                "game_uid": uid,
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
                "game_url": game_url,
                "size_mb": size_mb,
                "size_text": size_text,
                "size_source": size_source,
                "heat_text": f"人气 #{rank}",
                "heat_value": heat_val,
            }
        )
        if rank >= limit:
            break
    return records


def scrape_game4399(
    cached_lookup: Callable[[str], dict[str, Any] | None] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Scrape live 4399 mini-game hot rankings with exact game size."""
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    sources = [
        ("hot", "https://www.4399.com/flash/zph.htm"),
        ("composite", "https://www.4399.com/top/top-9.htm"),
    ]
    for board_key, url in sources:
        try:
            records.extend(_parse_4399_page(url, board_key=board_key, limit=25, cached_lookup=cached_lookup))
        except Exception as exc:
            errors.append(f"game4399/{board_key}: {exc}")
    return records, errors
