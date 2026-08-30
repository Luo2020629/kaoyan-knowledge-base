# -*- coding: utf-8 -*-
"""AI 一次性把未分类考点归并到最相关章节。
用法: python ai_classify_unclassified.py <科目>
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import models, ai, prompts

SYS = "你是考研资料整理助手。给定章节列表和待分类考点列表，把每个考点归入最相关的章节。返回严格 JSON：{\"assign\": {\"考点名\": \"章节名\"}}。无法归入任何章节的考点不要出现在结果里。"


def main():
    course = sys.argv[1] if len(sys.argv) > 1 else "工程热力学"
    tree = models.load_tree(course)
    if tree is None:
        print("无树")
        return
    chapters = [n for n in models.walk(tree) if n["kind"] == "chapter"]
    ch_names = [c["name"] for c in chapters]
    buckets = [n for n in models.walk(tree) if n["kind"] == "topic" and n["name"] == "未分类"]
    pts = []
    for b in buckets:
        pts.extend(b.get("children", []))
    if not pts:
        print("无未分类考点")
        return
    names = [p["name"] for p in pts]
    user = f"章节列表：{'、'.join(ch_names)}\n\n待分类考点：\n" + "\n".join(f"- {n}" for n in names)
    try:
        data = ai.chat_json(SYS, user)
    except Exception as e:
        print(f"AI 分类失败: {str(e)[:100]}")
        return
    assign = data.get("assign", {}) if isinstance(data, dict) else {}
    if not assign:
        print("AI 未返回分类")
        return
    # 章节名索引
    ch_by_name = {c["name"]: c for c in chapters}
    moved, skipped = 0, 0
    for p in pts:
        target_ch = assign.get(p["name"])
        if not target_ch:
            skipped += 1
            continue
        # 模糊匹配章节名
        best = None
        import difflib
        tgt = models._norm_name(target_ch)
        for c in chapters:
            if models._norm_name(c["name"]) == tgt:
                best = c
                break
        if best is None:
            cand = models._norm_name(target_ch)
            best = max(chapters, key=lambda c: difflib.SequenceMatcher(None, models._norm_name(c["name"]), cand).ratio())
        # 挂到该章"补充考点"topic
        tp = None
        for t in best["children"]:
            if t["kind"] == "topic" and t["name"] == "补充考点":
                tp = t
                break
        if tp is None:
            tp = models.empty_node("topic", "补充考点", best["path"])
            best["children"].append(tp)
        # 从原桶移除
        for b in buckets:
            if p in b["children"]:
                b["children"].remove(p)
                break
        p["path"] = tp["path"] + "/" + (p.get("id") or p["name"])
        tp["children"].append(p)
        moved += 1
        print(f"  {p['name']} -> {best['name']}")
    models.save_tree(tree)
    pts2 = [n for n in models.walk(tree) if n["kind"] == "point"]
    unc2 = [n for n in models.walk(tree) if n["kind"] == "topic" and n["name"] == "未分类"]
    print(f"\n[{course}] AI 归并 {moved} | 未分类保留 {skipped}")
    print(f"树: {len(tree['children'])}章 {len(pts2)}考点 | 剩余未分类桶 {len(unc2)} 内 {sum(len(b.get('children',[])) for b in unc2)}考点")


if __name__ == "__main__":
    main()
