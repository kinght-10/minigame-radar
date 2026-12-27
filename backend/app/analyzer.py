from __future__ import annotations

import itertools
import re
from collections import Counter, defaultdict
from typing import Any

from .config import PLATFORM_MAP, STANDARD_CATEGORIES

# 18 个高频爆款机制 / 获客 / 商业化标签提取规则
MECHANIC_RULES: list[tuple[str, list[str]]] = [
    ("肉鸽割草", ["僵尸", "开炮", "割草", "肉鸽", "大明星", "弹幕", "末日", "生存"]),
    ("冰雪/末日SLG", ["冰河", "冬日", "水世界", "末日", "王国", "生存", "城"]),
    ("排序/堆叠消除", ["羊了个羊", "抓大鹅", "火锅", "上个了车", "挪车", "车位", "箭头", "消除", "消消", "解环", "收杂物"]),
    ("二合/装修经营", ["餐厅", "花园", "海岛", "向往", "农场", "古", "经营", "合成", "2048", "桃子", "水果"]),
    ("ASMR解压收纳", ["清洁", "沉浸式", "解压", "收纳", "杂物", "螺丝", "搬砖"]),
    ("怀旧国民IP", ["QQ", "经典", "农场", "甄嬛", "斗地主", "麻将", "象棋", "造梦", "弹弹堂", "植物大战僵尸", "三国", "西游", "汤姆猫"]),
    ("微信社交裂变", ["羊了个羊", "抓大鹅", "农场", "好友", "斗地主", "麻将", "跳一跳", "掼蛋", "升级", "桌球"]),
    ("竖屏单手爽玩", ["开炮", "塔防", "消除", "合成", "修仙", "修行", "开箱", "跃动", "咸鱼", "跑酷"]),
    ("微恐/非对称对抗", ["猛鬼", "躺平", "僵尸", "末日", "老师别回头", "狗来了", "迷城"]),
    ("开箱/数值养成", ["修行", "跃动", "咸鱼", "造化", "仙府", "伏魔", "仙灵", "龙魂", "挖宝"]),
    ("漫剧/抽象买量", ["水世界", "冰河", "冬日", "开炮", "有座城", "甄嬛", "网约车"]),
    ("古风/国潮题材", ["三国", "武侠", "古代", "甄嬛", "青云", "仙府", "仙灵", "主公", "江山", "造梦"]),
    ("轻竞技/对战", ["台球", "桌球", "扣篮", "篮球", "空战", "竞技", "乱斗", "对抗", "跳一跳"]),
    ("双端互通", ["双端对照", "无尽冬日", "疯狂水世界", "向僵尸开炮", "三国：冰河时代", "开心消消乐", "蛋仔"]),
]


def extract_ai_tags(game: dict[str, Any]) -> list[str]:
    text = " ".join(
        [
            str(game.get("title") or ""),
            str(game.get("sub_category") or ""),
            str(game.get("raw_category") or ""),
            str(game.get("abstract") or ""),
            " ".join(game.get("tags") or []),
        ]
    )
    found: list[str] = []
    for tag, kws in MECHANIC_RULES:
        if any(k in text for k in kws):
            found.append(tag)
    if not found:
        cat = game.get("category") or "消除解谜"
        fallback_map = {
            "消除解谜": ["排序/堆叠消除", "竖屏单手爽玩"],
            "塔防割草": ["肉鸽割草", "竖屏单手爽玩"],
            "SLG策略": ["冰雪/末日SLG", "漫剧/抽象买量"],
            "模拟经营": ["二合/装修经营", "竖屏单手爽玩"],
            "仙侠传奇RPG": ["开箱/数值养成", "古风/国潮题材"],
            "放置卡牌": ["开箱/数值养成", "竖屏单手爽玩"],
            "棋牌桌游": ["微信社交裂变", "怀旧国民IP"],
            "休闲竞技": ["轻竞技/对战", "微信社交裂变"],
        }
        found.extend(fallback_map.get(cat, ["竖屏单手爽玩"]))
    return found[:4]


