# -*- coding: utf-8 -*-
"""六阶段加工流水线：骨架构建 -> 内容填充 -> 考情分析 -> 方法提炼 -> 个人画像 -> 融会输出。

每个阶段独立可跑，返回执行报告。AI 失败时降级处理，不中断流水线。
"""
import json
import re

from . import ai, ingest, models, prompts

MAX_CHUNK = 12000  # 单次喂给模型的字符上限


def _chunk(text, size=MAX_CHUNK):
    text = text.strip()
    return [text[i:i + size] for i in range(0, len(text), size)] if text else []


# ---------- 阶段 1: 骨架构建 ----------
def build_skeleton(course, textbook_items, syllabus_items):
    """资料章节名(hints) + 课本前文 + 大纲(北航优先) -> 章节树。返回 (tree, report)。"""
    hints = "、".join(it["name"] for it in textbook_items if it["name"])
    toc_text = ""
    for it in textbook_items[:3]:
        t = ingest.read_item_text(it["id"])
        # 取开头少量文字作为内部结构参考
        toc_text += f"\n[{it['name']}]\n" + (t[:4000] if t else "")
    # 大纲按学校优先级排序（北航 > 南航 > 其他 > 未知），只取前 3 份
    from .ingest import SCHOOL_RANK
    syllabus_items = sorted(syllabus_items, key=lambda it: SCHOOL_RANK.get(it.get("school", ""), 0), reverse=True)
    syllabus_text = ""
    for it in syllabus_items[:3]:
        t = ingest.read_item_text(it["id"])
        tag = f"{it['name']}（{it.get('school') or '未知学校'}大纲）"
        syllabus_text += f"\n[{tag}]\n" + (t[:8000] if t else "")

    tree = models.empty_node("course", course)
    if not (toc_text.strip() or syllabus_text.strip() or hints.strip()):
        # 兜底：无课本/大纲型资料时，用库内全部资料名（试卷/课件常含章节名）当建章线索
        names = [it["name"] for it in ingest.list_items(course) if it.get("name")]
        hints = "、".join(names)
        report_hint = "（按库内资料名兜底）"
    else:
        report_hint = ""
    if toc_text.strip() or syllabus_text.strip() or hints.strip():
        try:
            data = ai.chat_json(
                prompts.SKELETON_SYS,
                prompts.SKELETON_USER.format(course=course, hints=hints,
                                             toc=toc_text[:8000], syllabus=syllabus_text[:8000]),
            )
            data = _norm_json(data, "chapters")
            chapters = data.get("chapters", [])
        except Exception as e:  # noqa: BLE001
            chapters = _fallback_chapters(hints)
            report = [f"[骨架] AI 失败({e})，已按资料章节名降级建章"]
        else:
            report = [f"[骨架] 构建 {len(chapters)} 章{report_hint}"]
    else:
        chapters = []
        report = ["[骨架] 无任何可用素材，树为空，后续可补充"]

    for ch in chapters:
        ch_node = models.empty_node("chapter", ch.get("name", "未命名章"), tree["path"])
        src = ch.get("source", "")
        if src:
            ch_node["structure"]["source"] = src
        for tp in ch.get("topics", []):
            tp_node = models.empty_node("topic", tp.get("name", "未命名节"), ch_node["path"])
            for pt in tp.get("points", []):
                pt_node = models.empty_node("point", pt.get("name", "未命名考点"), tp_node["path"])
                lv = pt.get("level", "")
                if lv:
                    pt_node["outline"]["level"] = lv
                if pt.get("in_syllabus") is False:
                    pt_node["outline"]["in_syllabus"] = False
                tp_node["children"].append(pt_node)
            ch_node["children"].append(tp_node)
        tree["children"].append(ch_node)

    models.save_tree(tree)
    models.touch_meta(course)
    return tree, report


