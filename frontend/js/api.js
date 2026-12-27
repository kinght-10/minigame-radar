/**
 * Dual-mode API adapter for 小游雷达:
 * - Fast lightweight initial boot (/api/dashboard?light=true or ./data/summary.json)
 * - Lazy-loaded platform-sharded viral analyses (/api/games/{uid}/analysis or ./data/games/{platform}.json)
 * - Offline client-side fallback for custom pitch builder & 3-min X-Ray diagnostic
 */
const RadarAPI = (() => {
  let runtimeMode = "unknown";
  let cachedStaticSummary = null;
  const gameShardCache = {};
  const singleAnalysisCache = {};

  async function fetchDashboard(snapshotDate = "") {
    const params = new URLSearchParams({ light: "true" });
    if (snapshotDate) params.set("date", snapshotDate);

    if (runtimeMode !== "static") {
      try {
        const res = await fetch(`./api/dashboard?${params.toString()}`, { cache: "no-store" });
        if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
          runtimeMode = "dynamic";
          return await res.json();
        }
      } catch (_) {}
    }

    runtimeMode = "static";
    if (!cachedStaticSummary || snapshotDate) {
      const target = snapshotDate ? `./data/snapshots/${snapshotDate}.json` : "./data/summary.json";
      let res = await fetch(target, { cache: "no-store" });
      if (!res.ok && !snapshotDate) res = await fetch("./data/radar.json", { cache: "no-store" });
      else if (!res.ok && snapshotDate) res = await fetch("./data/summary.json", { cache: "no-store" });
      if (!res.ok) throw new Error(`无法加载小游戏榜单数据 (${res.status})`);
      const data = await res.json();
      if (!snapshotDate) cachedStaticSummary = data;
      return data;
    }
    return cachedStaticSummary;
  }

  async function fetchGameAnalysis(gameUid, payload) {
    if (singleAnalysisCache[gameUid]) return singleAnalysisCache[gameUid];
    if (payload?.game_analyses?.[gameUid]) {
      singleAnalysisCache[gameUid] = payload.game_analyses[gameUid];
      return singleAnalysisCache[gameUid];
    }

    if (runtimeMode === "dynamic") {
      const res = await fetch(`./api/games/${encodeURIComponent(gameUid)}/analysis`, { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        singleAnalysisCache[gameUid] = data;
        return data;
      }
    }

    const platform = String(gameUid).split(":")[0];
    if (!gameShardCache[platform]) {
      try {
        const res = await fetch(`./data/games/${encodeURIComponent(platform)}.json`, { cache: "no-store" });
        if (res.ok) gameShardCache[platform] = await res.json();
      } catch (_) {
        gameShardCache[platform] = {};
      }
    }
    const fromShard = gameShardCache[platform]?.[gameUid];
    if (fromShard) {
      singleAnalysisCache[gameUid] = fromShard;
      return fromShard;
    }
    return null;
  }

  async function triggerLiveRefresh() {
    if (runtimeMode !== "dynamic") return { staticMode: true };
    const res = await fetch("./api/refresh", { method: "POST" });
    if (!res.ok) throw new Error(`实时刷新失败 (${res.status})`);
    Object.keys(singleAnalysisCache).forEach((k) => delete singleAnalysisCache[k]);
    return await res.json();
  }

  async function generateCustomPitch(platform, category, tags, allEntries) {
    if (runtimeMode === "dynamic") {
      try {
        const qs = new URLSearchParams({ platform, category, tags: (tags || []).join(",") });
        const res = await fetch(`./api/pitches/custom?${qs.toString()}`, { cache: "no-store" });
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    return buildClientCustomPitch(platform, category, tags, allEntries || []);
  }

  function buildClientCustomPitch(platform, category, tags, entries) {
    const platNames = {
      wechat_iap: "微信小游戏（IAP/混变向）",
      wechat_iaa: "微信小游戏（IAA广告向）",
      douyin: "抖音小游戏（短视频/直播买量向）",
      dual_end: "App + 小游戏双端互通",
    };
    const platName = platNames[platform] || "微信小游戏";
    const chosen = tags.length ? tags.slice(0, 3) : ["排序/堆叠消除", "ASMR解压收纳"];
    const formula = chosen.join(" + ");
    const seen = new Set();
    const benchmarks = [];
    const sorted = [...entries].sort((a, b) => (b.ai_score || 0) - (a.ai_score || 0));
    for (const e of sorted) {
      if (seen.has(e.game_uid)) continue;
      if (e.category === category || (e.ai_tags || []).some((t) => chosen.includes(t))) {
        seen.add(e.game_uid);
        benchmarks.push({
          game_uid: e.game_uid,
          title: e.title,
          platform_short: e.platform_short,
          rank_pos: e.rank_pos,
        });
      }
      if (benchmarks.length >= 3) break;
    }
    const benchStr = benchmarks.length ? benchmarks.map((b) => `《${b.title}》`).join("、") : "当前头部爆款";
    return {
      title: `【定制立项】${category}破局方案：当「${chosen[0]}」撞上「${chosen[chosen.length - 1]}」`,
      target_platform: `${platName} · ${category}`,
      formula,
      tags: chosen,
      hook_3min: `0–30秒：零文字教程，直接通过手势引导完成第一轮「${chosen[0]}」爽快反馈；30–120秒：引入「${chosen[chosen.length - 1]}」制造反差或解压高潮；120–180秒：弹出首个精准卡点，引导激励视频道具或好友助力完成商业化/裂变闭环。`,
      benchmarks,
      prompt: `请帮我策划一款面向【${platName}】的【${category}】爆款小游戏立项案。\n核心融合机制：${formula}\n市场对标热游：${benchStr}\n请输出：1）5个高点击率游戏名与图标视觉方案；2）核心循环与前3分钟心流表；3）IAA/IAP混变点位设计；4）3条前3秒抓眼球的短视频买量脚本。`,
    };
  }

  async function analyzePitch(text) {
    if (runtimeMode === "dynamic") {
      try {
        const res = await fetch("./api/pitch/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        });
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    return analyzePitchClient(text);
  }

  function analyzePitchClient(text) {
    const compact = String(text || "").replace(/\s+/g, "");
    const hookHits = (compact.match(/3秒|前3秒|开局|一眼|上手|单手|竖屏|直接|爽|解压|清屏|暴击|逆袭|反转|点击|引导/g) || []).length;
    const loopHits = (compact.match(/循环|关卡|合成|消除|升级|构筑|三选一|肉鸽|建造|收集|养成|挑战|boss|BOSS|波次|段位/g) || []).length;
    const monHits = (compact.match(/广告|激励视频|复活|翻倍|道具|内购|礼包|通行证|抽卡|VIP|混变|IAP|IAA|变现|付费/g) || []).length;
    const viralHits = (compact.match(/分享|好友|微信群|排行|地域榜|求助|偷菜|联机|组队|买量|短剧|漫剧|短视频|切片|IP|情怀/g) || []).length;
    const diffHits = (compact.match(/差异|融合|微创新|题材|反差|火锅|末日|冰雪|国潮|古风|微恐|物理|ASMR|3D/g) || []).length;

    const hookScore = Math.min(98, 56 + hookHits * 8);
    const loopScore = Math.min(97, 58 + loopHits * 7);
    const monScore = Math.min(96, 55 + monHits * 9);
    const viralScore = Math.min(96, 54 + viralHits * 8);
    const diffScore = Math.min(95, 58 + diffHits * 8);
    const overall = Math.round((hookScore * 0.25 + loopScore * 0.25 + monScore * 0.2 + viralScore * 0.15 + diffScore * 0.15) * 10) / 10;

    const tags = [];
    if (hookHits >= 3) tags.push("前30秒强上手");
    if (loopHits >= 3) tags.push("核心循环清晰");
    if (monHits >= 2) tags.push("商业化闭环明确");
    if (viralHits >= 2) tags.push("自带买量/裂变杠杆");
    if (diffHits >= 2) tags.push("具备微创新辨识度");
    if (!tags.length) tags.push("概念初稿阶段");

    const suggestions = [];
    if (hookHits < 2) suggestions.push("【压缩上手门槛】建议明确写出“前 30 秒零文字引导”的首次爽感动作，小游戏玩家前 15 秒流失率极高。");
    if (loopHits < 2) suggestions.push("【补齐局内外双循环】明确单局 2–3 分钟内的正反馈节点，以及局外养成/收集的长期留存目标。");
    if (monHits < 2) suggestions.push("【补齐变现点位】明确核心模式（纯 IAA / 混变 / IAP），并写出第 1 个激励视频或首充礼包的自然触发卡点。");
    if (viralHits < 2) suggestions.push("【补强获客与裂变】小游戏 70% 成败看买量与社交，建议补充前 3 秒吸睛买量画面或微信群分享/地域榜机制。");
    if (diffHits < 1) suggestions.push("【强化题材差异化】尝试叠加生活烟火气、怀旧 IP 或反差微恐题材以显著降低买量 CPI。");
    if (!suggestions.length) suggestions.push("【立项完整度优秀】前 3 分钟上手、核心循环、变现与买量杠杆均已覆盖，建议直接做可玩广告（Playable）测 CTR！");

    return {
      engine: "minigame-xray-client-v1",
      overall_score: overall,
      stats: { total_chars: compact.length, hook_hits: hookHits, loop_hits: loopHits, mon_hits: monHits, viral_hits: viralHits },
      scores: { hook_score: hookScore, loop_score: loopScore, mon_score: monScore, viral_score: viralScore, diff_score: diffScore },
      style_tags: tags,
      suggestions,
    };
  }

  function buildMarkdownFromPayload(payload) {
    const meta = payload.meta || {};
    const kpis = payload.kpis || {};
    const ins = payload.insights || {};
    const brief = payload.daily_brief || {};
    const lines = [
      `# 小游雷达 · 热门小程序游戏每日数据简报（${meta.snapshot_date || "-"}）`,
      "",
      brief.headline ? `> **${brief.headline}**\n> ${brief.market_pulse || ""}\n` : "",
      `- 覆盖生态源：**${kpis.active_platforms || 0}** 个（微信小游戏 / 4399小游戏 / iOS 双端对照）`,
      `- 监控在榜去重热游：**${kpis.total_games || 0}** 款（共 ${kpis.total_entries || 0} 条榜单记录）`,
      `- 领跑玩法分类：**${kpis.top_category || "-"}** ｜ 最热爆火机制：**${kpis.top_mechanic || "-"}**`,
      "",
      "## 一、8 大玩法分类占比分布",
      "",
      "| 玩法分类 | 在榜数 | 占比 | 平均AI分 | 主导变现 | 主阵地 |",
      "|---|---:|---:|---:|---|---|",
    ];
    (ins.category_distribution || []).forEach((g) => {
      lines.push(`| ${g.category} | ${g.count} | ${g.share}% | ${g.avg_ai_score} | ${g.dominant_monetization || "-"} | ${g.dominant_platform} |`);
    });
    lines.push("", "## 二、蓝海机制共现组合 Top 6", "");
    (ins.blue_ocean_combos || []).slice(0, 6).forEach((c, i) => {
      const samples = (c.benchmarks || []).slice(0, 2).map((b) => `《${b.title}》`).join("、");
      lines.push(`${i + 1}. **${c.pair}**（${c.competition_label} · 机会分 ${c.blue_ocean_index} · 仅 ${c.supply_count} 款）— 对标：${samples}`);
    });
    lines.push("", "## 三、多榜霸屏强穿透爆款", "");
    (ins.cross_board_dominators || []).slice(0, 8).forEach((d) => {
      lines.push(`- **《${d.title}》**（${d.category} · ${d.monetization} · 最高第 ${d.best_rank} 名 · AI分 ${d.ai_score}）— 登榜：${(d.boards || []).join(" / ")}`);
    });
    return lines.filter((x) => x !== null).join("\n");
  }

  function exportCSVBlob(entries, filename) {
    const header = ["日期", "平台", "榜单", "排名", "日涨跌", "连霸天数", "游戏名", "厂商", "玩法分类", "变现模式", "游戏大小", "爆火机制标签", "AI爆火分", "链接"];
    const escapeCell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = [header.map(escapeCell).join(",")];
    entries.forEach((e) => {
      const deltaStr = e.delta_status === "new" ? "NEW" : (e.rank_delta > 0 ? `+${e.rank_delta}` : (e.rank_delta || "-"));
      rows.push(
        [
          e.snapshot_date, e.platform_name, e.board_name, e.rank_pos, deltaStr, e.streak_days || 1,
          e.title, e.developer, e.category, e.monetization, e.size_text || "-", (e.ai_tags || []).join(" / "),
          e.ai_score, e.game_url,
        ].map(escapeCell).join(",")
      );
    });
    const blob = new Blob(["\ufeff" + rows.join("\n")], { type: "text/csv;charset=utf-8;" });
    triggerDownload(blob, filename);
  }

  function triggerDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return {
    getMode: () => runtimeMode,
    fetchDashboard,
    fetchGameAnalysis,
    triggerLiveRefresh,
    generateCustomPitch,
    analyzePitch,
    buildMarkdownFromPayload,
    exportCSVBlob,
    triggerDownload,
  };
})();