def compute_game_scores(
    entry: dict[str, Any],
    *,
    board_count: int = 1,
    rank_delta: int = 0,
    delta_status: str = "flat",
    streak_days: int = 1,
    ai_tags: list[str] | None = None,
) -> dict[str, Any]:
    rank = int(entry.get("rank_pos") or 20)
    board_key = entry.get("board_key", "")
    monetization = entry.get("monetization", "")
    tags = ai_tags or []

    # 1. 榜单穿透分 (rank_power)
    rank_power = max(55.0, min(99.0, 99.0 - (rank - 1) * 1.45 + (board_count - 1) * 4.5))
    # 2. 玩法/机制创新分 (gameplay_score)
    gameplay = 74.0 + min(len(tags) * 4.2, 16.0) + (5.0 if board_key == "newgame" else 0.0)
    gameplay = min(97.0, gameplay)
    # 3. 获客与裂变势能 (viral_score)
    viral = 72.0 + (8.0 if "微信社交裂变" in tags or "漫剧/抽象买量" in tags else 0.0)
    if delta_status == "new":
        viral += 6.0
    elif rank_delta > 0:
        viral += min(rank_delta * 1.2, 10.0)
    viral = min(98.0, viral)
    # 4. 商业化变现深度 (monetization_score)
    if monetization == "IAP内购":
        mon_score = 90.0 if board_key == "bestsell" else 84.0
    elif monetization == "混变(IAP+IAA)":
        mon_score = 92.0 if board_key == "bestsell" else 86.0
    else:
        mon_score = 81.0 if rank <= 10 else 75.0
    # 5. 留存与生命周期粘性 (retention_score)
    retention = min(97.0, 74.0 + min(streak_days * 3.0, 14.0) + (6.0 if rank <= 8 else 0.0))

    overall = round(
        rank_power * 0.28 + gameplay * 0.20 + viral * 0.22 + mon_score * 0.16 + retention * 0.14,
        1,
    )
    return {
        "ai_score": overall,
        "dimensions": {
            "rank_power": round(rank_power, 1),
            "gameplay": round(gameplay, 1),
            "viral": round(viral, 1),
            "monetization": round(mon_score, 1),
            "retention": round(retention, 1),
        },
    }


