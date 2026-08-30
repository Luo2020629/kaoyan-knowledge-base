# -*- coding: utf-8 -*-
"""按北航2027大纲程序化重建骨架树。
解析大纲"考试范围及内容"的编号章节 -> 生成 chapter/topic/point 节点，
outline.level 按 掌握>理解>了解 标注。替代旧树（备份后重建）。
用法: python rebuild_skeleton_buaa.py <科目>
"""
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import models, ingest

# 科目 -> 大纲文件名
SYLLABUS = {
    "工程热力学": "北航2027大纲-工程热力学",
    "材料力学": "北航2027大纲-材料力学",
}


def _norm_name(s):
    return re.sub(r"\s+", " ", s).strip().strip("；;，,。 ")


def _join_wrapped_lines(lines):
    """拼接断词换行：考点内容行内被 PDF 换行拆开的词（'绝热过\\n程'）重新相连。
    章节标题行（N、章名）单独成行；考点内容按分号/句号判断是否续行。"""
    out = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if re.match(r"^(\d{1,2})\s*[、.．]", ln) or ln.startswith("二、") or ln.startswith("一、"):
            out.append(ln)
            continue
        if out and not out[-1].endswith(("；", ";", "。", "：", ":")):
            # 上一行是纯章节标题（编号+名字、无内容）时不拼接；否则续行
            m = re.match(r"^(\d{1,2})\s*[、.．]\s*(.+)$", out[-1])
            is_pure_title = bool(m) and "：" not in m.group(2) and ":" not in m.group(2)
            if not is_pure_title:
                out[-1] += ln
                continue
        out.append(ln)
    return out


def parse_syllabus(text):
    """解析大纲文本，返回 [(章名, [考点...]), ...]。
    匹配 "N、章名" 后的考点行（分号分隔）。遇到"二、基本要求"停止。"""
    chapters = []
    lines = _join_wrapped_lines(text.splitlines())
    cur = None
    for ln in lines:
        # 到达"基本要求"部分则停止（只取考试范围及内容）
        if ln.startswith("二、") and "基本要求" in ln:
            break
        m = re.match(r"^(\d{1,2})\s*[、.．]\s*(.+)$", ln)
        if m:
            cur = {"name": _norm_name(m.group(2).split("：")[0].split(":")[0]), "points": []}
            chapters.append(cur)
            # 章名可能自带考点（如 材料力学 "1、绪论：了解材料力学的任务..."）
            rest = m.group(2)
            if "：" in rest or ":" in rest:
                desc = rest.split("：", 1)[1] if "：" in rest else rest.split(":", 1)[1]
                cur["points"].extend(_split_points(desc))
            continue
        if cur is not None:
            cur["points"].extend(_split_points(ln))
    # 去重（按考点文本）
    for ch in chapters:
        seen, out = set(), []
        for p in ch["points"]:
            if p and p not in seen:
                seen.add(p)
                out.append(p)
        ch["points"] = out
    return chapters


def _split_points(desc):
    """按分号/句号切考点。逗号不拆（避免拆坏"掌握…欧拉公式"这类带动词长考点）。"""
    desc = _norm_name(desc)
    if not desc:
        return []
    # 只按分号、句号切；逗号是并列名词，不拆
    parts = [p for p in re.split(r"[；;。]", desc) if _norm_name(p)]
    # 段落首行的动词前缀剥离（如"掌握""了解"后的整段内容拆分为若干考点）
    out = []
    for p in parts:
        out.append(p)
    return out


def _level(name):
    """按动词标注考纲等级：掌握/会用/求解=掌握；理解=理解；了解=了解。"""
    if any(k in name for k in ["了解"]):
        return "了解"
    if any(k in name for k in ["理解"]):
        return "理解"
    return "掌握"


def build_tree(course):
    # 读大纲
    items = [it for it in ingest.list_items(course) if it["type"] == "syllabus"
             and it["name"] == SYLLABUS[course]]
    if not items:
        print(f"!! {course} 找不到大纲: {SYLLABUS[course]}")
        return None
    text = ingest.read_item_text(items[0]["id"]) or ""
    chapters = parse_syllabus(text)
    print(f"解析出 {len(chapters)} 章")
    for ch in chapters[:3]:
        print(f"  {ch['name']}: {len(ch['points'])} 考点")

    # 备份旧树
    tf = models.tree_file(course)
    if os.path.exists(tf):
        bak = tf.replace("_tree.json", "_tree_南航旧骨架.json")
        shutil.copy2(tf, bak)
        print(f"备份旧树 -> {os.path.basename(bak)}")

    # 建新树
    tree = models.empty_node("course", course)
    tree["structure"]["source"] = "北航2027大纲(804能源动力综合)"
    for ch in chapters:
        ch_node = models.empty_node("chapter", ch["name"], tree["path"])
        ch_node["structure"]["source"] = "北航2027大纲"
        tp_node = models.empty_node("topic", "大纲考点", ch_node["path"])
        for pt_name in ch["points"]:
            pt_node = models.empty_node("point", pt_name, tp_node["path"])
            pt_node["outline"]["level"] = _level(pt_name)
            tp_node["children"].append(pt_node)
        ch_node["children"].append(tp_node)
        tree["children"].append(ch_node)
    models.save_tree(tree)
    models.touch_meta(course)
    return tree


def main():
    if len(sys.argv) < 2:
        print("用法: python rebuild_skeleton_buaa.py <科目>")
        return
    course = sys.argv[1]
    tree = build_tree(course)
    if tree:
        pts = [n for n in models.walk(tree) if n["kind"] == "point"]
        print(f"[{course}] 新骨架: {len(tree['children'])}章 {len(pts)}考点 已保存")


if __name__ == "__main__":
    main()
