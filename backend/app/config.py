from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("MINIGAME_RADAR_DATA_DIR", str(ROOT_DIR / "data")))
AI_DIR = Path(os.getenv("MINIGAME_RADAR_AI_DIR", str(ROOT_DIR / "ai")))
DB_PATH = Path(os.getenv("MINIGAME_RADAR_DB_PATH", str(DATA_DIR / "minigame_radar.db")))
FRONTEND_DIR = ROOT_DIR / "frontend"

LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
LLM_BASE_URL = (os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"

HTTP_TIMEOUT = int(os.getenv("MINIGAME_RADAR_TIMEOUT", "12"))

PLATFORMS = [
    {
        "key": "wechat",
        "name": "微信小游戏",
        "short": "微信",
        "badge_color": "#07C160",
        "channel": "微信小游戏主战场",
        "tagline": "应用宝官方实时同步 · 覆盖畅销(IAP)、热门(IAA)、新游与分类精选",
        "boards": [
            {"key": "bestsell", "name": "畅销榜 (IAP)", "metric_label": "畅销排名", "is_new": False},
            {"key": "popular", "name": "热门人气榜 (IAA)", "metric_label": "人气热度", "is_new": False},
            {"key": "newgame", "name": "新游风向榜", "metric_label": "新游势能", "is_new": True},
            {"key": "featured", "name": "分类频道精选", "metric_label": "频道热度", "is_new": False},
        ],
    },
    {
        "key": "game4399",
        "name": "4399小游戏",
        "short": "4399",
        "badge_color": "#F59E0B",
        "channel": "经典轻度 / H5大盘",
        "tagline": "长青轻度玩法与国民级休闲小游戏流量风向标",
        "boards": [
            {"key": "hot", "name": "月度人气总榜", "metric_label": "人气排行", "is_new": False},
            {"key": "composite", "name": "综合热玩榜", "metric_label": "综合热度", "is_new": False},
        ],
    },
    {
        "key": "appstore",
        "name": "双端热游对照",
        "short": "iOS双端",
        "badge_color": "#2563EB",
        "channel": "App+小游戏双端共振",
        "tagline": "追踪 iOS 中国区免费/畅销榜与小游戏双端互通的破圈爆款",
        "boards": [
            {"key": "free", "name": "iOS 免费游戏榜", "metric_label": "免费排名", "is_new": True},
            {"key": "grossing", "name": "iOS 畅销游戏榜", "metric_label": "畅销排名", "is_new": False},
        ],
    },
]

PLATFORM_MAP = {p["key"]: p for p in PLATFORMS}
BOARD_META = {
    (p["key"], b["key"]): {**b, "platform_name": p["name"], "platform_short": p["short"]}
    for p in PLATFORMS
    for b in p["boards"]
}

# 8 大核心小游戏分类（贴合微信/抖音小游戏行业真实立项与榜单分类）
STANDARD_CATEGORIES = [
    "消除解谜",
    "塔防割草",
    "SLG策略",
    "模拟经营",
    "仙侠传奇RPG",
    "放置卡牌",
    "棋牌桌游",
    "休闲竞技",
]

# 商业化变现模式
MONETIZATION_MODES = ["IAP内购", "IAA广告", "混变(IAP+IAA)"]

# 常见已知爆款精确分类与变现模式校正（避免平台原始粗标签如“休闲益智,烧脑”掩盖真实核心玩法）
KNOWN_GAME_OVERRIDES: dict[str, dict[str, str]] = {
    "向僵尸开炮": {"category": "塔防割草", "monetization": "混变(IAP+IAA)", "sub_genre": "肉鸽塔防弹幕"},
    "向末日开炮": {"category": "塔防割草", "monetization": "混变(IAP+IAA)", "sub_genre": "末日割草SLG融合"},
    "三国：冰河时代": {"category": "SLG策略", "monetization": "IAP内购", "sub_genre": "冰雪末日三国SLG"},
    "无尽冬日": {"category": "SLG策略", "monetization": "IAP内购", "sub_genre": "冰雪末日模拟+SLG"},
    "奔奔王国": {"category": "SLG策略", "monetization": "IAP内购", "sub_genre": "轻度建造SLG"},
    "疯狂水世界": {"category": "SLG策略", "monetization": "IAP内购", "sub_genre": "海上末日生存+漫剧买量"},
    "QQ经典农场": {"category": "模拟经营", "monetization": "混变(IAP+IAA)", "sub_genre": "国民情怀社交种菜"},
    "浪漫餐厅": {"category": "模拟经营", "monetization": "混变(IAP+IAA)", "sub_genre": "二合+剧情装修经营"},
    "我的花园世界": {"category": "模拟经营", "monetization": "混变(IAP+IAA)", "sub_genre": "治愈种植花艺经营"},
    "向往的生活": {"category": "模拟经营", "monetization": "混变(IAP+IAA)", "sub_genre": "综IP田园经营"},
    "我在古代有座城": {"category": "模拟经营", "monetization": "IAP内购", "sub_genre": "古风城建模拟"},
    "暮光海岛": {"category": "模拟经营", "monetization": "混变(IAP+IAA)", "sub_genre": "海岛二合经营"},
    "开个网约车": {"category": "模拟经营", "monetization": "IAA广告", "sub_genre": "都市职业模拟"},
    "搬砖大师": {"category": "模拟经营", "monetization": "IAA广告", "sub_genre": "解压打工模拟"},
    "青云诀之伏魔": {"category": "仙侠传奇RPG", "monetization": "IAP内购", "sub_genre": "竖屏仙侠MMO"},
    "我要去修行": {"category": "仙侠传奇RPG", "monetization": "IAP内购", "sub_genre": "开箱修仙RPG"},
    "造化仙府": {"category": "仙侠传奇RPG", "monetization": "IAP内购", "sub_genre": "洞府宗门修仙"},
    "飘渺仙灵": {"category": "仙侠传奇RPG", "monetization": "IAP内购", "sub_genre": "仙侠挂机RPG"},
    "龙魂豪杰": {"category": "仙侠传奇RPG", "monetization": "IAP内购", "sub_genre": "传奇动作RPG"},
    "咸鱼之王": {"category": "放置卡牌", "monetization": "IAP内购", "sub_genre": "魔性三国放置卡牌"},
    "跃动小子": {"category": "放置卡牌", "monetization": "混变(IAP+IAA)", "sub_genre": "开箱养成RPG"},
    "甄嬛传：归来": {"category": "放置卡牌", "monetization": "IAP内购", "sub_genre": "影视IP宫廷养成"},
    "爱江山更爱美人": {"category": "放置卡牌", "monetization": "IAP内购", "sub_genre": "古风女性向换装剧情"},
    "武侠大明星": {"category": "塔防割草", "monetization": "混变(IAP+IAA)", "sub_genre": "国风武侠肉鸽割草"},
    "永远的蔚蓝星球": {"category": "塔防割草", "monetization": "混变(IAP+IAA)", "sub_genre": "合成协作塔防"},
    "太空塔防": {"category": "塔防割草", "monetization": "IAA广告", "sub_genre": "科幻炮台塔防"},
    "躺平发育": {"category": "塔防割草", "monetization": "IAA广告", "sub_genre": "非对称宿舍猛鬼塔防"},
    "猛鬼宿舍": {"category": "塔防割草", "monetization": "IAA广告", "sub_genre": "非对称微恐塔防"},
    "羊了个羊：星球": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "地狱难度堆叠三消"},
    "抓大鹅": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "3D物理堆叠寻物消除"},
    "捞火锅啊": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "美食主题排序消除"},
    "捞火锅咯": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "火锅食材分类消除"},
    "沉浸式清洁达人": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "ASMR解压收纳清洁"},
    "开心消消乐": {"category": "消除解谜", "monetization": "混变(IAP+IAA)", "sub_genre": "国民经典三消"},
    "梦幻消除战": {"category": "消除解谜", "monetization": "混变(IAP+IAA)", "sub_genre": "三消+剧情经营"},
    "一箭又一箭": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "箭头路径解谜消除"},
    "线条箭头消除": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "箭头方向逻辑消除"},
    "疯狂收杂物": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "收纳整理分类消除"},
    "解压超解压": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "多玩法解压合集"},
    "上个了车": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "挪车颜色排序消除"},
    "车位大挪移": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "停车场挪车解谜"},
    "解局达人": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "益智逻辑破局"},
    "最强解环王": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "物理套环解谜"},
    "指上消不停": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "指尖连消"},
    "合成小桃子": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "物理掉落大西瓜合成"},
    "合成水果挑战": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "水果合成消除"},
    "合成2048": {"category": "消除解谜", "monetization": "IAA广告", "sub_genre": "数字物理合成"},
    "腾讯欢乐斗地主": {"category": "棋牌桌游", "monetization": "混变(IAP+IAA)", "sub_genre": "国民经典斗地主"},
    "好友斗地主": {"category": "棋牌桌游", "monetization": "IAA广告", "sub_genre": "微信好友约局纸牌"},
    "欢乐麻将": {"category": "棋牌桌游", "monetization": "混变(IAP+IAA)", "sub_genre": "地方玩法社交麻将"},
    "天天象棋": {"category": "棋牌桌游", "monetization": "混变(IAP+IAA)", "sub_genre": "残局对弈中国象棋"},
    "升级": {"category": "棋牌桌游", "monetization": "IAA广告", "sub_genre": "传统拖拉机牌类"},
    "掼蛋": {"category": "棋牌桌游", "monetization": "混变(IAP+IAA)", "sub_genre": "国民社交掼蛋"},
    "别拦我扣篮": {"category": "休闲竞技", "monetization": "IAA广告", "sub_genre": "魔性物理篮球对战"},
    "跳一跳": {"category": "休闲竞技", "monetization": "IAA广告", "sub_genre": "微信好友排行轻竞技"},
    "台球王者": {"category": "休闲竞技", "monetization": "混变(IAP+IAA)", "sub_genre": "实时匹配桌球竞技"},
    "腾讯桌球": {"category": "休闲竞技", "monetization": "混变(IAP+IAA)", "sub_genre": "好友约战桌球"},
    "汤姆猫跑酷": {"category": "休闲竞技", "monetization": "混变(IAP+IAA)", "sub_genre": "经典竖屏跑酷"},
}


