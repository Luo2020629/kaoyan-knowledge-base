# -*- coding: utf-8 -*-
"""迁移旧资料学校字段 + 单测冲突消解。

材料力学旧资料按用户声明标记：课本/PPT/其他/模板/大纲 = 南航本科教学资料；
真题/模拟 = 未知（不臆断）。
树节点已有内容 source_school 一并标南航（内容即由南航课本提炼）。
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ingest, models, pipeline

COURSE = "材料力学"

# ---------- 1) 迁移 index.json 的 school 字段 ----------
idx = json.load(open(ingest.INDEX, encoding="utf-8"))
n = 0
for it in idx["items"]:
    if it["course"] != COURSE:
        continue
    school = "南航" if it["type"] in ("textbook", "ppt", "other", "template", "syllabus") else ""
    if it.get("school") != school:
        it["school"] = school
        n += 1
json.dump(idx, open(ingest.INDEX, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"index.json: 更新 {n} 条记录的 school 字段")

# ---------- 2) 迁移树节点 content.source_school ----------
tree = models.load_tree(COURSE)
if tree:
    m = 0
    for node in models.walk(tree):
        c = node.get("content", {})
        if c.get("concept") and not c.get("source_school"):
            c["source_school"] = "南航"
            m += 1
    models.save_tree(tree)
    print(f"知识树: 为 {m} 个有内容的考点标记 source_school=南航")

# ---------- 3) 单测冲突消解 ----------
from core.ingest import SCHOOL_RANK
print("\n学校优先级:", SCHOOL_RANK)


def t_case(name, cur_school, new_school, expect):
    from core.models import empty_node
    node = empty_node("point", name, "")
    node["content"]["concept"] = "旧内容" if cur_school else ""
    node["content"]["source_school"] = cur_school
    pipeline._merge_content(node, {"concept": "新内容"}, new_school)
    ok = (node["content"]["concept"] == expect)
    print(f"  {name}: cur={cur_school or '空'} new={new_school} -> "
          f"concept='{node['content']['concept'][:4]}' 冲突{len(node['content']['conflicts'])} {'✓' if ok else '✗'}")


t_case("北航覆盖南航", "南航", "北航", "新内容")     # 高优先级覆盖
t_case("南航不覆盖北航", "北航", "南航", "旧内容")   # 低优先级不覆盖
t_case("未知覆盖空", "", "", "新内容")              # 空直接填
t_case("南航覆盖未知", "", "南航", "新内容")        # 有学校覆盖无学校
print("DONE")
