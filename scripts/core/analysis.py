# -*- coding: utf-8 -*-
"""交叉分析引擎：让六层数据产生 1+1>2 的结论。

1. priority:    优先级 = 考频 × 大纲等级权重 × (1 - 掌握度)   -> "下一步学什么"
2. weak_points: 错因 × 知识点归因                             -> 薄弱点清单
3. template_verify: 方法卡 × 真题反查                         -> 过滤无效模板
4. reading_guide:  高频考点 × 章节分布                        -> 精读指南
"""
from . import ingest, models

LEVEL_WEIGHT = {"掌握": 3, "会": 2.5, "理解": 2, "了解": 1, "": 2}


def priority(tree, top_n=20):
    """返回按学习优先级排序的考点列表。"""
    rows = []
    for n in models.walk(tree):
        if n["kind"] != "point":
            continue
        ex, per, out = n["exam"], n["personal"], n["outline"]
        if not out["in_syllabus"]:
            continue
        freq = ex["frequency"]
        level_w = LEVEL_WEIGHT.get(out["level"], 2)
        mastery = per["mastery"] if per["mastery"] >= 0 else 100
        score = round(freq * level_w * (1 - mastery / 100), 2)
        rows.append({
            "path": n["path"],
            "name": n["name"],
            "frequency": freq,
            "level": out["level"],
            "mastery": mastery,
            "error_count": per["error_count"],
            "priority": score,
            "years": ex["years"],
            "types": ex["types"],
        })
    rows.sort(key=lambda r: (-r["priority"], -r["frequency"]))
    return rows[:top_n]


def weak_points(tree):
    """按错题数排序的薄弱考点。"""
    rows = []
    for n in models.walk(tree):
        if n["kind"] != "point" or n["personal"]["error_count"] == 0:
            continue
        rows.append({
            "path": n["path"],
            "name": n["name"],
            "error_count": n["personal"]["error_count"],
            "error_types": n["personal"]["error_types"],
            "note": n["personal"]["notes"],
            "mastery": n["personal"]["mastery"],
        })
    rows.sort(key=lambda r: -r["error_count"])
    return rows


def template_verify(tree, exam_items, min_hits=1):
    """方法卡 × 真题反查：方法标题命中真题文本则标记 verified。

    启发式：方法标题中 >=2 字的关键词在真题文本出现即视为命中。
    """
    exam_text = "\n".join((ingest.read_item_text(it["id"]) or "") for it in exam_items)
    if not exam_text.strip():
        return {"verified": 0, "total": 0}
    verified = total = 0
    for n in models.walk(tree):
        for m in n["methods"]:
            total += 1
            keys = [k for k in m.get("title", "") if not k.isspace()]
            hits = sum(1 for i in range(len(keys) - 1) if keys[i] + keys[i + 1] in exam_text)
            m["verified"] = hits >= min_hits or m.get("title", "")[:6] in exam_text
            if m["verified"]:
                verified += 1
    models.save_tree(tree)
    return {"verified": verified, "total": total}


def reading_guide(tree):
    """按章节汇总高频考点，生成精读指南。"""
    guide = []
    for ch in tree["children"]:
        ch_freq = 0
        hot = []
        for tp in ch["children"]:
            for pt in tp["children"]:
                if pt["exam"]["frequency"] > 0:
                    ch_freq += pt["exam"]["frequency"]
                    hot.append({"name": pt["name"], "freq": pt["exam"]["frequency"]})
        if ch_freq > 0:
            hot.sort(key=lambda h: -h["freq"])
            guide.append({
                "chapter": ch["name"],
                "total_freq": ch_freq,
                "hot_points": hot[:3],
                "suggest": "精读" if ch_freq >= 5 else ("重点" if ch_freq >= 2 else "浏览"),
            })
    guide.sort(key=lambda g: -g["total_freq"])
    return guide


# ---------- 北航大纲组卷 ----------
LEVEL_ORDER = {"掌握": 0, "理解": 1, "了解": 2}  # 掌握级优先


def make_paper(tree, n=12, prefer_mastery=True):
    """按北航大纲生成试卷：掌握级考点优先，再按考频排序；只选有内容可出题的考点。
    返回: {title, questions: [{chapter, name, level, frequency, concept, formulas}]}
    """
    # 判定是否北航大纲骨架（章节来源标注）
    buaa = any((ch.get("structure") or {}).get("source", "") == "北航2027大纲" for ch in tree["children"])
    rows = []
    for n_ in models.walk(tree):
        if n_["kind"] != "point":
            continue
        c = n_["content"]
        if not (c.get("concept") or c.get("formulas")):
            continue  # 无内容不出题
        level = n_["outline"]["level"] or "掌握"
        freq = n_["exam"]["frequency"]
        # 掌握级权重高
        level_p = LEVEL_ORDER.get(level, 1)
        rows.append({
            "chapter": _chapter_of(tree, n_),
            "name": n_["name"],
            "level": level,
            "frequency": freq,
            "concept": c.get("concept", "")[:400],
            "formulas": c.get("formulas", [])[:3],
        })
    # 排序：掌握优先 -> 考频降序 -> 名称
    rows.sort(key=lambda r: (LEVEL_ORDER.get(r["level"], 1), -r["frequency"]))
    if prefer_mastery:
        # 掌握级优先占满名额；不足时用其他级补足
        master = [r for r in rows if r["level"] == "掌握"]
        other = [r for r in rows if r["level"] != "掌握"]
        picked = (master + other)[:n]
    else:
        picked = rows[:n]
    return {
        "buaa_skeleton": buaa,
        "title": f"{tree['name']} · 按北航大纲出卷（掌握级优先）",
        "total_available": len(rows),
        "questions": picked,
    }


def _chapter_of(tree, node):
    """找考点所属章名。"""
    for ch in tree["children"]:
        if node["path"].startswith(ch["path"]):
            return ch["name"]
    return ""