def normalize_category(raw_cat: str, tags: list[str] | None = None, title: str = "", abstract: str = "") -> str:
    """Map platform raw categories/tags/title into unified 8 mini-game categories."""
    if title in KNOWN_GAME_OVERRIDES:
        return KNOWN_GAME_OVERRIDES[title]["category"]
    joined = f"{title} {raw_cat} {' '.join(tags or [])} {abstract}"
    rules = [
        ("棋牌桌游", ["斗地主", "麻将", "象棋", "掼蛋", "棋牌", "纸牌", "升级", "围棋", "五子棋", "扑克", "桌游"]),
        ("塔防割草", ["塔防", "僵尸", "开炮", "割草", "肉鸽", "roguelike", "猛鬼", "躺平", "保卫", "炮台", "射手", "生存"]),
        ("SLG策略", ["SLG", "slg", "冰河", "冬日", "王国", "帝国", "国战", "争霸", "三国", "主公", "水世界", "策略", "战棋"]),
        ("仙侠传奇RPG", ["仙侠", "修仙", "修真", "修行", "仙府", "仙灵", "伏魔", "青云", "传奇", "霸业", "MMO", "角色扮演", "武侠", "江湖", "龙魂"]),
        ("模拟经营", ["农场", "餐厅", "花园", "经营", "模拟", "有座城", "海岛", "向往的生活", "房东", "网约车", "开店", "搬砖", "老板", "种田", "装扮", "掌柜"]),
        ("放置卡牌", ["卡牌", "放置", "挂机", "咸鱼", "开箱", "养成", "甄嬛", "宫廷", "美人", "召唤", "英雄", "冒险"]),
        ("消除解谜", ["消除", "消消", "羊了个羊", "抓大鹅", "火锅", "解压", "清洁", "收纳", "杂物", "螺丝", "挪车", "上个了车", "车位", "箭头", "解谜", "解密", "解环", "解局", "合成", "2048", "连连看", "烧脑", "脑洞", "益智"]),
        ("休闲竞技", ["竞技", "跑酷", "台球", "桌球", "篮球", "扣篮", "足球", "跳一跳", "派对", "乱斗", "对抗", "动作", "射击", "空战", "赛车", "狗来了", "老师别回头"]),
    ]
    for cat, kws in rules:
        if any(k in joined for k in kws):
            return cat
    return "消除解谜"