def _fallback_chapters(hints):
    """AI 不可用时：按资料章节名逐个建章（无内部结构，后续填充自动补考点）。"""
    chapters = []
    seen = set()
    for name in hints.replace("、", "\n").splitlines():
        name = name.strip()
        if name and name not in seen:
            seen.add(name)
            chapters.append({"name": name, "topics": []})
    return chapters


def _norm_json(data, key):
    """模型偶尔返回顶层数组而非对象：拍平为 {key: [...]}。dict 原样返回。"""
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        out = []
        for el in data:
            if isinstance(el, dict) and isinstance(el.get(key), list):
                out.extend(el[key])
            elif isinstance(el, dict):
                out.append(el)
        return {key: out}
    return {}


# ---------- 阶段 2: 内容填充 ----------
def fill_content(tree, items):
    report = []
    n_filled = 0
    cands = _candidate_names(tree)
    for it in items:
        text = ingest.read_item_text(it["id"]) or ""
        school = it.get("school", "")
        for chunk in _chunk(text):
            try:
                data = ai.chat_json(prompts.CONTENT_FILL_SYS, prompts.CONTENT_FILL_USER.format(
                    course=tree["name"], chapter=it["name"], school=school or "未知",
                    candidates=cands, text=chunk))
            except Exception as e:  # noqa: BLE001
                report.append(f"[内容] {it['name']}: AI 失败 {str(e)[:60]}")
                continue
            data = _norm_json(data, "points")
            for p in data.get("points", []):
                node = _match_or_create_point(tree, p.get("name", ""))
                if node is None:
                    continue
                _merge_content(node, p, school, tree["name"], src=it["name"])
                n_filled += 1
    models.save_tree(tree)
    report.append(f"[内容] 填充 {n_filled} 个知识点")
    return report


def _merge_content(node, p, school, course="", src=""):
    """内容合并 + 学校口径冲突消解（北航 > 南航 > 其他 > 未知）。
    高优先级覆盖低优先级并记录冲突；低优先级不覆盖但记差异。
    统考科目（数学/政治/英语）不做口径甄别：学校标记仅溯源，不触发覆盖与冲突记录。
    每次合并记录内容来源资料名（src）到 node.content.sources，支持考点级溯源。"""
    from .ingest import SCHOOL_RANK, is_national_exam
    national = is_national_exam(course)
    c = node["content"]
    c.setdefault("source_school", "")
    c.setdefault("conflicts", [])
    c.setdefault("sources", [])
    new = p.get("concept")
    cur = c["concept"]
    if src and src not in c["sources"]:
        c["sources"].append(src)   # 考点级来源追踪（无论内容是否覆盖都记录）
    if not new:
        return
    if national:
        # 统考科目：内容为空则填，非空则保留（不覆盖、不记冲突），仅记录来源学校
        if not cur:
            c["concept"] = new
        if school and not c["source_school"]:
            c["source_school"] = school
        for f in p.get("formulas", []):
            if f and f not in c["formulas"]:
                c["formulas"].append(f)
        if p.get("example"):
            c["examples"].append(p["example"])
        return
    rank_new, rank_cur = SCHOOL_RANK.get(school, 0), SCHOOL_RANK.get(c["source_school"], 0)
    if not cur:
        c["concept"] = new
        c["source_school"] = school
    elif rank_new > rank_cur:
        c["conflicts"].append({"from": c["source_school"] or "未知", "to": school,
                               "old": cur[:200], "new": new[:200]})
        c["concept"] = new
        c["source_school"] = school
    elif rank_new < rank_cur and school:
        c["conflicts"].append({"from": c["source_school"], "to": school,
                               "note": "低优先级口径未覆盖", "old": cur[:200]})
    for f in p.get("formulas", []):
        if f and f not in c["formulas"]:
            c["formulas"].append(f)
    if p.get("example"):
        c["examples"].append(p["example"])


