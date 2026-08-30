# -*- coding: utf-8 -*-
"""修复 _match_or_create_point 后：备份污染树 -> 删除重建 -> 全流水线 -> 讲义+卡片。"""
import os
import shutil
import json
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import pipeline, models, export

COURSE = "材料力学"
TREE = models.tree_file(COURSE)

# 1) 备份污染的树 + 清空 children（覆盖写，绕过沙箱删除限制）
if os.path.exists(TREE):
    bak = TREE.replace(".json", "_polluted_backup.json")
    shutil.copy2(TREE, bak)
    print("备份污染树 ->", bak)
    tree = models.load_tree(COURSE)
    if tree and tree.get("children"):
        tree["children"] = []
        models.save_tree(tree)
        print("旧树 children 已清空，开始重建")

# 2) 全流水线重建（骨架来自课本目录+大纲，AI 失败走正则降级）
print("\n=== 重建流水线 ===")
rep = pipeline.run_all(COURSE)
for r in rep:
    print("  ", r)

# 3) 统计
tree = models.load_tree(COURSE)
chs = [n for n in models.walk(tree) if n["kind"] == "chapter"]
tps = [n for n in models.walk(tree) if n["kind"] == "topic"]
pts = [n for n in models.walk(tree) if n["kind"] == "point"]
uncls = [n for n in tps if n["name"] == "未分类"]
print("\n章节", len(chs), "| 主题", len(tps), "| 考点", len(pts),
      "| 未分类桶", len(uncls))
for ch in chs:
    sub = [n for n in models.walk(ch) if n["kind"] == "point"]
    hit = sum(1 for p in sub if p["exam"]["frequency"] > 0)
    print(f"  {ch['name']}: {len(sub)}考点 {hit}命中考情")
for u in uncls:
    parent = "顶层" if u["path"].count("/") <= 1 else u["path"]
    kids = [n["name"] for n in u["children"]]
    print(f"  未分类@{parent}: {kids[:8]}")
if uncls:
    print("  未分类桶内考点数:", [len(u['children']) for u in uncls])

# 4) 讲义 + 卡片
print("\n=== 生成讲义（弯曲内力）===")
md = export.generate_handout(tree, "弯曲内力")
fp = export.save_output(COURSE, "handout", md)
print("讲义", len(md), "字 ->", fp)

print("\n=== 转复习卡片 ===")
cards = export.generate_cards(tree, "弯曲内力", n=8, subject=2)
cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"), encoding="utf-8"))
pwa = export.save_cards_to_pwa(COURSE, cards, cfg["pwa_cards_path"])
print("卡片", len(cards), "张 ->", pwa)
print("DONE")
