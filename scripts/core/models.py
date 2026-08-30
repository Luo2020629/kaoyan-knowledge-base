# -*- coding: utf-8 -*-
"""六层知识树数据模型与 JSON 存储。

节点类型层级: course -> chapter -> topic -> point(考点)
六层属性: structure(结构) / outline(考纲) / exam(考情) / content(内容) / methods(方法) / personal(个人)
"""
import json
import os
import random
from datetime import date

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
TREES_DIR = os.path.join(DATA_DIR, "trees")


def new_id(prefix=""):
    return prefix + "%08x" % random.getrandbits(32)


def empty_node(kind, name, parent_path=""):
    return {
        "id": new_id(),
        "kind": kind,                # course | chapter | topic | point
        "name": name,
        "path": parent_path + "/" + name if parent_path else name,
        # 1 结构层
        "structure": {"source": "", "chapter_no": ""},
        # 2 考纲层
        "outline": {"in_syllabus": True, "level": "", "syllabus_source": ""},
        # 3 考情层
        "exam": {"frequency": 0, "years": [], "types": [], "scores": [], "notes": ""},
        # 4 内容层
        "content": {"concept": "", "formulas": [], "derivation": "", "examples": []},
        # 5 方法层
        "methods": [],
        # 6 个人层
        "personal": {"mastery": -1, "error_count": 0, "error_types": {}, "notes": ""},
        "children": [],
    }


def walk(node):
    """深度优先遍历所有节点(含自身)。"""
    yield node
    for c in node.get("children", []):
        yield from walk(c)


def find(tree, path):
    """按 path 查找节点。"""
    for n in walk(tree):
        if n["path"] == path:
            return n
    return None


def find_by_name(tree, name):
    for n in walk(tree):
        if n["name"] == name:
            return n
    return None


_NORM_RE = None


def _norm_name(s):
    """归一化节点名：去空白/括号内容/章节编号/分隔符/的，用于模糊匹配。"""
    global _NORM_RE
    import re
    s = re.sub(r"[\s\u3000]+", "", s or "")
    s = re.sub(r"[（(][^)）]*[)）]", "", s)
    s = re.sub(r"第[一二三四五六七八九十百0-9]+章", "", s)
    s = re.sub(r"[：:、\-—_/（）()]+", "", s)
    s = s.replace("的", "").strip()
    return s


def find_by_name_fuzzy(tree, name):
    """模糊查找：归一化精确 -> 双向包含 -> difflib 相似度 >=0.6。
    优先返回 point 节点；只匹配到 topic/chapter 时返回该上级节点（由调用方挂新点）。"""
    import difflib
    target = _norm_name(name)
    if not target:
        return None
    best = None
    best_ratio = 0.0
    for node in walk(tree):
        if node["kind"] not in ("point", "topic", "chapter"):
            continue
        cand = _norm_name(node["name"])
        if not cand or cand == "未分类":
            continue
        if cand == target:
            return node
        if target in cand or cand in target:
            if node["kind"] == "point":
                return node
            if best is None:
                best = node
            continue
        r = difflib.SequenceMatcher(None, cand, target).ratio()
        if r >= 0.6 and r > best_ratio:
            best_ratio = r
            best = node
    return best


def tree_file(course):
    return os.path.join(TREES_DIR, f"{course}_tree.json")


def save_tree(tree):
    os.makedirs(TREES_DIR, exist_ok=True)
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 版本管理：version 递增，meta 记录最近变更
    tree.setdefault("_meta", {})
    old_v = tree["_meta"].get("version", 0)
    tree["_meta"]["version"] = old_v + 1
    tree["_meta"]["updated_at"] = now
    history = tree["_meta"].setdefault("history", [])
    history.append(now)
    tree["_meta"]["history"] = history[-20:]  # 保留最近 20 次
    with open(tree_file(tree["name"]), "w", encoding="utf-8") as f:
        json.dump(tree, f, ensure_ascii=False, indent=2)


def load_tree(course):
    fp = tree_file(course)
    if os.path.exists(fp):
        with open(fp, encoding="utf-8") as f:
            t = json.load(f)
        t.setdefault("_meta", {"version": 0, "updated_at": "", "history": []})
        return t
    return None


def list_trees():
    out = []
    if os.path.isdir(TREES_DIR):
        for fn in os.listdir(TREES_DIR):
            if fn.endswith("_tree.json"):
                out.append(fn[: -len("_tree.json")])
    return out


def touch_meta(course):
    """记录课程构建日期到 meta。"""
    fp = os.path.join(TREES_DIR, "_meta.json")
    meta = {}
    if os.path.exists(fp):
        with open(fp, encoding="utf-8") as f:
            meta = json.load(f)
    meta[course] = {"updated": str(date.today())}
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
