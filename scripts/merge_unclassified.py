# -*- coding: utf-8 -*-
"""未分类考点归并：按章节模糊匹配挂回对应章下的"补充考点"主题；噪音考点删除。
用法: python merge_unclassified.py <科目>
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import models

NOISE = ["南航试卷资源使用指南", "期末考试事宜", "考试安排", "成绩", "上课", "课堂", "通知", "PPT使用", "资料使用"]


def is_noise(name):
    return any(k in name for k in NOISE)


def main():
    course = sys.argv[1] if len(sys.argv) > 1 else "工程热力学"
    tree = models.load_tree(course)
    if tree is None:
        print("无树")
        return
    chapters = [n for n in models.walk(tree) if n["kind"] == "chapter"]
    # 收集所有未分类桶
    buckets = [n for n in models.walk(tree) if n["kind"] == "topic" and n["name"] == "未分类"]
    total = sum(len(b.get("children", [])) for b in buckets)
    moved, removed, kept = 0, 0, 0
    for b in buckets:
        for p in list(b.get("children", [])):
            name = p["name"]
            if is_noise(name):
                b["children"].remove(p)
                removed += 1
                print(f"  删除噪音: {name}")
                continue
            # 按章名模糊匹配
            best_ch, best_r = None, 0.0
            import difflib
            target = models._norm_name(name)
            for ch in chapters:
                cand = models._norm_name(ch["name"])
                r = difflib.SequenceMatcher(None, target, cand).ratio()
                # 双向包含
                if target in cand or cand in target:
                    best_ch, best_r = ch, 1.0
                    break
                if r > best_r:
                    best_r, best_ch = r, ch
            if best_ch and best_r >= 0.4:
                # 找/建"补充考点"topic
                tp = None
                for t in best_ch["children"]:
                    if t["kind"] == "topic" and t["name"] == "补充考点":
                        tp = t
                        break
                if tp is None:
                    tp = models.empty_node("topic", "补充考点", best_ch["path"])
                    best_ch["children"].append(tp)
                p["path"] = os.path.join(tp["path"], p["id"]) if p.get("id") else tp["path"]
                p["path"] = tp["path"] + "/" + (p.get("id") or name)
                tp["children"].append(p)
                b["children"].remove(p)
                moved += 1
                print(f"  归并 -> {best_ch['name']}: {name}")
            else:
                kept += 1
    models.save_tree(tree)
    pts = [n for n in models.walk(tree) if n["kind"] == "point"]
    unc = [n for n in models.walk(tree) if n["kind"] == "topic" and n["name"] == "未分类"]
    print(f"\n[{course}] 归并 {moved} | 删除噪音 {removed} | 留在未分类 {kept}")
    print(f"树: {len(tree['children'])}章 {len(pts)}考点 | 剩余未分类桶 {len(unc)}")


if __name__ == "__main__":
    main()
