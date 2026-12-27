from __future__ import annotations

import json
import urllib.request
from typing import Any

from ..config import HTTP_TIMEOUT

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def fetch_text(url: str, *, encoding: str = "utf-8", timeout: int = HTTP_TIMEOUT, headers: dict[str, str] | None = None) -> str:
    merged = {**DEFAULT_HEADERS, **(headers or {})}
    req = urllib.request.Request(url, headers=merged)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return raw.decode(encoding, errors="ignore")


def fetch_json(url: str, *, timeout: int = HTTP_TIMEOUT, headers: dict[str, str] | None = None) -> Any:
    text = fetch_text(url, encoding="utf-8", timeout=timeout, headers=headers)
    return json.loads(text)
