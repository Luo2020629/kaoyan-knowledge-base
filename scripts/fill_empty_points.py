# -*- coding: utf-8 -*-
"""定点补空内容考点：对树中 concept 为空的考点，用 AI 从课程语料提炼内容。
用法: python fill_empty_points.py <科目>
"""
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import models, ingest, ai, prompts


def main():
    course = sys.argv[1] if len(sys.argv) > 1 else "工程热力学"
    tree = models.load_tree(course)
    if tree is None:
        print("无树")
        return
    pts = [n for n in models.walk(tree) if n["kind"] == "point" and not n["content"]["concept"].strip()]
    if not pts:
        print("无空内容考点")
        return
    # 课程语料（全部资料文本拼接到前 6 万字）
    items = ingest.list_items(course)
    corpus = ""
    for it in items:
        corpus += (ingest.read_item_text(it["id"]) or "") + "\n"
        if len(corpus) > 60000:
            break
    print(f"{course}: {len(pts)} 个空考点，语料 {len(corpus)} 字", flush=True)
    ok = 0
    for i, p in enumerate(pts):
        name = p["name"]
        ch_name = p["path"].split("/")[1] if len(p["path"].split("/")) > 1 else ""
        try:
            data = ai.chat_json(
                prompts.CONTENT_FILL_SYS,
                prompts.CONTENT_FILL_USER.format(
                    course=course, chapter=ch_name, school="其他", candidates=name,
                    text=f"请围绕考点「{name}」讲解概念、要点与公式。背景资料：\n" + corpus[:30000]),
            )
            d2 = data if isinstance(data, dict) else {}
            concept = ""
            for pt in d2.get("points", []):
                if isinstance(pt, dict) and pt.get("name") and (name in pt["name"] or pt["name"] in name):
                    concept = pt.get("concept", "")
                    break
            if not concept and d2.get("points"):
                concept = d2["points"][0].get("concept", "") if isinstance(d2["points"][0], dict) else ""
            if concept:
                p["content"]["concept"] = concept
                p["content"]["source_school"] = "其他"
                ok += 1
                print(f"  [{i+1}/{len(pts)}] 补: {name[:30]} ({len(concept)}字)", flush=True)
            else:
                print(f"  [{i+1}/{len(pts)}] {name[:30]}: AI 未返回内容", flush=True)
        except Exception as e:
            print(f"  [{i+1}/{len(pts)}] {name[:30]}: 失败 {str(e)[:60]}", flush=True)
    models.save_tree(tree)
    pts2 = [n for n in models.walk(tree) if n["kind"] == "point" and not n["content"]["concept"].strip()]
    print(f"补完: 成功 {ok}/{len(pts)}，剩余空 {len(pts2)}", flush=True)


if __name__ == "__main__":
    main()
