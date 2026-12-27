from __future__ import annotations

from typing import Any

from ..config import format_size_mb, infer_monetization, normalize_category
from .http_utils import fetch_json

APPSTORE_FEEDS = [
    ("free", "https://itunes.apple.com/cn/rss/topfreeapplications/limit=25/genre=6014/json"),
    ("grossing", "https://itunes.apple.com/cn/rss/topgrossingapplications/limit=25/genre=6014/json"),
]


def _batch_lookup_sizes(app_ids: list[str]) -> dict[str, float]:
    """Fetch exact fileSizeBytes for all iOS apps in a single iTunes Lookup API call."""
    uniq = sorted({i for i in app_ids if i and i.isdigit()})
    if not uniq:
        return {}
    sizes: dict[str, float] = {}
    for start in range(0, len(uniq), 50):
        chunk = uniq[start : start + 50]
        try:
            url = f"https://itunes.apple.com/lookup?country=cn&id={','.join(chunk)}"
            data = fetch_json(url)
            for res in data.get("results", []) or []:
                tid = str(res.get("trackId") or "")
                b = int(res.get("fileSizeBytes") or 0)
                if tid and b > 0:
                    sizes[tid] = round(b / (1024 * 1024), 2)
        except Exception:
            continue
    return sizes


def scrape_appstore() -> tuple[list[dict[str, Any]], list[str]]:
    """Scrape Apple App Store CN Games RSS feeds + exact fileSizeBytes via iTunes Lookup."""
    records: list[dict[str, Any]] = []
    errors: list[str] = []

    for board_key, url in APPSTORE_FEEDS:
        try:
            payload = fetch_json(url)
            entries = payload.get("feed", {}).get("entry", []) or []
            for idx, entry in enumerate(entries, start=1):
                raw_name = str(entry.get("im:name", {}).get("label") or "").strip()
                title = raw_name.split(" - ")[0].strip()
                app_id = str(entry.get("id", {}).get("attributes", {}).get("im:id") or idx)
                dev = str(entry.get("im:artist", {}).get("label") or "").strip()
                raw_cat = str(entry.get("category", {}).get("attributes", {}).get("label") or "").strip()
                summary = str(entry.get("summary", {}).get("label") or "").strip()[:140]
                imgs = entry.get("im:image") or []
                icon = str(imgs[-1].get("label") or "") if imgs else ""
                link_obj = entry.get("link")
                if isinstance(link_obj, list):
                    game_url = str(link_obj[0].get("attributes", {}).get("href") or "")
                elif isinstance(link_obj, dict):
                    game_url = str(link_obj.get("attributes", {}).get("href") or "")
                else:
                    game_url = ""

                tags = [raw_cat] if raw_cat else []
                tags.append("双端对照")
                category = normalize_category(raw_cat, tags, title, summary)
                monetization = infer_monetization(title, board_key=board_key, category=category, platform="appstore")
                heat_val = round(max(12.0, 98.0 - (idx - 1) * 2.2), 1)
                prefix = "免费榜" if board_key == "free" else "畅销榜"

                records.append(
                    {
                        "game_uid": f"appstore:{app_id}",
                        "platform": "appstore",
                        "external_id": app_id,
                        "board_key": board_key,
                        "rank_pos": idx,
                        "title": title,
                        "developer": dev or "App Store 发行商",
                        "raw_category": raw_cat,
                        "sub_category": raw_cat or category,
                        "category": category,
                        "monetization": monetization,
                        "tags": tags,
                        "abstract": summary or f"iOS 中国区{prefix}第 {idx} 名",
                        "icon_url": icon,
                        "game_url": game_url,
                        "size_mb": 0.0,
                        "size_text": "",
                        "size_source": "",
                        "heat_text": f"iOS{prefix} #{idx}",
                        "heat_value": heat_val,
                    }
                )
        except Exception as exc:
            errors.append(f"appstore/{board_key}: {exc}")

    # Enrich all App Store records with exact fileSizeBytes in one batch lookup
    size_map = _batch_lookup_sizes([r["external_id"] for r in records])
    for r in records:
        mb = size_map.get(r["external_id"], 0.0)
        if mb > 0:
            r["size_mb"] = mb
            r["size_text"] = format_size_mb(mb)
            r["size_source"] = "measured"
        else:
            r["size_text"] = "未知"
            r["size_source"] = ""

    return records, errors
