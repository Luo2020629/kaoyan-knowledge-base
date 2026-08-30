# -*- coding: utf-8 -*-
"""全科目按章生成复习卡片并同步 PWA。
subject 映射: 0英语 1政治 2数学 3专业课；逐章生成 n 张，全量替换 *_cards.json。
"""
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import export, models

SUBJECT_MAP = {
    "高等数学": 2, "高数": 2, "线性代数": 2, "概率论与数理统计": 2,
    "政治教材": 1,
    "材料力学": 3, "工程热力学": 3, "航空发动机原理": 3, "工程流体力学": 3,
}

t0 = time.time()
for course, subj in SUBJECT_MAP.items():
    tree = models.load_tree(course)
    if tree is None or not tree.get("children"):
        print(f"[{course}] 无树，跳过", flush=True)
        continue
    chapters = [n for n in models.walk(tree) if n["kind"] == "chapter"]
    if not chapters:
        print(f"[{course}] 无章节，跳过", flush=True)
        continue
    n = 6 if len(chapters) >= 4 else 10  # 章少的科目每章多出几张
    all_cards = []
    for ch in chapters:
        try:
            cards = export.generate_cards(tree, ch["name"], n=n, subject=subj)
            all_cards.extend(cards)
            print(f"  [{course}] {ch['name']}: +{len(cards)}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  [{course}] {ch['name']}: 失败 {str(e)[:80]}", flush=True)
    if all_cards:
        fp = export.save_cards_to_pwa(course, all_cards)
        print(f"[{course}] 共 {len(all_cards)} 张 -> {fp}", flush=True)
    else:
        print(f"[{course}] 一张未生成，保留原文件", flush=True)

print(f"== 卡片同步完成，总耗时 {time.time()-t0:.0f}s ==", flush=True)