def infer_monetization(title: str, board_key: str = "", category: str = "", platform: str = "") -> str:
    """Infer primary monetization mode (IAP / IAA / Hybrid)."""
    if title in KNOWN_GAME_OVERRIDES:
        return KNOWN_GAME_OVERRIDES[title]["monetization"]
    if board_key == "bestsell" or board_key == "grossing":
        if category in ("SLG策略", "仙侠传奇RPG", "放置卡牌"):
            return "IAP内购"
        return "混变(IAP+IAA)"
    if board_key in ("popular", "newgame") or platform == "game4399":
        if category in ("消除解谜", "休闲竞技"):
            return "IAA广告"
        return "混变(IAP+IAA)"
    if category in ("SLG策略", "仙侠传奇RPG"):
        return "IAP内购"
    if category == "消除解谜":
        return "IAA广告"
    return "混变(IAP+IAA)"


SIZE_TIERS = ["超轻 (<30MB)", "轻中度 (30-150MB)", "中重度 (150MB-1GB)", "重度 (>1GB)"]


def format_size_mb(size_mb: float) -> str:
    """Format size in MB into human-readable MB/GB label."""
    if size_mb <= 0:
        return "未知"
    if size_mb >= 1024:
        return f"{size_mb / 1024:.2f} GB"
    if size_mb >= 100:
        return f"{size_mb:.0f} MB"
    if size_mb >= 10:
        return f"{size_mb:.1f} MB"
    return f"{size_mb:.2f} MB"


