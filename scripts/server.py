# -*- coding: utf-8 -*-
"""讲义工作台 · 复习资料加工厂 — FastAPI 服务入口。

启动:  python server.py   （浏览器打开 http://127.0.0.1:8710）
"""
import json
import os
import sys
import shutil
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core import ai, analysis, export, ingest, models, pipeline
from core import search as search_engine

BASE = os.path.dirname(os.path.abspath(__file__))
app = FastAPI(title="讲义工作台")

SUBJECT_MAP = {}  # course -> subject id，与 PWA 一致，可在设置中改


# ---------- 系统 ----------
@app.get("/api/status")
def status():
    return {
        "ai": ai.status(),
        "courses": ingest.list_courses(),
        "trees": models.list_trees(),
        "outputs": len(export.list_outputs()),
    }


# ---------- 资料入库 ----------
@app.post("/api/ingest")
async def ingest_file(course: str = Form(...), doc_type: str = Form("other"),
                      school: str = Form(""), file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename)[1] or ".txt"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(await file.read())
    tmp.close()
    try:
        item, status_ = ingest.ingest_file(tmp.name, course, doc_type,
                                           dest_name=os.path.splitext(file.filename)[0], school=school)
        if status_ == "ok":
            search_engine.index_item(item)   # 入库即同步全文索引
    finally:
        os.unlink(tmp.name)
    return {"item": item, "status": status_}


@app.post("/api/ingest/disk")
def ingest_disk(payload: dict):
    """从磁盘路径入库（本地文件夹里的资料）。payload: {path, course, doc_type, school}"""
    src = payload.get("path", "")
    if not os.path.exists(src):
        return {"error": "路径不存在"}
    item, status_ = ingest.ingest_file(src, payload.get("course", "未分课程"),
                                       payload.get("doc_type"), school=payload.get("school", ""))
    return {"item": item, "status": status_}


@app.get("/api/items")
def items(course: str = "", doc_type: str = ""):
    return ingest.list_items(course or None, doc_type or None)


# ---------- 全文检索 ----------
@app.get("/api/search")
def search(q: str = "", course: str = "", top: int = 10):
    """跨库全文检索。q 必填；course 可选限定科目。"""
    if not q.strip():
        return {"results": [], "note": "缺少关键词"}
    try:
        if course:
            results = search_engine.search_by_course(q, course, top)
        else:
            results = search_engine.search(q, top)
        return {"query": q, "results": results, "count": len(results)}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:120], "results": []}


@app.get("/api/search/rebuild")
def search_rebuild():
    """全量重建全文索引。"""
    n = search_engine.index_all()
    return {"indexed": n}


# ---------- 知识树 ----------
@app.get("/api/tree/{course}")
def tree(course: str):
    t = models.load_tree(course)
    if not t:
        return {"error": "课程知识树不存在，请先运行流水线"}
    return t


@app.post("/api/pipeline/{course}")
def run_pipeline(course: str, payload: dict = None):
    stage = (payload or {}).get("stage")
    reports = pipeline.run_all(course, stage)
    return {"reports": reports, "tree": models.load_tree(course)}


# ---------- 分析引擎 ----------
@app.get("/api/priority/{course}")
def priority(course: str, top: int = 20):
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    return {"rows": analysis.priority(t, top)}


@app.get("/api/weak/{course}")
def weak(course: str):
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    return {"rows": analysis.weak_points(t)}


@app.get("/api/guide/{course}")
def guide(course: str):
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    return {"rows": analysis.reading_guide(t)}


@app.post("/api/verify/{course}")
def verify(course: str):
    """方法卡 × 真题反查验证。"""
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    exams = ingest.list_items(course, "exam")
    return analysis.template_verify(t, exams)


@app.get("/api/paper/{course}")
def paper(course: str, n: int = 12):
    """按北航大纲组卷：掌握级考点优先，返回可出题考点清单。"""
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    return analysis.make_paper(t, n=n)


# ---------- 输出 ----------
@app.post("/api/handout/{course}")
def handout(course: str, payload: dict = None):
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    chapter = (payload or {}).get("chapter", "")
    md = export.generate_handout(t, chapter)
    fp = export.save_output(course, "handout", md)
    return {"file": fp, "markdown": md}


@app.post("/api/summary/{course}")
def summary(course: str, payload: dict = None):
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    chapter = (payload or {}).get("chapter", "")
    md = export.generate_summary(t, chapter)
    fp = export.save_output(course, "summary", md)
    return {"file": fp, "markdown": md}


@app.post("/api/cards/{course}")
def make_cards(course: str, payload: dict = None):
    """生成并同步卡片到 PWA。payload: {chapter, n, subject}"""
    t = models.load_tree(course)
    if not t:
        return {"error": "知识树不存在"}
    p = payload or {}
    cards = export.generate_cards(t, p.get("chapter", ""), n=int(p.get("n", 8)), subject=int(p.get("subject", 0)))
    cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
    pwa_dir = cfg.get("pwa_cards_path")
    if pwa_dir and os.path.isdir(pwa_dir):
        fp = export.save_cards_to_pwa(course, cards, pwa_dir)
        return {"cards": cards, "synced_to": fp}
    return {"cards": cards, "synced_to": None, "note": "未配置 pwa_cards_path"}


@app.get("/api/outputs")
def outputs(course: str = ""):
    return {"files": export.list_outputs(course or None)}


@app.get("/api/outputs/file")
def output_file(path: str):
    if os.path.isfile(path) and path.endswith(".md"):
        return FileResponse(path, media_type="text/markdown; charset=utf-8")
    return {"error": "文件不存在"}


app.mount("/", StaticFiles(directory=os.path.join(BASE, "static"), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
    uvicorn.run(app, host=cfg["server"]["host"], port=cfg["server"]["port"])