def analyze_game_heuristic(entry: dict[str, Any], scores: dict[str, Any]) -> dict[str, Any]:
    """Structured viral breakdown fallback when no curated Antigravity AI breakdown exists."""
    title = entry["title"]
    cat = entry.get("category", "消除解谜")
    sub = entry.get("sub_category") or cat
    mon = entry.get("monetization", "混变(IAP+IAA)")
    plat = entry.get("platform_name") or PLATFORM_MAP.get(entry["platform"], {}).get("name", entry["platform"])
    board = entry.get("board_name", entry.get("board_key", ""))
    rank = entry.get("rank_pos", 1)
    tags = entry.get("ai_tags") or extract_ai_tags(entry)
    tag_str = " + ".join(tags[:3]) if tags else sub

    category_templates = {
        "消除解谜": {
            "why": f"精准踩中「3 秒看懂规则 + 强视觉解压反馈」的微信端碎片时间红利，通过「{tag_str}」把经典消除包装成更具代入感的日常场景，大幅压低买量点击成本（CTR 显著优于传统三消）。",
            "loop": "「开局极简 10 秒必爽 → 中段空间/步数骤紧制造卡关焦虑 → 看激励视频拿道具/槽位破局 → 通关排行榜与好友晒分」高频短周期循环。",
            "acq": "短视频/信息流前 3 秒「强迫症整理/惊险差一步失败」实录素材 + 微信群求助复活与地域榜竞争。",
            "profile": "泛娱乐休闲用户、通勤/睡前碎片时间玩家，女性与 25–45 岁大众人群占比高。",
            "takeaway": "消除赛道已进入「微题材换皮 + 物理反馈升级」阶段，用烟火气生活题材（火锅/收纳/挪车）替代抽象方块，能显著拉低获客 CPI。",
        },
        "塔防割草": {
            "why": f"将中重度肉鸽策略压缩进单手竖屏 3 分钟一局的轻量化体验，用「{tag_str}」提供极高密度的技能三选一正反馈与清屏爽感，天然兼顾 IAA 广告变现与 IAP 数值付费。",
            "loop": "「局内肉鸽技能构筑 → 弹幕清屏数值暴涨 → Boss 战卡点触发看广告刷新/抽卡 → 局外装备宝石养成解锁新流派」双循环。",
            "acq": "「极限残血翻盘 / 满屏割草清屏」高爽感买量视频 + 战力排行榜与组队副本社交。",
            "profile": "22–40 岁男性玩家为主，偏爱策略构筑（BD）、割草解压与轻量数值成长。",
            "takeaway": "塔防割草的核心壁垒在「局内技能联动爽感」与「前 7 日养成平滑度」，建议通过“副玩法试玩买量 + 局内混变”平衡 ROI。",
        },
        "SLG策略": {
            "why": f"采用「轻度模拟经营/副玩法包装 + 重度 SLG 联盟对抗」的破圈范式，用极低门槛的前 30 分钟经营体验承接泛用户，再自然过渡到高 ARPPU 的联盟 GVG 付费深水区。",
            "loop": "「采集建造拯救庇护所（前 30 分钟留存钩子）→ 英雄养成与战力解锁 → 加入联盟大地图集结争霸 → 赛季制荣誉与社交绑定」长线循环。",
            "acq": "强剧情/反转短剧与 AI 漫剧素材买量 + 末日/三国强认知题材降维吸量。",
            "profile": "28–50 岁高净值男性策略玩家为主，具备强社交荣誉诉求与长线付费能力。",
            "takeaway": "纯硬核 SLG 在小游戏端买量成本已畸高，必须用「模拟经营/生存建造/割草」做前置漏斗，先把泛流量洗进来再分层转化。",
        },
        "模拟经营": {
            "why": f"以「{tag_str}」构建低压力、强治愈的持续正向成长体验，结合二合/订单交付或怀旧情怀社交，让玩家在碎片时间里不断获得“一步步变好”的掌控感。",
            "loop": "「收集/合成资源 → 完成订单赚金币 → 解锁新建筑/剧情/装扮 → 好友互访/偷菜/比拼繁荣度」长线休闲循环。",
            "acq": "治愈画风/反差逆袭剧情买量素材 + 微信好友互助、偷菜、送体力等天然社交裂变。",
            "profile": "女性玩家、轻度休闲及怀旧向大众用户，日均打开频次高、留存曲线平缓。",
            "takeaway": "模拟经营爆款的关键是「视觉资产的收集满足感 + 轻社交回流钩子」，接入“二合”或“短剧剧情”可显著提升前 3 日留存。",
        },
        "仙侠传奇RPG": {
            "why": f"依托成熟数值框架与竖屏全自动挂机交互，精准承接微信生态内 30–50 岁下沉与中年男性用户的碎片爽感与社交攀比需求，付费转化直接高效。",
            "loop": "「3 秒满屏光柱爆装 → 一键自动推图飞升 → 跨服 Boss/宗门战激发付费攀比 → 滚服生态与 VIP 专属特权」经典变现循环。",
            "acq": "高对比度爆装备/战力飙升买量素材 + IP 情怀/明星代言/福利码引流。",
            "profile": "30–50 岁成熟男性用户为主，偏好零操作门槛、强数值反馈与公会社交。",
            "takeaway": "传统 RPG 在小游戏端要突围，需在题材包装（如宗门洞府、开箱修仙）与前 10 分钟福利节奏上做出差异化视觉冲击。",
        },
        "放置卡牌": {
            "why": f"把重度卡牌养成简化为「开箱/挂机收菜 + 魔性美术/强 IP 叙事」，大幅降低前期理解成本，靠高频抽卡刺激与阵容克制策略维持中长线付费。",
            "loop": "「离线挂机领海量资源 → 爽快十连抽/开箱出金 → 英雄升星配队推塔 → 竞技场与公会战检验战力」中轻度循环。",
            "acq": "魔性搞怪画风/影视 IP 名场面买量 + 「上线送千抽」高转化福利钩子。",
            "profile": "上班族摸鱼玩家与卡牌养成爱好者，习惯每天多次短时登录收菜。",
            "takeaway": "小游戏卡牌拼的不是美术堆料，而是「美术辨识度（魔性/国潮/IP）+ 极速前 5 分钟爽快抽卡体验」。",
        },
        "棋牌桌游": {
            "why": f"背靠微信天然熟人关系链与国民级规则零学习门槛，通过好友约局、地方特色玩法与残局挑战实现极低买量成本的超高自然留存。",
            "loop": "「1 秒匹配/拉微信好友开房 → 几分钟一局高频博弈 → 胜负情绪与连胜排行刺激 → 每日福利/赛事回流」常青循环。",
            "acq": "微信群分享约局、好友对战卡片、地方棋牌圈层口碑自传播。",
            "profile": "全年龄段国民大众用户，中老年与下沉市场粘性极高。",
            "takeaway": "棋牌赛道头部集中度高，新入局者需切入细分地方玩法（如掼蛋/升级）或「棋牌+轻度肉鸽/残局解谜」微创新。",
        },
        "休闲竞技": {
            "why": f"将竞技对抗压缩进 1–3 分钟极短对局，靠物理魔性操作或好友排行刺激胜负欲，极易在微信群与短视频平台触发自发录屏与挑战分享。",
            "loop": "「即时匹配/好友同台 → 魔性操作反差笑点或极限翻盘 → 段位/好友榜超越提示 → 发起复仇或分享战绩」短平快循环。",
            "acq": "短视频搞笑翻车/神操作切片 + 微信好友排行榜超越提醒。",
            "profile": "年轻泛娱乐用户与碎片时间轻度竞技爱好者，社交分享意愿强。",
            "takeaway": "轻竞技小游戏成败在「操作手感与戏剧性瞬间」，务必设计让玩家想截屏/发群炫耀的结算卡片。",
        },
    }
    tpl = category_templates.get(cat, category_templates["消除解谜"])
    return {
        "engine": "radar-heuristic-v1",
        "one_liner": f"{plat}{board} #{rank}（{cat} · {mon}）：以「{tag_str}」切中微信生态高转化场景，AI 爆火潜力分 {scores['ai_score']}。",
        "why_viral": tpl["why"],
        "core_loop": tpl["loop"],
        "monetization_detail": f"当前归类为【{mon}】：结合「{sub}」节奏，通过关键卡点激励视频（复活/翻倍/道具）与成长礼包/通行证实现 LTV 最大化。",
        "acquisition_hook": tpl["acq"],
        "player_profile": tpl["profile"],
        "strengths": [
            f"位列{plat}{board}第 {rank} 名，已在真实流量池验证核心留存与转化模型",
            f"玩法聚焦「{tag_str}」，前 30 秒上手门槛低，适配小游戏即点即玩场景",
            f"变现模式（{mon}）与当前榜单生态高度匹配，具备清晰商业闭环",
        ],
        "risks": [
            f"「{cat}」赛道买量竞争加剧，同类微换皮产品生命周期普遍承压",
            "若中后期缺乏新关卡/新社交活动承接，30 日留存易出现断崖下滑",
        ],
        "dev_takeaway": tpl["takeaway"],
    }


