# -*- coding: utf-8 -*-
"""材料力学：批量导入剩余章节材料 + OCR 手写拍照 + 重跑流水线 + 讲义卡片。"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ingest, pipeline, models, export

COURSE = "材料力学"
BASE = r"G:\材料力学"

FILES = [
    # 章节 PDF -> textbook
    ("01_绪论.pdf", "textbook", "绪论"),
    ("02_拉伸压缩与剪切(01-03new).pdf", "textbook", "拉伸压缩与剪切"),
    ("03_扭转01.pdf", "textbook", "扭转"),
    ("06_弯曲变形.pdf", "textbook", "弯曲变形"),
    ("07_应力应变分析强度理论(01-03).pdf", "textbook", "应力应变分析强度理论"),
    ("08_组合变形(01-03).pdf", "textbook", "组合变形"),
    ("09_压杆稳定.pdf", "textbook", "压杆稳定"),
    ("10_动载荷.pdf", "textbook", "动载荷"),
    ("12_弯曲的几个补充问题new.pdf", "textbook", "弯曲补充问题"),
    ("13_能量方法(01-03).pdf", "textbook", "能量方法"),
    ("14_超静定结构.pdf", "textbook", "超静定结构"),
    # 特别篇 -> template
    ("06_弯曲变形_摩尔积分和图乘法特别篇.pdf", "template", "摩尔积分图乘法"),
    # 真题 -> exam
    ("材料力学20.pdf", "exam", "材料力学2020真题"),
    ("材料力学21补.pdf", "exam", "材料力学2021补考真题"),
    # 手写拍照 -> OCR -> other
    ("IMG_20210319_120252.jpg", "other", "手写拍照1"),
    ("IMG_20210326_102036.jpg", "other", "手写拍照2"),
    ("IMG_20210326_103156.jpg", "other", "手写拍照3"),
    # txt
    ("期末考试事宜.txt", "other", "期末考试事宜"),
]

print("=== 批量入库 ===")
for fn, t, name in FILES:
    p = os.path.join(BASE, fn)
    try:
        it, st = ingest.ingest_file(p, COURSE, t, dest_name=name)
        print(f"  {name}[{t}]: {st} | {it['chars']}字 | {it['method']}")
    except Exception as e:  # noqa: BLE001
        print(f"  {name}[{t}]: 失败 {str(e)[:80]}")

print("\n=== 重跑流水线 ===")
rep = pipeline.run_all(COURSE)
for r in rep:
    print("  ", r)

tree = models.load_tree(COURSE)
pts = [n for n in models.walk(tree) if n["kind"] == "point"]
print("\n章节", len(tree["children"]), "| 考点", len(pts),
      "| 有内容", sum(1 for p in pts if p["content"]["concept"] or p["content"]["formulas"]),
      "| 考情命中", sum(1 for p in pts if p["exam"]["frequency"] > 0))

print("\n=== 生成讲义（弯曲内力）===")
md = export.generate_handout(tree, "弯曲内力")
fp = export.save_output(COURSE, "handout", md)
print("讲义", len(md), "字 ->", fp)

print("\n=== 转复习卡片 ===")
cards = export.generate_cards(tree, "弯曲内力", n=8, subject=2)
cfg = json.load(open(os.path.join(os.path.dirname(__file__), "config.json"), encoding="utf-8"))
pwa = export.save_cards_to_pwa(COURSE, cards, cfg["pwa_cards_path"])
print("卡片", len(cards), "张 ->", pwa)
print("DONE")
