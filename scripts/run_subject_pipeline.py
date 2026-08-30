# -*- coding: utf-8 -*-
"""科目流水线：建树+全阶段 -> 讲义/总结/卡片。
用法: python run_subject_pipeline.py <科目> [--handout 章名] [--stage content]
"""
import argparse
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ai, export, models, pipeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course")
    ap.add_argument("--handout", default="", help="讲义章节名（空=整本）")
    ap.add_argument("--stage", default=None, help="只跑指定阶段")
    args = ap.parse_args()

    t0 = time.time()
    print(f"== [{args.course}] 流水线开始: AI 后端 =",
          "云端" if (ai.status().get("cloud") or {}).get("ok") else "本地/降级")
    reports = pipeline.run_all(args.course, stage=args.stage)
    for r in reports:
        print("  ", r)

    tree = models.load_tree(args.course)
    if tree is None or not tree["children"]:
        print("!! 树为空，无法输出")
        return
    points = [n for n in models.walk(tree) if n["kind"] == "point"]
    topics = [n for n in models.walk(tree) if n["kind"] == "topic"]
    fuse = pipeline.fuse_report(tree)
    print(f"== [{args.course}] 树: {fuse['chapters']}章 {len(topics)}主题 {fuse['points']}考点 | "
          f"内容{fuse['has_content']} 考情{fuse['has_exam']} 方法{fuse['has_methods']} 薄弱{fuse['has_weak']} | "
          f"平均掌握度{fuse['avg_mastery']}%")

    # 讲义
    try:
        md = export.generate_handout(tree, args.handout)
        fp = export.save_output(args.course, "handout", md)
        imgs = md.count("data:image/svg")
        print(f"  讲义: {len(md)}字 插图{imgs}张 -> {os.path.basename(fp)}")
    except Exception as e:
        print(f"  讲义失败: {str(e)[:100]}")

    # 速览总结
    try:
        sm = export.generate_summary(tree)
        fp2 = export.save_output(args.course, "summary", sm)
        print(f"  总结: {len(sm)}字 -> {os.path.basename(fp2)}")
    except Exception as e:
        print(f"  总结失败: {str(e)[:100]}")

    # 卡片同步 PWA
    try:
        cards = export.generate_cards(tree)
        export.save_cards_to_pwa(args.course, cards)
        print(f"  卡片: {len(cards)}张 -> kaoyan-pwa/{args.course}_cards.json")
    except Exception as e:
        print(f"  卡片失败: {str(e)[:100]}")

    print(f"== [{args.course}] 完成，耗时 {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
