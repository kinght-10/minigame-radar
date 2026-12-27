(() => {
  const esc = RadarCharts.esc;
  const WATCHLIST_KEY = "minigame_radar_watchlist_v1";

  const state = {
    payload: null,
    activeView: "rankings",
    selectedDate: "",
    selectedPlatform: "wechat",
    selectedBoard: "bestsell",
    selectedCategory: "all",
    selectedMonetization: "all",
    selectedSizeTier: "all",
    selectedSignal: "all",
    selectedTag: "",
    searchQuery: "",
    sortBy: "rank",
    studioTags: [],
    watchlist: new Set(),
    calYear: 2026,
    calMonth: 11,
    calOpen: false,
  };

  const $ = (id) => document.getElementById(id);

  function loadWatchlist() {
    try {
      const arr = JSON.parse(localStorage.getItem(WATCHLIST_KEY) || "[]");
      if (Array.isArray(arr)) state.watchlist = new Set(arr);
    } catch (_) {}
  }

  function saveWatchlist() {
    try {
      localStorage.setItem(WATCHLIST_KEY, JSON.stringify([...state.watchlist]));
    } catch (_) {}
  }

  function toggleStar(gameUid) {
    if (state.watchlist.has(gameUid)) {
      state.watchlist.delete(gameUid);
      showToast("已移出竞品星标盯盘");
    } else {
      state.watchlist.add(gameUid);
      showToast("★ 已加入个人竞品星标盯盘");
    }
    saveWatchlist();
    updateStarCounters();
    renderRankings();
  }

  function updateStarCounters() {
    const cnt = state.watchlist.size;
    const btn = $("btn-filter-starred");
    if (btn) btn.textContent = `★ 星标盯盘 (${cnt})`;
    const note = $("kpi-history-note");
    if (note) note.textContent = `已星标 ${cnt} 款竞品小游戏`;
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
  }

  function monBadgeClass(mon) {
    if (!mon) return "mon-hybrid";
    if (mon.includes("IAP") && mon.includes("IAA")) return "mon-hybrid";
    if (mon.includes("IAP")) return "mon-iap";
    return "mon-iaa";
  }

  function switchView(view) {
    state.activeView = view;
    document.querySelectorAll(".nav-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === view);
    });
    ["rankings", "radar", "pitches"].forEach((v) => {
      const sec = $(`view-${v}`);
      if (sec) sec.classList.toggle("hidden", v !== view);
    });
    if (view === "radar") renderRadarView();
    if (view === "pitches") renderPitchesView();
  }

  async function loadData(snapshotDate = "") {
    try {
      const data = await RadarAPI.fetchDashboard(snapshotDate);
      state.payload = data;
      state.selectedDate = data.meta?.snapshot_date || "";
      if (state.selectedDate) {
        const [y, m] = state.selectedDate.split("-").map(Number);
        if (y && m) {
          state.calYear = y;
          state.calMonth = m - 1;
        }
      }
      renderHeaderAndKpis();
      renderFilterPills();
      renderRankings();
      if (state.activeView === "radar") renderRadarView();
      if (state.activeView === "pitches") renderPitchesView();
    } catch (err) {
      $("ranking-tbody").innerHTML = `<tr><td colspan="7" class="empty-cell">数据加载失败：${esc(err.message)}</td></tr>`;
    }
  }

  function renderHeaderAndKpis() {
    const { meta, kpis, daily_brief, platforms } = state.payload;
    $("date-picker-label").textContent = meta.snapshot_date || "最新快照";
    const modeLabel = RadarAPI.getMode() === "dynamic" ? "FastAPI 实时模式" : "GitHub Pages 静态分片";
    $("scrape-time-chip").textContent = `${meta.snapshot_date || "-"} · ${modeLabel}`;

    // Platform health strip
    const health = meta.platform_health || {};
    $("platform-health-strip").innerHTML = (platforms || [])
      .map((p) => {
        const h = health[p.key] || { ok: true, records: 0 };
        const dotCls = h.ok ? "dot-ok" : "dot-err";
        const recTxt = h.records ? `${h.records} 条` : "已就绪";
        return `
          <div class="health-chip" data-jump-plat="${esc(p.key)}" title="点击切换至 ${esc(p.name)}">
            <span class="health-dot ${dotCls}"></span>
            <strong>${esc(p.name)}</strong>
            <span class="health-count">${esc(recTxt)}</span>
          </div>
        `;
      })
      .join("");

    // KPIs
    $("kpi-total-games").textContent = kpis.total_games ?? 0;
    $("kpi-total-entries").textContent = `跨平台榜单记录 ${kpis.total_entries ?? 0} 条 · ${kpis.active_platforms ?? 0} 大生态`;
    $("kpi-movers").textContent = `${(kpis.movers_up || 0) + (kpis.new_entries || 0)} / ${kpis.dropped_count || 0}`;
    $("kpi-movers-note").textContent = `上升 ${kpis.movers_up || 0} · 新上榜 ${kpis.new_entries || 0} · 掉榜 ${kpis.dropped_count || 0}`;
    $("kpi-top-trend").textContent = kpis.top_category || "-";
    $("kpi-top-mechanic").textContent = `最热爆火机制：${kpis.top_mechanic || "-"}`;
    $("kpi-history-days").textContent = `${meta.history_days || 1} 天`;
    updateStarCounters();

    // Daily AI Editorial Brief
    const briefStrip = $("daily-brief-strip");
    if (daily_brief && daily_brief.headline) {
      briefStrip.classList.remove("hidden");
      $("brief-engine-badge").textContent = daily_brief.engine === "antigravity-cloud-agent" ? "AI 每日爆款速递" : "实时风向速递";
      $("brief-headline").textContent = daily_brief.headline;
      const subParts = [daily_brief.market_pulse, daily_brief.opportunity_call].filter(Boolean);
      $("brief-sub").textContent = subParts.join("  |  ");
    } else {
      briefStrip.classList.add("hidden");
    }
  }

  function renderFilterPills() {
    const platforms = state.payload?.platforms || [];
    const entries = state.payload?.entries || [];

    // 1. Platform pills
    const platHtml = [
      `<button class="pill-btn ${state.selectedPlatform === "all" ? "active" : ""}" data-plat="all">全部平台 (${entries.length})</button>`,
      ...platforms.map((p) => {
        const cnt = entries.filter((e) => e.platform === p.key).length;
        return `<button class="pill-btn ${state.selectedPlatform === p.key ? "active" : ""}" data-plat="${esc(p.key)}">${esc(p.name)} (${cnt})</button>`;
      }),
    ].join("");
    $("platform-pills").innerHTML = platHtml;

    // 2. Board pills
    const boardRow = $("board-row");
    if (state.selectedPlatform === "all") {
      boardRow.classList.add("hidden");
    } else {
      boardRow.classList.remove("hidden");
      const platObj = platforms.find((p) => p.key === state.selectedPlatform);
      const boards = platObj ? platObj.boards : [];
      const validKeys = boards.map((b) => b.key);
      if (state.selectedBoard !== "all" && !validKeys.includes(state.selectedBoard)) {
        state.selectedBoard = boards[0]?.key || "all";
      }
      $("board-pills").innerHTML = [
        `<button class="pill-btn ${state.selectedBoard === "all" ? "active" : ""}" data-board="all">该平台全部</button>`,
        ...boards.map((b) => {
          const cnt = entries.filter((e) => e.platform === state.selectedPlatform && e.board_key === b.key).length;
          return `<button class="pill-btn ${state.selectedBoard === b.key ? "active" : ""}" data-board="${esc(b.key)}">${esc(b.name)} (${cnt})</button>`;
        }),
      ].join("");
    }

    // 3. Category pills (8 standard categories)
    const cats = (state.payload?.insights?.category_distribution || []).map((c) => c.category);
    $("category-pills").innerHTML = [
      `<button class="pill-btn ${state.selectedCategory === "all" ? "active" : ""}" data-cat="all">全部分类</button>`,
      ...cats.map((c) => `<button class="pill-btn ${state.selectedCategory === c ? "active" : ""}" data-cat="${esc(c)}">${esc(c)}</button>`),
    ].join("");

    // 4. Monetization pills
    const mons = ["IAP内购", "IAA广告", "混变(IAP+IAA)"];
    $("monetization-pills").innerHTML = [
      `<button class="pill-btn ${state.selectedMonetization === "all" ? "active" : ""}" data-mon="all">全部变现</button>`,
      ...mons.map((m) => `<button class="pill-btn ${state.selectedMonetization === m ? "active" : ""}" data-mon="${esc(m)}">${esc(m)}</button>`),
    ].join("");

    // 5. Size tier pills
    const sizeTiers = ["超轻 (<30MB)", "轻中度 (30-150MB)", "中重度 (150MB-1GB)", "重度 (>1GB)"];
    $("size-pills").innerHTML = [
      `<button class="pill-btn ${state.selectedSizeTier === "all" ? "active" : ""}" data-size="all">全部大小</button>`,
      ...sizeTiers.map((s) => `<button class="pill-btn ${state.selectedSizeTier === s ? "active" : ""}" data-size="${esc(s)}">${esc(s)}</button>`),
    ].join("");
  }

  function getFilteredEntries() {
    const entries = state.payload?.entries || [];
    const q = state.searchQuery.trim().toLowerCase();

    let list = entries.filter((e) => {
      if (state.selectedPlatform !== "all" && e.platform !== state.selectedPlatform) return false;
      if (state.selectedPlatform !== "all" && state.selectedBoard !== "all" && e.board_key !== state.selectedBoard) return false;
      if (state.selectedCategory !== "all" && e.category !== state.selectedCategory) return false;
      if (state.selectedMonetization !== "all" && e.monetization !== state.selectedMonetization) return false;
      if (state.selectedSizeTier !== "all" && e.size_tier !== state.selectedSizeTier) return false;
      if (state.selectedTag && !(e.ai_tags || []).includes(state.selectedTag)) return false;

      if (state.selectedSignal === "starred" && !state.watchlist.has(e.game_uid)) return false;
      if (state.selectedSignal === "deep" && !e.has_deep_ai) return false;
      if (state.selectedSignal === "multi" && (e.board_count || 1) < 2) return false;
      if (state.selectedSignal === "newgame" && !e.is_new_board && e.delta_status !== "new") return false;

      if (q) {
        const hay = `${e.title} ${e.developer} ${e.category} ${e.sub_category} ${e.monetization} ${e.size_text || ""} ${(e.ai_tags || []).join(" ")} ${e.abstract}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (state.sortBy === "ai_score") {
      list.sort((a, b) => (b.ai_score || 0) - (a.ai_score || 0) || a.rank_pos - b.rank_pos);
    } else if (state.sortBy === "size_asc") {
      list.sort((a, b) => (a.size_mb || 999999) - (b.size_mb || 999999) || a.rank_pos - b.rank_pos);
    } else if (state.sortBy === "size_desc") {
      list.sort((a, b) => (b.size_mb || 0) - (a.size_mb || 0) || a.rank_pos - b.rank_pos);
    } else if (state.sortBy === "delta") {
      list.sort((a, b) => (b.rank_delta || 0) - (a.rank_delta || 0) || a.rank_pos - b.rank_pos);
    } else if (state.sortBy === "streak") {
      list.sort((a, b) => (b.streak_days || 1) - (a.streak_days || 1) || a.rank_pos - b.rank_pos);
    } else {
      list.sort((a, b) => a.rank_pos - b.rank_pos || (b.ai_score || 0) - (a.ai_score || 0));
    }
    return list;
  }

  function renderSizeBadge(e) {
    const txt = e.size_text || "免下载";
    const isMeasured = e.size_source === "measured";
    const cls = isMeasured ? "size-measured" : "size-estimated";
    const tip = isMeasured
      ? "官方实测安装包/资源大小"
      : "微信小游戏免下载（首包≤4MB，含分包与云端资源量级估算）";
    return `<span class="size-badge ${cls}" title="${esc(tip)}">📦 ${esc(txt)}</span>`;
  }

  function renderRankings() {
    const list = getFilteredEntries();
    const tbody = $("ranking-tbody");
    $("list-summary").innerHTML = `当前筛选命中 <strong>${list.length}</strong> 条热门小游戏记录（点击任意游戏可查看 AI 爆火归因拆解）`;

    const tagBar = $("active-tag-bar");
    if (state.selectedTag) {
      tagBar.classList.remove("hidden");
      $("active-tag-text").textContent = state.selectedTag;
    } else {
      tagBar.classList.add("hidden");
    }

    if (!list.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-cell">当前筛选条件下暂无小游戏记录，请放宽平台/分类或清空搜索词。</td></tr>`;
      return;
    }

    tbody.innerHTML = list
      .map((e) => {
        const rankCls = e.rank_pos <= 3 ? `rank-top rank-${e.rank_pos}` : "";
        let deltaBadge = `<span class="delta-badge delta-flat">持平</span>`;
        if (e.delta_status === "new") deltaBadge = `<span class="delta-badge delta-new">NEW</span>`;
        else if (e.rank_delta > 0) deltaBadge = `<span class="delta-badge delta-up">↑${e.rank_delta}</span>`;
        else if (e.rank_delta < 0) deltaBadge = `<span class="delta-badge delta-down">↓${Math.abs(e.rank_delta)}</span>`;

        const starred = state.watchlist.has(e.game_uid);
        const iconHtml = e.icon_url
          ? `<img class="game-icon" src="${esc(e.icon_url)}" alt="${esc(e.title)}" loading="lazy" onerror="this.style.display='none'" />`
          : `<div class="game-icon-fallback">${esc((e.title || "游").slice(0, 1))}</div>`;

        const tagsHtml = (e.ai_tags || [])
          .slice(0, 3)
          .map((t) => `<button type="button" class="tag-pill clickable-tag" data-tag="${esc(t)}">${esc(t)}</button>`)
          .join("");

        const signalHtml = e.signal_badge ? `<span class="signal-pill">${esc(e.signal_badge)}</span>` : "";
        const deepHtml = e.has_deep_ai ? `<span class="deep-ai-badge" title="含深度爆火原因人工/AI精析">深度精析</span>` : "";

        return `
          <tr>
            <td class="col-rank">
              <div class="rank-cell">
                <span class="rank-num ${rankCls}">#${e.rank_pos}</span>
                ${deltaBadge}
                <button type="button" class="star-btn ${starred ? "starred" : ""}" data-star="${esc(e.game_uid)}" title="${starred ? "取消星标" : "加入竞品星标盯盘"}">
                  ${starred ? "★" : "☆"}
                </button>
              </div>
            </td>
            <td class="col-book">
              <div class="book-cell">
                ${iconHtml}
                <div class="book-info">
                  <div class="book-title-row">
                    <button type="button" class="book-title-btn" data-open-game="${esc(e.game_uid)}">${esc(e.title)}</button>
                    ${deepHtml}
                    ${signalHtml}
                  </div>
                  <div class="book-meta-line">
                    <span>${esc(e.developer || "小游戏团队")}</span>
                    <span>·</span>
                    <span>${esc(e.sub_category || e.category)}</span>
                    ${renderSizeBadge(e)}
                  </div>
                  <div class="book-tags-row">${tagsHtml}</div>
                </div>
              </div>
            </td>
            <td class="col-genre">
              <div class="genre-cell">
                <span class="genre-pill">${esc(e.category)}</span>
                <span class="mon-badge ${monBadgeClass(e.monetization)}">${esc(e.monetization)}</span>
              </div>
            </td>
            <td class="col-heat">
              <div class="heat-cell">
                <span class="platform-pill" style="border-color:${esc(e.badge_color)}33;color:${esc(e.badge_color)};">${esc(e.platform_short)}</span>
                <div class="heat-sub">${esc(e.board_name)}</div>
              </div>
            </td>
            <td class="col-trend">
              ${RadarCharts.renderSparkline(e.history, e.rank_pos, e.delta_status)}
            </td>
            <td class="col-score">
              <div class="score-badge">${e.ai_score}</div>
            </td>
            <td class="col-action">
              <button type="button" class="btn btn-secondary btn-sm" data-open-game="${esc(e.game_uid)}">爆火拆解</button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderRadarView() {
    const ins = state.payload?.insights;
    if (!ins) return;

    // 1. Category distribution bar chart
    $("category-chart-container").innerHTML = RadarCharts.renderCategoryDistribution(ins.category_distribution || []);

    // 2. Mechanic radar list
    $("mechanic-radar-list").innerHTML = (ins.mechanic_radar || [])
      .map(
        (m) => `
          <div class="trope-item" data-jump-tag="${esc(m.tag)}" role="button" tabindex="0">
            <div class="trope-top">
              <span class="trope-name">${esc(m.tag)}</span>
              <span class="trope-meta">${m.count}款 (${m.share}%) · 均分 <strong>${m.avg_ai_score}</strong></span>
            </div>
            <div class="trope-samples">代表热游：${(m.samples || []).map((s) => `《${esc(s)}》`).join("、")}</div>
          </div>
        `
      )
      .join("");

    // 3. Blue-ocean mechanic co-occurrence grid
    $("blue-ocean-grid").innerHTML = (ins.blue_ocean_combos || [])
      .map(
        (c) => `
          <div class="blue-ocean-card">
            <div class="bo-head">
              <span class="bo-badge">${esc(c.competition_label)}</span>
              <span class="bo-score">机会分 ${c.blue_ocean_index}</span>
            </div>
            <div class="bo-pair">${esc(c.pair)}</div>
            <div class="bo-meta">在榜仅 ${c.supply_count} 款 · 均分 ${c.avg_ai_score} · 主阵地：${esc(c.dominant_platform)}</div>
            <div class="bo-samples">
              ${(c.benchmarks || [])
                .map((b) => `<button type="button" class="bo-sample-btn" data-open-game="${esc(b.game_uid)}">《${esc(b.title)}》(${esc(b.platform_short)}#${b.rank_pos})</button>`)
                .join("")}
            </div>
          </div>
        `
      )
      .join("");

    // 4. Platform x Category matrix
    const mat = ins.platform_category_matrix || { categories: [], rows: [] };
    const headCells = (mat.categories || []).map((c) => `<th>${esc(c)}</th>`).join("");
    const bodyRows = (mat.rows || [])
      .map((row) => {
        const tds = (mat.categories || [])
          .map((c) => {
            const val = row.cells[c] || 0;
            const alpha = Math.min(0.82, val / 45);
            const bg = val > 0 ? `rgba(16, 185, 129, ${alpha.toFixed(2)})` : "transparent";
            const color = alpha > 0.45 ? "#FFFFFF" : "#18181B";
            return `<td style="background:${bg};color:${color};font-family:var(--font-mono);font-weight:${val >= 20 ? 700 : 500};">${val ? val + "%" : "-"}</td>`;
          })
          .join("");
        return `<tr><td class="matrix-plat">${esc(row.platform)} <span class="muted">(${row.total})</span></td>${tds}</tr>`;
      })
      .join("");
    $("platform-matrix-wrap").innerHTML = `
      <table class="matrix-table">
        <thead><tr><th>榜单生态</th>${headCells}</tr></thead>
        <tbody>${bodyRows}</tbody>
      </table>
    `;

    // 5. Cross-board dominators
    $("dominators-list").innerHTML = (ins.cross_board_dominators || []).length
      ? ins.cross_board_dominators
          .map(
            (d) => `
              <div class="spotlight-item" data-open-game="${esc(d.game_uid)}" role="button" tabindex="0">
                <div class="spot-top">
                  <strong>${esc(d.title)}</strong>
                  <span class="score-pill">${d.ai_score}</span>
                </div>
                <div class="spot-sub">${esc(d.category)} · ${esc(d.monetization)} · 最高 #${d.best_rank}</div>
                <div class="spot-boards">${(d.boards || []).join(" / ")}</div>
              </div>
            `
          )
          .join("")
      : `<div class="empty-muted">暂无多榜霸屏作品</div>`;

    // 6. Dark horses
    $("darkhorses-list").innerHTML = (ins.dark_horses || []).length
      ? ins.dark_horses
          .map(
            (d) => `
              <div class="spotlight-item" data-open-game="${esc(d.game_uid)}" role="button" tabindex="0">
                <div class="spot-top">
                  <strong>${esc(d.title)}</strong>
                  <span class="delta-badge delta-new">${esc(d.board_name)} #${d.rank_pos}</span>
                </div>
                <div class="spot-sub">${esc(d.category)} · ${esc(d.monetization)} · AI分 ${d.ai_score}</div>
              </div>
            `
          )
          .join("")
      : `<div class="empty-muted">暂无新游异动数据</div>`;

    // 7. Dropped games
    $("dropped-list").innerHTML = (ins.dropped_games || []).length
      ? ins.dropped_games
          .map(
            (d) => `
              <div class="spotlight-item">
                <div class="spot-top">
                  <strong>${esc(d.title)}</strong>
                  <span class="delta-badge delta-down">昨日 #${d.prev_rank}</span>
                </div>
                <div class="spot-sub">${esc(d.platform_short)} · ${esc(d.board_name)} · ${esc(d.category)}</div>
              </div>
            `
          )
          .join("")
      : `<div class="empty-muted">当前为首日基线快照；次日自动采集后将实时呈现掉榜追踪。</div>`;
  }

  function renderPitchesView() {
    const ins = state.payload?.insights;
    if (!ins) return;

    // Tag picker for custom studio
    const allTags = (ins.mechanic_radar || []).slice(0, 12).map((m) => m.tag);
    if (!state.studioTags.length && allTags.length >= 2) {
      state.studioTags = [allTags[0], allTags[1]];
    }
    $("studio-tag-picker").innerHTML = allTags
      .map((t) => {
        const active = state.studioTags.includes(t);
        return `<button type="button" class="studio-tag-btn ${active ? "active" : ""}" data-studio-tag="${esc(t)}">${esc(t)}</button>`;
      })
      .join("");

    // 6 AI Pitches grid
    $("pitches-grid").innerHTML = (ins.ai_pitches || [])
      .map(
        (p) => `
          <article class="panel pitch-card">
            <div class="pitch-head">
              <span class="pitch-plat">${esc(p.target_platform)}</span>
              <span class="pitch-score">机会分 ${p.opportunity_score}</span>
            </div>
            <h3 class="pitch-title">${esc(p.title)}</h3>
            <div class="pitch-formula"><strong>融合公式：</strong>${esc(p.formula)}</div>
            <div class="pitch-block"><strong>黄金前 3 分钟心流：</strong>${esc(p.hook_3min)}</div>
            <div class="pitch-block"><strong>核心留存循环：</strong>${esc(p.core_loop)}</div>
            <div class="pitch-risk"><strong>立项避坑提示：</strong>${esc(p.risk_note)}</div>
            <div class="pitch-benchmarks">
              <span>对标爆款：</span>
              ${(p.benchmarks || [])
                .map((b) => `<button type="button" class="bo-sample-btn" data-open-game="${esc(b.game_uid)}">《${esc(b.title)}》(${esc(b.platform_short)}#${b.rank_pos})</button>`)
                .join("")}
            </div>
            <div class="pitch-actions">
              <button type="button" class="btn btn-secondary btn-sm" data-copy-prompt="${esc(p.prompt || "")}">复制 AI 立项 Prompt</button>
            </div>
          </article>
        `
      )
      .join("");
  }

  async function openGameDrawer(gameUid) {
    const entries = state.payload?.entries || [];
    const entry = entries.find((e) => e.game_uid === gameUid);
    if (!entry) return;

    $("drawer-backdrop").classList.remove("hidden");
    $("game-drawer").classList.remove("hidden");
    $("drawer-platform-badge").textContent = `${entry.platform_name} · ${entry.board_name} #${entry.rank_pos}`;
    $("drawer-game-title").textContent = entry.title;
    $("drawer-body").innerHTML = `<div class="empty-cell">正在加载《${esc(entry.title)}》爆火原因深度拆解...</div>`;

    const analysis = await RadarAPI.fetchGameAnalysis(gameUid, state.payload);
    if (!analysis) {
      $("drawer-body").innerHTML = `<div class="empty-cell">暂无该小游戏拆解数据。</div>`;
      return;
    }

    const iconHtml = entry.icon_url
      ? `<img class="drawer-game-icon" src="${esc(entry.icon_url)}" alt="${esc(entry.title)}" />`
      : `<div class="game-icon-fallback" style="width:60px;height:60px;font-size:22px;">${esc(entry.title.slice(0, 1))}</div>`;

    const strengthsHtml = (analysis.strengths || []).map((s) => `<li>${esc(s)}</li>`).join("");
    const risksHtml = (analysis.risks || []).map((r) => `<li>${esc(r)}</li>`).join("");
    const isDeep = analysis.engine === "antigravity-cloud-agent";

    $("drawer-body").innerHTML = `
      <div class="drawer-hero-row">
        ${iconHtml}
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
            <span class="genre-pill">${esc(entry.category)}</span>
            <span class="mon-badge ${monBadgeClass(entry.monetization)}">${esc(entry.monetization)}</span>
            ${renderSizeBadge(entry)}
            ${isDeep ? `<span class="deep-ai-badge">AI 深度爆火精析</span>` : `<span class="tag-pill">规则引擎拆解</span>`}
          </div>
          <div style="font-size:12.5px;color:#52525B;">开发/发行：${esc(entry.developer || "微信小游戏生态")} · 细分玩法：${esc(entry.sub_category || entry.category)}</div>
        </div>
      </div>

      <div class="viral-highlight-box">
        <div class="viral-highlight-title">核心爆火归因 · WHY IT WENT VIRAL</div>
        <div class="viral-highlight-text"><strong>${esc(analysis.one_liner || "")}</strong></div>
        <div class="viral-highlight-text" style="margin-top:8px;">${esc(analysis.why_viral || "")}</div>
      </div>

      <div class="drawer-grid-2">
        <div class="drawer-card">
          <h4 class="drawer-card-title">五维爆火潜力雷达（综合 ${analysis.ai_score || entry.ai_score}）</h4>
          ${RadarCharts.renderRadarPentagon(analysis.dimensions || entry.dimensions)}
        </div>
        <div class="drawer-card">
          <h4 class="drawer-card-title">核心玩法循环 &amp; 变现杠杆</h4>
          <p class="drawer-p"><strong>核心循环：</strong>${esc(analysis.core_loop || "-")}</p>
          <p class="drawer-p"><strong>变现结构：</strong>${esc(analysis.monetization_detail || "-")}</p>
          <p class="drawer-p"><strong>获客买量：</strong>${esc(analysis.acquisition_hook || "-")}</p>
          <p class="drawer-p"><strong>目标画像：</strong>${esc(analysis.player_profile || "-")}</p>
        </div>
      </div>

      <div class="drawer-card mt-14">
        <h4 class="drawer-card-title">榜单排名走势（${esc(entry.board_name)}）</h4>
        ${RadarCharts.renderTrendChart(analysis.history || entry.history, entry.board_name)}
      </div>

      <div class="drawer-grid-2 mt-14">
        <div class="drawer-card">
          <h4 class="drawer-card-title">可复用爆款优势</h4>
          <ul class="drawer-list">${strengthsHtml}</ul>
        </div>
        <div class="drawer-card">
          <h4 class="drawer-card-title">风险与生命周期预警</h4>
          <ul class="drawer-list">${risksHtml}</ul>
        </div>
      </div>

      <div class="drawer-takeaway mt-14">
        <strong>给研发 / 发行团队的实操启发：</strong>
        <span>${esc(analysis.dev_takeaway || "")}</span>
      </div>

      ${
        entry.game_url
          ? `<div style="margin-top:16px;text-align:right;"><a class="btn btn-secondary btn-sm" href="${esc(entry.game_url)}" target="_blank" rel="noopener noreferrer">查看源平台详情页 ↗</a></div>`
          : ""
      }
    `;
  }

  function closeDrawer() {
    $("drawer-backdrop").classList.add("hidden");
    $("game-drawer").classList.add("hidden");
  }

  function renderCalendar() {
    const available = new Set(state.payload?.meta?.available_dates || []);
    const y = state.calYear;
    const m = state.calMonth;
    $("cal-month-title").textContent = `${y}年 ${m + 1}月`;

    const firstDay = new Date(y, m, 1).getDay();
    const daysInMonth = new Date(y, m + 1, 0).getDate();
    const cells = [];
    for (let i = 0; i < firstDay; i++) cells.push(`<span class="cal-cell empty"></span>`);
    for (let d = 1; d <= daysInMonth; d++) {
      const ds = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const hasSnap = available.has(ds);
      const isSelected = ds === state.selectedDate;
      cells.push(
        `<button type="button" class="cal-cell ${hasSnap ? "has-snap" : "no-snap"} ${isSelected ? "selected" : ""}" data-cal-date="${ds}" ${hasSnap ? "" : "disabled"}>${d}</button>`
      );
    }
    $("cal-grid").innerHTML = cells.join("");
  }

  function renderXRayResult(res) {
    const el = $("standalone-xray-result");
    el.classList.remove("hidden");
    el.innerHTML = `
      <div class="xray-head">
        <div>
          <div class="xray-score">综合诊断分：<strong>${res.overall_score}</strong> / 100</div>
          <div class="xray-tags">${(res.style_tags || []).map((t) => `<span class="tag-pill">${esc(t)}</span>`).join("")}</div>
        </div>
        <div class="xray-metrics">
          <span>前30秒上手 <b>${res.scores.hook_score}</b></span>
          <span>核心循环 <b>${res.scores.loop_score}</b></span>
          <span>变现闭环 <b>${res.scores.mon_score}</b></span>
          <span>裂变买量 <b>${res.scores.viral_score}</b></span>
          <span>差异化 <b>${res.scores.diff_score}</b></span>
        </div>
      </div>
      <ul class="drawer-list" style="margin-top:12px;">
        ${(res.suggestions || []).map((s) => `<li>${esc(s)}</li>`).join("")}
      </ul>
    `;
  }

  function bindEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
    $("brand-home").addEventListener("click", () => switchView("rankings"));

    // Delegate clicks across app
    document.addEventListener("click", async (ev) => {
      const t = ev.target;

      // Jump platform from health chip
      const healthChip = t.closest("[data-jump-plat]");
      if (healthChip) {
        state.selectedPlatform = healthChip.dataset.jumpPlat;
        state.selectedBoard = "all";
        switchView("rankings");
        renderFilterPills();
        renderRankings();
        return;
      }

      // Platform pill
      const platBtn = t.closest("[data-plat]");
      if (platBtn) {
        state.selectedPlatform = platBtn.dataset.plat;
        const platObj = (state.payload?.platforms || []).find((p) => p.key === state.selectedPlatform);
        state.selectedBoard = platObj ? platObj.boards[0]?.key || "all" : "all";
        renderFilterPills();
        renderRankings();
        return;
      }

      // Board pill
      const boardBtn = t.closest("[data-board]");
      if (boardBtn) {
        state.selectedBoard = boardBtn.dataset.board;
        renderFilterPills();
        renderRankings();
        return;
      }

      // Category pill
      const catBtn = t.closest("[data-cat]");
      if (catBtn) {
        state.selectedCategory = catBtn.dataset.cat;
        renderFilterPills();
        renderRankings();
        return;
      }

      // Jump category from Radar bar chart
      const catJump = t.closest("[data-cat-jump]");
      if (catJump) {
        state.selectedCategory = catJump.dataset.catJump;
        state.selectedPlatform = "all";
        switchView("rankings");
        renderFilterPills();
        renderRankings();
        showToast(`已筛选分类：${state.selectedCategory}`);
        return;
      }

      // Monetization pill
      const monBtn = t.closest("[data-mon]");
      if (monBtn) {
        state.selectedMonetization = monBtn.dataset.mon;
        renderFilterPills();
        renderRankings();
        return;
      }

      // Size tier pill
      const sizeBtn = t.closest("[data-size]");
      if (sizeBtn) {
        state.selectedSizeTier = sizeBtn.dataset.size;
        renderFilterPills();
        renderRankings();
        return;
      }

      // Signal chips
      const sigBtn = t.closest("[data-signal]");
      if (sigBtn) {
        state.selectedSignal = sigBtn.dataset.signal;
        document.querySelectorAll("[data-signal]").forEach((b) => b.classList.toggle("active", b === sigBtn));
        renderRankings();
        return;
      }

      // Star button
      const starBtn = t.closest("[data-star]");
      if (starBtn) {
        toggleStar(starBtn.dataset.star);
        return;
      }

      // Clickable tag pill
      const tagBtn = t.closest("[data-tag], [data-jump-tag]");
      if (tagBtn) {
        state.selectedTag = tagBtn.dataset.tag || tagBtn.dataset.jumpTag;
        state.selectedPlatform = "all";
        switchView("rankings");
        renderFilterPills();
        renderRankings();
        showToast(`按机制标签筛选：${state.selectedTag}`);
        return;
      }

      // Open single-game viral breakdown drawer
      const openBtn = t.closest("[data-open-game]");
      if (openBtn) {
        await openGameDrawer(openBtn.dataset.openGame);
        return;
      }

      // Studio tag picker
      const stBtn = t.closest("[data-studio-tag]");
      if (stBtn) {
        const tag = stBtn.dataset.studioTag;
        if (state.studioTags.includes(tag)) {
          state.studioTags = state.studioTags.filter((x) => x !== tag);
        } else if (state.studioTags.length < 3) {
          state.studioTags.push(tag);
        } else {
          state.studioTags = [...state.studioTags.slice(1), tag];
        }
        renderPitchesView();
        return;
      }

      // Copy prompt
      const copyBtn = t.closest("[data-copy-prompt]");
      if (copyBtn) {
        try {
          await navigator.clipboard.writeText(copyBtn.dataset.copyPrompt);
          showToast("已复制 AI 立项提示词");
        } catch (_) {
          showToast("复制失败，请手动选中复制");
        }
        return;
      }

      // Calendar date click
      const calBtn = t.closest("[data-cal-date]");
      if (calBtn && !calBtn.disabled) {
        $("calendar-popover").classList.add("hidden");
        state.calOpen = false;
        await loadData(calBtn.dataset.calDate);
        return;
      }

      // Close popovers if clicking outside
      if (!t.closest("#calendar-picker")) {
        $("calendar-popover").classList.add("hidden");
        state.calOpen = false;
      }
      if (!t.closest(".export-group")) {
        $("export-menu").classList.add("hidden");
      }
    });

    // Clear tag
    $("clear-tag-btn").addEventListener("click", () => {
      state.selectedTag = "";
      renderRankings();
    });

    // Search & sort
    $("search-input").addEventListener("input", (e) => {
      state.searchQuery = e.target.value;
      $("search-clear").classList.toggle("hidden", !state.searchQuery);
      renderRankings();
    });
    $("search-clear").addEventListener("click", () => {
      state.searchQuery = "";
      $("search-input").value = "";
      $("search-clear").classList.add("hidden");
      renderRankings();
    });
    $("sort-select").addEventListener("change", (e) => {
      state.sortBy = e.target.value;
      renderRankings();
    });

    // Drawer close
    $("drawer-close").addEventListener("click", closeDrawer);
    $("drawer-backdrop").addEventListener("click", closeDrawer);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeDrawer();
        $("report-modal-backdrop").classList.add("hidden");
      }
    });

    // Calendar trigger
    $("date-picker-trigger").addEventListener("click", (e) => {
      e.stopPropagation();
      state.calOpen = !state.calOpen;
      $("calendar-popover").classList.toggle("hidden", !state.calOpen);
      if (state.calOpen) renderCalendar();
    });
    $("cal-prev-month").addEventListener("click", (e) => {
      e.stopPropagation();
      state.calMonth -= 1;
      if (state.calMonth < 0) {
        state.calMonth = 11;
        state.calYear -= 1;
      }
      renderCalendar();
    });
    $("cal-next-month").addEventListener("click", (e) => {
      e.stopPropagation();
      state.calMonth += 1;
      if (state.calMonth > 11) {
        state.calMonth = 0;
        state.calYear += 1;
      }
      renderCalendar();
    });
    $("cal-jump-latest").addEventListener("click", async () => {
      $("calendar-popover").classList.add("hidden");
      state.calOpen = false;
      await loadData("");
    });

    // Export menu
    $("btn-export-toggle").addEventListener("click", (e) => {
      e.stopPropagation();
      $("export-menu").classList.toggle("hidden");
    });
    $("btn-export-md").addEventListener("click", () => {
      $("export-menu").classList.add("hidden");
      const md = RadarAPI.buildMarkdownFromPayload(state.payload || {});
      $("report-md-content").textContent = md;
      $("report-modal-backdrop").classList.remove("hidden");
    });
    $("btn-copy-md").addEventListener("click", async () => {
      await navigator.clipboard.writeText($("report-md-content").textContent || "");
      showToast("已复制 Markdown 日报全文");
    });
    $("btn-download-md").addEventListener("click", () => {
      const md = $("report-md-content").textContent || "";
      RadarAPI.triggerDownload(new Blob([md], { type: "text/markdown;charset=utf-8;" }), `minigame-radar-${state.selectedDate || "latest"}.md`);
    });
    $("report-modal-close").addEventListener("click", () => $("report-modal-backdrop").classList.add("hidden"));
    $("btn-export-csv").addEventListener("click", () => {
      $("export-menu").classList.add("hidden");
      RadarAPI.exportCSVBlob(getFilteredEntries(), `minigame-radar-${state.selectedDate || "latest"}.csv`);
      showToast("已导出 CSV 榜单表格");
    });
    $("btn-export-json").addEventListener("click", () => {
      $("export-menu").classList.add("hidden");
      const blob = new Blob([JSON.stringify(state.payload || {}, null, 2)], { type: "application/json;charset=utf-8;" });
      RadarAPI.triggerDownload(blob, `minigame-radar-${state.selectedDate || "latest"}.json`);
      showToast("已导出 JSON 快照");
    });

    // Refresh
    $("btn-refresh").addEventListener("click", async () => {
      const lbl = $("refresh-label");
      lbl.textContent = "刷新中...";
      try {
        const res = await RadarAPI.triggerLiveRefresh();
        if (res.staticMode) {
          await loadData(state.selectedDate);
          showToast("当前为 GitHub Pages 静态模式，每日定时自动同步最新榜单");
        } else {
          await loadData("");
          showToast(`实时同步完成，共抓取 ${res.total_records || 0} 条记录`);
        }
      } catch (err) {
        showToast(err.message);
      } finally {
        lbl.textContent = "立即刷新";
      }
    });

    // Custom pitch generator
    $("btn-generate-pitch").addEventListener("click", async () => {
      const plat = $("studio-platform").value;
      const cat = $("studio-category").value;
      const res = await RadarAPI.generateCustomPitch(plat, cat, state.studioTags, state.payload?.entries || []);
      const out = $("custom-pitch-output");
      out.classList.remove("hidden");
      out.innerHTML = `
        <div class="pitch-head">
          <span class="pitch-plat">${esc(res.target_platform)}</span>
          <span class="pitch-score">定制立项已生成</span>
        </div>
        <h3 class="pitch-title">${esc(res.title)}</h3>
        <div class="pitch-formula"><strong>核心融合公式：</strong>${esc(res.formula)}</div>
        <div class="pitch-block"><strong>黄金前 3 分钟心流：</strong>${esc(res.hook_3min)}</div>
        <div class="pitch-benchmarks">
          <span>对标热游：</span>
          ${(res.benchmarks || [])
            .map((b) => `<button type="button" class="bo-sample-btn" data-open-game="${esc(b.game_uid)}">《${esc(b.title)}》(${esc(b.platform_short)}#${b.rank_pos})</button>`)
            .join("")}
        </div>
        <div class="pitch-actions">
          <button type="button" class="btn btn-primary btn-sm" data-copy-prompt="${esc(res.prompt)}">一键复制立项 Prompt</button>
        </div>
      `;
    });

    // Standalone 3-min X-Ray
    const pitchInput = $("standalone-pitch-input");
    pitchInput.addEventListener("input", () => {
      $("standalone-pitch-count").textContent = `当前字数：${pitchInput.value.replace(/\s+/g, "").length} 字`;
    });
    $("btn-fill-sample-pitch").addEventListener("click", () => {
      pitchInput.value =
        "【游戏名】《夜市烧烤摊：烟火三消》\n" +
        "【前30秒上手】竖屏单手操作，零文字引导，炭火滋滋ASMR音效+高饱和度烤串视觉，开局直接拖走3串肥牛触发清屏暴击，3秒看懂规则。\n" +
        "【核心循环】美食排序消除→交付食客订单赚金币→升级夜市霓虹摊位与新菜品→参与微信好友地域摊王排行。\n" +
        "【商业化变现】混变(IAA+IAP)：第3关烤架空间骤紧时触发首个激励视频解锁加宽烤架/复活，搭配6元免广告新手礼包与赛季通行证。\n" +
        "【买量与裂变】短视频前3秒用“强迫症清空烤架差一步失败”实录引流，微信群支持好友助力解锁隐藏小龙虾菜品。";
      $("standalone-pitch-count").textContent = `当前字数：${pitchInput.value.replace(/\s+/g, "").length} 字`;
    });
    $("btn-run-standalone-xray").addEventListener("click", async () => {
      const txt = pitchInput.value.trim();
      if (txt.length < 20) {
        showToast("请至少输入 20 字立项案或点击「填入示范立项案」");
        return;
      }
      const res = await RadarAPI.analyzePitch(txt);
      renderXRayResult(res);
    });
  }

  loadWatchlist();
  bindEvents();
  loadData();
})();