def _match_or_create_point(tree, name):
    if not name:
        return None
    # 1) 模糊匹配已有节点（优先考点，其次上级主题）
    node = models.find_by_name_fuzzy(tree, name)
    if node is None:
        node = models.find_by_name(tree, name)
    if node is not None:
        return node if node["kind"] == "point" else _point_under(tree, node, name)
    # 2) 没匹配到 -> 挂到课程下唯一的"未分类"桶
    bucket = None
    for ch in tree["children"]:
        if ch["kind"] == "topic" and ch["name"] == "未分类":
            bucket = ch
            break
    if bucket is None:
        bucket = models.empty_node("topic", "未分类", tree["path"])
        tree["children"].append(bucket)
    pt = models.empty_node("point", name, bucket["path"])
    bucket["children"].append(pt)
    return pt


def _point_under(tree, parent, name):
    """在上级节点下新建考点（父为 chapter 时挂到其"未分类"主题下）。"""
    if parent["kind"] == "chapter":
        for tp in parent["children"]:
            if tp["name"] == "未分类":
                bucket = tp
                break
        else:
            bucket = models.empty_node("topic", "未分类", parent["path"])
            parent["children"].append(bucket)
    else:
        bucket = parent
    pt = models.empty_node("point", name, bucket["path"])
    bucket["children"].append(pt)
    return pt


def _candidate_names(tree, limit=100):
    """收集知识树考点名单，供 prompt 提示 AI 贴近已有节点名。"""
    names = [n["name"] for n in models.walk(tree)
             if n["kind"] == "point" and n["name"] != "未分类"]
    return "、".join(names[:limit])


# ---------- 阶段 3: 考情分析 ----------
def exam_analysis(tree, items):
    report = []
    total_hits = 0
    for it in items:
        text = ingest.read_item_text(it["id"]) or ""
        cands = _candidate_names(tree)
        school = it.get("school", "")
        for chunk in _chunk(text):
            try:
                data = ai.chat_json(prompts.EXAM_SYS, prompts.EXAM_USER.format(
                    course=tree["name"], source=it["type_zh"], school=school or "未知",
                    candidates=cands, text=chunk))
            except Exception as e:  # noqa: BLE001
                report.append(f"[考情] {it['name']}: AI 失败 {str(e)[:60]}")
                continue
            data = _norm_json(data, "points")
            for p in data.get("points", []):
                node = _match_or_create_point(tree, p.get("name", ""))
                if node is None:
                    continue
                ex = node["exam"]
                try:
                    ex["frequency"] += int(p.get("frequency", 1))
                except (TypeError, ValueError):
                    ex["frequency"] += 1
                for y in p.get("years", []):
                    if y and y not in ex["years"]:
                        ex["years"].append(str(y))
                for t in p.get("types", []):
                    if t and t not in ex["types"]:
                        ex["types"].append(t)
                # 记录考频统计的真题来源学校分布（目标院校真题权重更高）
                ex.setdefault("school_sources", {})
                src = school or "未知"
                ex["school_sources"][src] = ex["school_sources"].get(src, 0) + 1
                total_hits += 1
    models.save_tree(tree)
    report.append(f"[考情] 命中 {total_hits} 个考点")
    return report


# ---------- 阶段 4: 方法提炼 ----------
def attach_methods(tree, items):
    report = []
    n = 0
    for it in items:
        text = ingest.read_item_text(it["id"]) or ""
        for chunk in _chunk(text):
            try:
                data = ai.chat_json(prompts.METHODS_SYS, prompts.METHODS_USER.format(
                    course=tree["name"], chapter="", text=chunk))
            except Exception as e:  # noqa: BLE001
                report.append(f"[方法] {it['name']}: AI 失败 {str(e)[:60]}")
                continue
            data = _norm_json(data, "methods")
            for m in data.get("methods", []):
                node = _match_or_create_point(tree, m.get("title", ""))
                if node is None:
                    continue
                node["methods"].append({
                    "title": m.get("title", ""),
                    "scenario": m.get("scenario", ""),
                    "steps": m.get("steps", []),
                    "note": m.get("note", ""),
                    "verified": False,          # 待验证
                    "source": it["name"],
                })
                n += 1
    models.save_tree(tree)
    report.append(f"[方法] 挂载 {n} 个方法卡（待验证）")
    return report