def build_radar_insights(
    entries: list[dict[str, Any]],
    *,
    prev_entries: list[dict[str, Any]] | None = None,
    week_ago_entries: list[dict[str, Any]] | None = None,
    curated_pitches: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    # Deduplicate by game_uid
    unique_games: dict[str, dict[str, Any]] = {}
    game_boards: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for e in entries:
        uid = e["game_uid"]
        game_boards[uid].append(e)
        if uid not in unique_games or e["ai_score"] > unique_games[uid]["ai_score"]:
            unique_games[uid] = e

    total_unique = max(len(unique_games), 1)

    # 1. Category distribution + 7d delta
    week_cat_share: dict[str, float] = {}
    if week_ago_entries:
        week_unique = {e["game_uid"]: e for e in week_ago_entries}
        wt = max(len(week_unique), 1)
        wc = Counter(g["category"] for g in week_unique.values())
        week_cat_share = {k: round(v * 100.0 / wt, 1) for k, v in wc.items()}

    cat_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for g in unique_games.values():
        cat_groups[g["category"]].append(g)

    category_distribution = []
    for cat in STANDARD_CATEGORIES:
        items = cat_groups.get(cat, [])
        cnt = len(items)
        share = round(cnt * 100.0 / total_unique, 1)
        avg_score = round(sum(x["ai_score"] for x in items) / cnt, 1) if cnt else 0.0
        plat_counts = Counter(x["platform_short"] for x in items)
        dom_plat = plat_counts.most_common(1)[0][0] if plat_counts else "-"
        mon_counts = Counter(x["monetization"] for x in items)
        dom_mon = mon_counts.most_common(1)[0][0] if mon_counts else "-"
        delta_7d = round(share - week_cat_share[cat], 1) if cat in week_cat_share else None
        category_distribution.append(
            {
                "category": cat,
                "count": cnt,
                "share": share,
                "share_delta_7d": delta_7d,
                "avg_ai_score": avg_score,
                "dominant_platform": dom_plat,
                "dominant_monetization": dom_mon,
            }
        )
    category_distribution.sort(key=lambda x: (-x["count"], -x["avg_ai_score"]))

    # 2. Mechanic / Viral tag radar
    tag_games: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for g in unique_games.values():
        for t in g.get("ai_tags") or []:
            tag_games[t].append(g)

    mechanic_radar = []
    for tag, items in tag_games.items():
        avg_s = round(sum(x["ai_score"] for x in items) / len(items), 1)
        top_samples = sorted(items, key=lambda x: (-x["ai_score"], x["rank_pos"]))[:3]
        mechanic_radar.append(
            {
                "tag": tag,
                "count": len(items),
                "share": round(len(items) * 100.0 / total_unique, 1),
                "avg_ai_score": avg_s,
                "samples": [x["title"] for x in top_samples],
            }
        )
    mechanic_radar.sort(key=lambda x: (-x["count"], -x["avg_ai_score"]))

    # 3. Blue-ocean mechanic co-occurrence matrix (high score x low supply)
    pair_games: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for g in unique_games.values():
        g_tags = sorted(set(g.get("ai_tags") or []))
        for a, b in itertools.combinations(g_tags, 2):
            pair_games[(a, b)].append(g)

    blue_ocean_combos = []
    for (a, b), items in pair_games.items():
        supply = len(items)
        if supply < 1 or supply > 14:
            continue
        avg_s = round(sum(x["ai_score"] for x in items) / supply, 1)
        scarcity_bonus = max(0.0, 12.0 - supply * 1.4)
        bo_index = round(min(98.0, avg_s * 0.88 + scarcity_bonus), 1)
        comp_label = "低供给蓝海" if supply <= 3 else ("成长机会带" if supply <= 7 else "主流红海")
        dom_plat = Counter(x["platform_short"] for x in items).most_common(1)[0][0]
        top_b = sorted(items, key=lambda x: (-x["ai_score"], x["rank_pos"]))[:3]
        blue_ocean_combos.append(
            {
                "pair": f"{a} + {b}",
                "tags": [a, b],
                "supply_count": supply,
                "avg_ai_score": avg_s,
                "blue_ocean_index": bo_index,
                "competition_label": comp_label,
                "dominant_platform": dom_plat,
                "benchmarks": [
                    {
                        "game_uid": x["game_uid"],
                        "title": x["title"],
                        "platform_short": x["platform_short"],
                        "rank_pos": x["rank_pos"],
                    }
                    for x in top_b
                ],
            }
        )
    blue_ocean_combos.sort(key=lambda x: (-x["blue_ocean_index"], x["supply_count"]))
    blue_ocean_combos = blue_ocean_combos[:9]

    # 4. Platform / Board x Category preference matrix
    matrix_rows = []
    # Break WeChat into 3 major boards + 4399 + iOS Dual-End for crystal-clear comparison
    slices = [
        ("微信·畅销(IAP)", [e for e in entries if e["platform"] == "wechat" and e["board_key"] == "bestsell"]),
        ("微信·热门(IAA)", [e for e in entries if e["platform"] == "wechat" and e["board_key"] == "popular"]),
        ("微信·新游榜", [e for e in entries if e["platform"] == "wechat" and e["board_key"] == "newgame"]),
        ("4399小游戏", [e for e in entries if e["platform"] == "game4399"]),
        ("iOS双端热游", [e for e in entries if e["platform"] == "appstore"]),
    ]
    for label, sub_entries in slices:
        uniq = {e["game_uid"]: e for e in sub_entries}
        tot = max(len(uniq), 1)
        cc = Counter(g["category"] for g in uniq.values())
        cells = {cat: round(cc.get(cat, 0) * 100.0 / tot, 1) for cat in STANDARD_CATEGORIES}
        matrix_rows.append({"platform": label, "total": len(uniq), "cells": cells})

    # 5. Cross-board dominators (appears on 2+ boards)
    dominators = []
    for uid, rows in game_boards.items():
        board_names = sorted({f"{r['platform_short']}·{r['board_name']}" for r in rows})
        if len(board_names) >= 2:
            best = min(rows, key=lambda r: r["rank_pos"])
            dominators.append(
                {
                    "game_uid": uid,
                    "title": best["title"],
                    "developer": best["developer"],
                    "platform_short": best["platform_short"],
                    "category": best["category"],
                    "monetization": best["monetization"],
                    "best_rank": best["rank_pos"],
                    "streak_days": max(r.get("streak_days", 1) for r in rows),
                    "ai_score": best["ai_score"],
                    "boards": board_names,
                    "board_count": len(board_names),
                }
            )
    dominators.sort(key=lambda x: (-x["board_count"], x["best_rank"], -x["ai_score"]))

    # 6. Dark horses (new game board top rankers or strong positive rank delta)
    dark_horses = []
    seen_dh: set[str] = set()
    for e in sorted(
        entries,
        key=lambda x: (
            -(1 if x["board_key"] == "newgame" else 0),
            -(x.get("rank_delta") or 0),
            x["rank_pos"],
        ),
    ):
        if e["game_uid"] in seen_dh:
            continue
        if e["board_key"] == "newgame" or e.get("delta_status") == "new" or (e.get("rank_delta") or 0) >= 3:
            seen_dh.add(e["game_uid"])
            dark_horses.append(
                {
                    "game_uid": e["game_uid"],
                    "title": e["title"],
                    "developer": e["developer"],
                    "platform_short": e["platform_short"],
                    "board_name": e["board_name"],
                    "category": e["category"],
                    "monetization": e["monetization"],
                    "rank_pos": e["rank_pos"],
                    "rank_delta": e.get("rank_delta", 0),
                    "delta_status": e.get("delta_status", "flat"),
                    "ai_score": e["ai_score"],
                }
            )
        if len(dark_horses) >= 10:
            break

    # 7. Dropped games (on board yesterday, missing today)
    dropped_games = []
    if prev_entries:
        curr_keys = {(e["platform"], e["board_key"], e["game_uid"]) for e in entries}
        for pe in prev_entries:
            k = (pe["platform"], pe["board_key"], pe["game_uid"])
            if k not in curr_keys:
                dropped_games.append(
                    {
                        "game_uid": pe["game_uid"],
                        "title": pe["title"],
                        "platform_short": pe["platform_short"],
                        "board_name": pe["board_name"],
                        "category": pe["category"],
                        "prev_rank": pe["rank_pos"],
                    }
                )
        dropped_games.sort(key=lambda x: x["prev_rank"])

    # 8. AI Game Pitches (curated from ai/daily_pitches.json or auto-generated from blue-ocean combos)
    ai_pitches = curated_pitches if curated_pitches else _build_default_pitches(blue_ocean_combos)

    return {
        "category_distribution": category_distribution,
        "mechanic_radar": mechanic_radar[:14],
        "blue_ocean_combos": blue_ocean_combos,
        "platform_category_matrix": {"categories": STANDARD_CATEGORIES, "rows": matrix_rows},
        "cross_board_dominators": dominators[:10],
        "dark_horses": dark_horses,
        "dropped_games": dropped_games[:12],
        "ai_pitches": ai_pitches,
    }


def _build_default_pitches(combos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pitches = []
    for idx, c in enumerate(combos[:6], start=1):
        t1, t2 = c["tags"][0], c["tags"][1]
        pitches.append(
            {
                "id": f"auto-pitch-{idx}",
                "title": f"【蓝海立项 · 指数{c['blue_ocean_index']}】「{t1}」×「{t2}」微创新立项方向",
                "target_platform": f"{c['dominant_platform']} · 混变(IAP+IAA)",
                "opportunity_score": c["blue_ocean_index"],
                "competition_label": c["competition_label"],
                "supply_count": c["supply_count"],
                "formula": f"{t1} + {t2} + 3秒强反馈买量包装",
                "tags": [t1, t2, "竖屏单手爽玩"],
                "hook_3min": f"前 30 秒直接进入「{t1}」核心操作并触发第一次清屏/完成爽感；第 90 秒解锁「{t2}」特色反差机制；第 3 分钟设置温和卡点，引导看首个激励视频或领取新手爽感礼包。",
                "core_loop": f"低门槛视觉吸睛切入 → 「{t1}」高频操作正反馈 → 「{t2}」局外收集/社交排行绑定 → 混变广告与轻度通行证变现。",
                "risk_note": f"当前供给仅 {c['supply_count']} 款，需重点验证首日买量 CTR 与次留（目标次留 ≥ 35%），避免纯换皮缺乏机制联动。",
                "benchmarks": c["benchmarks"],
                "prompt": f"请作为微信小游戏金牌制作人，基于「{t1} + {t2}」蓝海组合设计一款立项 MVP：1）给出3个高吸量名字与核心玩法一句话；2）拆解前3分钟新手留存心流；3）设计3条前3秒高点击率买量短视频脚本。",
            }
        )
    return pitches


def build_custom_pitch(platform: str, category: str, tags: list[str], entries: list[dict[str, Any]]) -> dict[str, Any]:
    plat_names = {
        "wechat_iap": "微信小游戏（IAP/混变向）",
        "wechat_iaa": "微信小游戏（IAA广告向）",
        "douyin": "抖音小游戏（短视频/直播买量向）",
        "dual_end": "App + 小游戏双端互通",
    }
    plat_name = plat_names.get(platform, "微信小游戏")
    chosen = tags[:3] if tags else ["排序/堆叠消除", "ASMR解压收纳"]
    formula = " + ".join(chosen)
    seen: set[str] = set()
    benchmarks = []
    for e in sorted(entries, key=lambda x: (-x["ai_score"], x["rank_pos"])):
        if e["game_uid"] in seen:
            continue
        if e["category"] == category or any(t in (e.get("ai_tags") or []) for t in chosen):
            seen.add(e["game_uid"])
            benchmarks.append(
                {
                    "game_uid": e["game_uid"],
                    "title": e["title"],
                    "platform_short": e["platform_short"],
                    "rank_pos": e["rank_pos"],
                }
            )
        if len(benchmarks) >= 3:
            break
    bench_str = "、".join(f"《{b['title']}》" for b in benchmarks) or "当前头部爆款"
    return {
        "title": f"【定制立项】{category}破局方案：当「{chosen[0]}」撞上「{chosen[-1]}」",
        "target_platform": f"{plat_name} · {category}",
        "formula": formula,
        "tags": chosen,
        "hook_3min": f"0–30秒：零文字教程，直接通过手势引导让玩家完成第一轮「{chosen[0]}」爽快反馈；30–120秒：引入「{chosen[-1]}」制造策略微反转或解压高潮；120–180秒：弹出首个精准卡点，提供激励视频道具或好友助力，完成首次商业化/裂变闭环。",
        "benchmarks": benchmarks,
        "prompt": f"请帮我策划一款面向【{plat_name}】的【{category}】爆款小游戏立项案。\n核心融合机制：{formula}\n市场对标热游：{bench_str}\n请输出：1）5个高点击率游戏名与图标视觉方案；2）核心循环与前3分钟心流表；3）IAA/IAP 混变点位设计；4）3条前3秒抓眼球的短视频买量脚本。",
    }


def analyze_pitch_sample(text: str) -> dict[str, Any]:
    """X-Ray diagnostic for mini-game pitch / core loop / ad script (Golden 3-Minute Check)."""
    clean = str(text or "").strip()
    compact = re.sub(r"\s+", "", clean)
    total_chars = len(compact)

    hook_hits = len(re.findall(r"3秒|前3秒|开局|一眼|上手|单手|竖屏|直接|爽|解压|清屏|暴击|逆袭|反转|点击|引导", compact))
    loop_hits = len(re.findall(r"循环|关卡|合成|消除|升级|构筑|三选一|肉鸽|建造|收集|养成|挑战|boss|BOSS|波次|段位", compact))
    mon_hits = len(re.findall(r"广告|激励视频|复活|翻倍|道具|内购|礼包|通行证|抽卡|VIP|混变|IAP|IAA|变现|付费", compact))
    viral_hits = len(re.findall(r"分享|好友|微信群|排行|地域榜|求助|偷菜|联机|组队|买量|短剧|漫剧|短视频|切片|IP|情怀", compact))
    diff_hits = len(re.findall(r"差异|融合|微创新|题材|反差|火锅|末日|冰雪|国潮|古风|微恐|物理|ASMR|3D", compact))

    hook_score = min(98, 56 + hook_hits * 8)
    loop_score = min(97, 58 + loop_hits * 7)
    mon_score = min(96, 55 + mon_hits * 9)
    viral_score = min(96, 54 + viral_hits * 8)
    diff_score = min(95, 58 + diff_hits * 8)

    overall = round(
        hook_score * 0.25 + loop_score * 0.25 + mon_score * 0.20 + viral_score * 0.15 + diff_score * 0.15,
        1,
    )

    tags = []
    if hook_hits >= 3:
        tags.append("前30秒强上手")
    if loop_hits >= 3:
        tags.append("核心循环清晰")
    if mon_hits >= 2:
        tags.append("商业化闭环明确")
    if viral_hits >= 2:
        tags.append("自带买量/裂变杠杆")
    if diff_hits >= 2:
        tags.append("具备微创新辨识度")
    if not tags:
        tags.append("概念初稿阶段")

    suggestions = []
    if hook_hits < 2:
        suggestions.append("【压缩上手门槛】建议明确写出“前 30 秒零文字引导”的首次爽感动作，小游戏玩家前 15 秒流失率极高。")
    if loop_hits < 2:
        suggestions.append("【补齐局内外双循环】明确单局 2–3 分钟内的正反馈节点，以及局外养成/收集的长期留存目标。")
    if mon_hits < 2:
        suggestions.append("【补齐变现点位】明确核心模式（纯 IAA / 混变 / IAP），并写出第 1 个激励视频或首充礼包的自然触发卡点。")
    if viral_hits < 2:
        suggestions.append("【补强获客与裂变】小游戏 70% 成败看买量与社交，建议补充前 3 秒吸睛买量画面或微信群分享/地域榜机制。")
    if diff_hits < 1:
        suggestions.append("【强化题材差异化】避免纯通用方块/通用奇幻包装，尝试叠加生活烟火气、怀旧 IP 或反差微恐题材降低 CPI。")
    if not suggestions:
        suggestions.append("【立项完整度优秀】前 3 分钟上手、核心循环、变现与买量杠杆均已覆盖，建议直接制作可玩广告（Playable）做 CTR 买量测图！")

    return {
        "engine": "minigame-xray-v1",
        "overall_score": overall,
        "stats": {
            "total_chars": total_chars,
            "hook_hits": hook_hits,
            "loop_hits": loop_hits,
            "mon_hits": mon_hits,
            "viral_hits": viral_hits,
        },
        "scores": {
            "hook_score": hook_score,
            "loop_score": loop_score,
            "mon_score": mon_score,
            "viral_score": viral_score,
            "diff_score": diff_score,
        },
        "style_tags": tags,
        "suggestions": suggestions,
    }


def synthesize_daily_brief(snapshot_date: str, kpis: dict[str, Any], insights: dict[str, Any]) -> dict[str, Any]:
    cats = insights.get("category_distribution") or []
    top_cat = cats[0] if cats else {"category": "消除解谜", "share": 0}
    doms = insights.get("cross_board_dominators") or []
    bo = insights.get("blue_ocean_combos") or []
    top_dom_str = "、".join(f"《{d['title']}》" for d in doms[:3]) or "头部多榜热游"
    top_bo_str = "、".join(f"「{c['pair']}」({c['blue_ocean_index']})" for c in bo[:2]) or "微创新细分赛道"
    return {
        "snapshot_date": snapshot_date,
        "engine": "radar-heuristic-v1",
        "headline": f"「{top_cat['category']}」占比 {top_cat['share']}% 领跑全盘，{top_dom_str}多榜霸屏",
        "market_pulse": f"今日实时监测 {kpis.get('total_games', 0)} 款在榜小游戏（{kpis.get('total_entries', 0)} 条榜单记录），覆盖 {kpis.get('active_platforms', 0)} 大生态源；最热机制标签为「{kpis.get('top_mechanic', '-')}」。",
        "opportunity_call": f"蓝海立项重点关注 {top_bo_str}，建议采用“轻度解压/生活题材外壳 + 混变深留存”切入。",
        "benchmark_watch": f"今日新游异动与黑马共 {kpis.get('movers_up', 0) + kpis.get('new_entries', 0)} 项，重点拆解微信畅销与热门双榜共振产品。",
    }
