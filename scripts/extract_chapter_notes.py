# -*- coding: utf-8 -*-
"""按 material-organizer 流程提炼教材 OCR 章节要点。
分块调用 AI 提炼核心概念/公式/结论，输出结构化 Markdown。
用法: python extract_chapter_notes.py <章节txt> <章节名> <输出md>
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ai, prompts

SYS = """你是流体力学教材精读助手。给定教材章节 OCR 文本，提炼结构化学习笔记，要求：
1. 只提炼原文明确的内容，不编造；OCR 识别不清处标注「[识别不清]」
2. 输出格式（严格 Markdown）：
   ## 核心概念
   （分条列出本节关键概念，每条含定义）
   ## 重要公式
   （列出公式 + 变量含义 + 适用条件）
   ## 关键结论
   （分条列出本节主要结论/规律）
   ## 典型例题
   （如有例题则概括题型与解法要点）
   ## 易错提醒
   （根据原文内容提醒常见误区）
3. 用中文，公式用 LaTeX（$...$ 或 $$...$$）
"""


def main():
    src, title, out = sys.argv[1], sys.argv[2], sys.argv[3]
    txt = open(src, encoding="utf-8").read()
    print(f"{title}: {len(txt)} 字，分块提炼...", flush=True)
    # 分 3 块
    n = len(txt)
    chunk_size = max(n // 3, 5000)
    parts = [txt[i:i + chunk_size] for i in range(0, n, chunk_size)]
    notes = []
    for i, chunk in enumerate(parts):
        try:
            data = ai.chat(SYS, f"教材章节《{title}》（第{i+1}/{len(parts)}部分）：\n{chunk}")
            notes.append(data)
            print(f"  块{i+1}: {len(data)} 字", flush=True)
        except Exception as e:
            print(f"  块{i+1}: 失败 {str(e)[:60]}", flush=True)
            notes.append(f"（第{i+1}部分提炼失败）")
    full = f"# {title} · 结构化学习笔记\n\n> 来源：《流体动力学》（张堃元 金志光 编著，南航飞行器动力工程专业教材）OCR 识别\n\n" + \
           "\n\n---\n\n".join(notes)
    with open(out, "w", encoding="utf-8") as f:
        f.write(full)
    print(f"已保存: {out} ({len(full)} 字)", flush=True)


if __name__ == "__main__":
    main()