def classify_size_tier(size_mb: float) -> str:
    """Classify game package size into 4 standard tiers."""
    if size_mb <= 0:
        return "超轻 (<30MB)"
    if size_mb < 30:
        return "超轻 (<30MB)"
    if size_mb < 150:
        return "轻中度 (30-150MB)"
    if size_mb < 1024:
        return "中重度 (150MB-1GB)"
    return "重度 (>1GB)"


def estimate_wechat_size(category: str, monetization: str = "", title: str = "") -> tuple[float, str, str]:
    """Estimate WeChat mini-game cloud package + CDN resource footprint when apk_size=0."""
    # WeChat mini-games enforce <=4MB main package + <=30MB subpackages + dynamic CDN assets
    if category in ("SLG策略", "仙侠传奇RPG"):
        mb = 128.0 if monetization == "IAP内购" else 88.0
        return mb, f"约 {int(mb)} MB (云端分包)", "estimated_wechat"
    if category in ("塔防割草", "放置卡牌"):
        mb = 68.0 if monetization != "IAA广告" else 26.0
        return mb, f"约 {int(mb)} MB (云端分包)", "estimated_wechat"
    if category == "模拟经营":
        mb = 56.0 if monetization != "IAA广告" else 22.0
        return mb, f"约 {int(mb)} MB (云端分包)", "estimated_wechat"
    if category == "棋牌桌游":
        mb = 28.0
        return mb, f"约 {int(mb)} MB (免下载)", "estimated_wechat"
    if category == "休闲竞技":
        mb = 24.0
        return mb, f"约 {int(mb)} MB (免下载)", "estimated_wechat"
    # 消除解谜 / 默认轻度小游戏
    mb = 18.0 if monetization == "IAA广告" else 36.0
    return mb, f"约 {int(mb)} MB (免下载)", "estimated_wechat"

