from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import FRONTEND_DIR
from .service import MiniGameRadarService

app = FastAPI(title="小游雷达 · AI 驱动实时小程序游戏数据雷达", version="1.0.0")
service = MiniGameRadarService()


class PitchAnalyzeRequest(BaseModel):
    text: str


@app.get("/api/dashboard")
def get_dashboard(date: str = Query(default=""), light: bool = Query(default=False)):
    return service.build_dashboard_payload(snapshot_date=date or None, include_analyses=not light)


@app.get("/api/games/{game_uid:path}/analysis")
def get_game_analysis(game_uid: str):
    data = service.get_single_game_analysis(game_uid)
    if not data:
        raise HTTPException(status_code=404, detail="Game analysis not found")
    return data


@app.post("/api/refresh")
def trigger_refresh():
    return service.run_live_scrape()


@app.get("/api/pitches/custom")
def custom_pitch(platform: str = "wechat_iap", category: str = "消除解谜", tags: str = ""):
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    return service.generate_custom_pitch(platform, category, tag_list)


@app.post("/api/pitch/analyze")
def analyze_pitch(req: PitchAnalyzeRequest):
    return service.analyze_pitch(req.text)


@app.get("/api/report.md", response_class=PlainTextResponse)
def get_markdown_report(date: str = Query(default="")):
    return service.export_markdown_report(snapshot_date=date or None)


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