# ---------- 阶段 5: 个人画像 ----------
def personal_profile(tree, wrong_items):
    report = []
    err_map = {}
    for it in wrong_items:
        text = ingest.read_item_text(it["id"]) or ""
        for chunk in _chunk(text):
            try:
                data = ai.chat_json(prompts.WRONG_SYS, prompts.WRONG_USER.format(
                    course=tree["name"], text=chunk))
            except Exception as e:  # noqa: BLE001
                report.append(f"[画像] {it['name']}: AI 失败 {str(e)[:60]}")
                continue
            data = _norm_json(data, "errors")
            for e in data.get("errors", []):
                pt = _match_or_create_point(tree, e.get("point", ""))
                if pt is None:
                    continue
                main = e.get("main", "概念不清")
                pt["personal"]["error_count"] += 1
                pt["personal"]["error_types"][main] = pt["personal"]["error_types"].get(main, 0) + 1
                if e.get("detail") and not pt["personal"]["notes"]:
                    pt["personal"]["notes"] = e["detail"]
                err_map.setdefault(pt["path"], []).append(e.get("detail", ""))
    # 掌握度启发式: 无错 100，每错一次 -15，最低 20
    for node in models.walk(tree):
        ec = node["personal"]["error_count"]
        node["personal"]["mastery"] = max(20, 100 - ec * 15) if ec else 100
    models.save_tree(tree)
    report.append(f"[画像] 归因 {len(err_map)} 个知识点错题")
    return report


# ---------- 阶段 6: 融会输出（见 export / cards 模块） ----------
def fuse_report(tree):
    """汇总树的加工状态，供前端展示。"""
    points = [n for n in models.walk(tree) if n["kind"] == "point"]
    chapters = [n for n in models.walk(tree) if n["kind"] == "chapter"]
    return {
        "course": tree["name"],
        "chapters": len(chapters),
        "points": len(points),
        "has_content": sum(1 for p in points if p["content"]["concept"] or p["content"]["formulas"]),
        "has_exam": sum(1 for p in points if p["exam"]["frequency"] > 0),
        "has_methods": sum(1 for p in points if p["methods"]),
        "has_weak": sum(1 for p in points if p["personal"]["error_count"] > 0),
        "avg_mastery": round(sum(p["personal"]["mastery"] for p in points) / len(points), 1) if points else 0,
    }


def run_all(course, stage=None):
    """按需跑流水线：stage=None 跑全部。返回逐阶段报告。"""
    items = ingest.list_items(course)
    by_type = {t: [it for it in items if it["type"] == t] for t in ingest.TYPES}
    reports = []

    if stage in (None, "skeleton"):
        tree = models.load_tree(course) or models.empty_node("course", course)
        if not tree["children"]:
            tree, r = build_skeleton(course, by_type["textbook"], by_type["syllabus"])
            reports += r
        else:
            reports.append("[骨架] 已存在，跳过")

    tree = models.load_tree(course)
    if stage in (None, "content"):
        reports += fill_content(tree, by_type["ppt"] + by_type["textbook"] + by_type["other"])
    if stage in (None, "exam"):
        reports += exam_analysis(tree, by_type["exam"] + by_type["quiz"])
    if stage in (None, "methods"):
        reports += attach_methods(tree, by_type["template"])
    if stage in (None, "personal"):
        reports += personal_profile(tree, by_type["wrong"])
    if stage in (None, "fuse"):
        reports.append(f"[融合] {json.dumps(fuse_report(tree), ensure_ascii=False)}")
    return reports
