# -*- coding: utf-8 -*-
"""SQLite FTS5 全文索引：跨库检索资料文本。
- 表 items_fts(item_id, course, name, type, school, text)
- 入库时 upsert；重建时全量扫描。
用法:
    from core import search
    search.index_all()          # 全量重建索引
    search.index_item(item)     # 索引单条
    search.search('欧拉公式', top=10)  # 跨库搜索
"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "search.db")

_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
  item_id UNINDEXED,
  course UNINDEXED,
  name,
  type UNINDEXED,
  school UNINDEXED,
  text,
  tokenize = 'unicode61'
);
"""


def _conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    con = sqlite3.connect(DB)
    con.execute(_SCHEMA)
    return con


def index_item(item, text=None):
    """索引单条资料。text 为空时从文件读。"""
    if text is None:
        from . import ingest
        text = ingest.read_item_text(item["id"]) or ""
    con = _conn()
    con.execute("DELETE FROM items_fts WHERE item_id = ?", (item["id"],))
    con.execute(
        "INSERT INTO items_fts(item_id, course, name, type, school, text) VALUES (?,?,?,?,?,?)",
        (item["id"], item["course"], item.get("name", ""), item.get("type", ""),
         item.get("school", ""), text))
    con.commit()
    con.close()


def index_all(progress=False):
    """全量重建索引（跳过 discard 条目）。"""
    from . import ingest
    items = ingest.list_items(include_discard=False)
    con = _conn()
    con.execute("DELETE FROM items_fts")
    n = 0
    for it in items:
        text = ingest.read_item_text(it["id"]) or ""
        con.execute(
            "INSERT INTO items_fts(item_id, course, name, type, school, text) VALUES (?,?,?,?,?,?)",
            (it["id"], it["course"], it.get("name", ""), it.get("type", ""),
             it.get("school", ""), text))
        n += 1
    con.commit()
    con.close()
    return n


def search(query, top=10):
    """跨库搜索。返回 [{item_id, course, name, type, school, snippet, score}]"""
    if not query or not query.strip():
        return []
    con = _conn()
    # FTS5 MATCH：转义特殊字符，拆词用 OR 提高召回
    q = query.strip().replace('"', "").replace("'", "")
    try:
        rows = con.execute(
            "SELECT item_id, course, name, type, school, snippet(items_fts, 5, '⟪', '⟫', '…', 12), bm25(items_fts) "
            "FROM items_fts WHERE items_fts MATCH ? ORDER BY bm25(items_fts) LIMIT ?",
            (q, top)).fetchall()
    except sqlite3.OperationalError:
        # MATCH 语法错误时降级为 LIKE
        rows = con.execute(
            "SELECT item_id, course, name, type, school, substr(text,1,160), 0 "
            "FROM items_fts WHERE text LIKE ? LIMIT ?",
            (f"%{q}%", top)).fetchall()
    con.close()
    return [{"item_id": r[0], "course": r[1], "name": r[2], "type": r[3],
             "school": r[4], "snippet": r[5], "score": round(float(r[6]), 2)} for r in rows]


def search_by_course(query, course, top=10):
    """限定科目搜索。"""
    if not query:
        return []
    con = _conn()
    q = query.strip().replace('"', "")
    try:
        rows = con.execute(
            "SELECT item_id, course, name, type, school, snippet(items_fts, 5, '⟪', '⟫', '…', 12), bm25(items_fts) "
            "FROM items_fts WHERE items_fts MATCH ? AND course = ? ORDER BY bm25(items_fts) LIMIT ?",
            (q, course, top)).fetchall()
    except sqlite3.OperationalError:
        rows = con.execute(
            "SELECT item_id, course, name, type, school, substr(text,1,160), 0 "
            "FROM items_fts WHERE text LIKE ? AND course = ? LIMIT ?",
            (f"%{q}%", course, top)).fetchall()
    con.close()
    return [{"item_id": r[0], "course": r[1], "name": r[2], "type": r[3],
             "school": r[4], "snippet": r[5], "score": round(float(r[6]), 2)} for r in rows]


def stats():
    """索引统计。"""
    con = _conn()
    try:
        n = con.execute("SELECT COUNT(*) FROM items_fts").fetchone()[0]
        courses = dict(con.execute("SELECT course, COUNT(*) FROM items_fts GROUP BY course").fetchall())
    except sqlite3.OperationalError:
        n, courses = 0, {}
    con.close()
    return {"docs": n, "courses": courses}
