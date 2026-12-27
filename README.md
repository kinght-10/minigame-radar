# 小游雷达 · AI 驱动实时小程序游戏数据雷达与爆火归因

参考 [炼字雷达 (novel-radar)](https://kinght-10.github.io/novel-radar/) 全栈自动化架构打造的小程序游戏数据雷达系统。

实时追踪 **微信小游戏（畅销 IAP / 热门 IAA / 新游 / 6大分类频道）**、**4399小游戏** 与 **iOS 双端热游对照**，按 **8 大玩法分类** 与 **3 种变现模式** 分类展示，并对每一款热点小游戏提供深度 **爆火原因拆解（Why It Went Viral）**、核心玩法循环、买量/社交杠杆与立项工坊。

## 核心能力

1. **多源公开小游戏榜单实时采集（纯 Python 标准库，零外部爬虫依赖）**
   - **微信小游戏（应用宝官方实时数据源 `sj.qq.com/wechat-game`）**：畅销榜 (IAP)、热门人气榜 (IAA)、新游风向榜、6 大频道精选
   - **4399小游戏**：月度人气总榜 & 综合热玩榜
   - **iOS 双端热游对照**：Apple App Store 中国区免费/畅销游戏榜 RSS，监测 App + 小游戏双端共振爆款
2. **8 大玩法分类 × 3 大变现模式精准归类**
   - 统一归类至 **消除解谜、塔防割草、SLG策略、模拟经营、仙侠传奇RPG、放置卡牌、棋牌桌游、休闲竞技** 8 大核心赛道，并自动标注 **IAP内购 / IAA广告 / 混变(IAP+IAA)**。
3. **AI 爆火原因深度拆解抽屉**
   - 内置 `ai/game_analyses.json` 深度精析 + 启发式兜底，涵盖 **核心爆火归因、五维爆火潜力雷达图、核心玩法循环、商业化变现结构、获客买量/裂变杠杆、玩家画像、可复用优势与研发启发**。
4. **分类风向雷达 & 立项工坊**
   - 8 大玩法分类占比与 7 日增速 Δ、飙升爆火机制标签雷达、**蓝海玩法共现矩阵（高分 × 低供给）**、多榜赛道偏好对比矩阵、多榜霸屏/新游黑马/掉榜监测；
   - 内置 **AI 爆款小游戏融合立项生成器** 与 **「黄金前 3 分钟 & 买量转化」X-Ray 诊断器**。
5. **零成本全自动托管**
   - GitHub Actions 每日北京时间 **08:30 / 20:30** 自动抓取最新榜单、持久化压缩历史库 `minigame_radar.db.gz` 至独立 `data` 分支、分片构建并部署至 GitHub Pages。

## 本地运行与测试

```bash
# 1. 实时抓取并构建静态分片站点
python3 backend/scripts/import_ai_insights.py --ai-dir ai
python3 backend/scripts/build_static_site.py --scrape --output dist

# 2. 运行自动化测试
python3 -m unittest discover -s tests -v

# 3. 本地 FastAPI 实时模式（可选）
pip install -r requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
