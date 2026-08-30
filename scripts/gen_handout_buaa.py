# -*- coding: utf-8 -*-
"""按北航2027大纲逐章生成整本讲义（合并全部章节），并渲染 HTML。
用法: python gen_handout_buaa.py <科目>
"""
import glob
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import export, models
import render_handout


def main():
    course = sys.argv[1] if len(sys.argv) > 1 else "材料力学"
    tree = models.load_tree(course)
    if tree is None:
        print("无树")
        return
    chapters = [n for n in models.walk(tree) if n["kind"] == "chapter"]
    print(f"{course}: {len(chapters)} 章，逐章生成讲义...")
    t0 = time.time()
    parts = [f"# {course} 讲义（按北航2027大纲整理）\n",
             f"> 依据：北航《能源动力综合（804）》2027 硕士初试大纲 | 素材：南航本科资料（口径以北航为准）\n",
             f"> 共 {len(chapters)} 章，生成时间 {time.strftime('%Y-%m-%d %H:%M')}\n"]
    ok = 0
    for i, ch in enumerate(chapters):
        name = ch["name"]
        try:
            md = export.generate_handout(tree, name)
            parts.append(f"\n\n---\n\n{md}")
            ok += 1
            print(f"  [{i+1}/{len(chapters)}] {name}: {len(md)}字", flush=True)
        except Exception as e:
            parts.append(f"\n\n---\n\n## {name}\n\n> 本章讲义生成失败：{str(e)[:80]}")
            print(f"  [{i+1}/{len(chapters)}] {name}: 失败 {str(e)[:60]}", flush=True)
    full = "\n".join(parts)
    fp = os.path.join("data", "outputs", f"{course}_讲义_北航大纲整本.md")
    with open(fp, "w", encoding="utf-8") as f:
        f.write(full)
    print(f"整本讲义: {len(full)}字 -> {fp} | 成功 {ok}/{len(chapters)} 章 | 耗时 {time.time()-t0:.0f}s")

    # 渲染 HTML（用整本 md 自定义渲染）
    html = (
        "<!doctype html><html lang=zh-CN><head><meta charset=utf-8>"
        '<link rel=stylesheet href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">'
        '<script src="https://cdn.jsdelivr.net/npm/marked@12/marked.min.js"></script>'
        '<script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>'
        '<script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>'
        "<style>body{max-width:900px;margin:28px auto;padding:0 24px;font-family:"
        "'Microsoft YaHei',sans-serif;line-height:1.85;color:#1c2733}"
        "h1{font-size:22px;border-bottom:2px solid #185FA5;padding-bottom:8px}"
        "h2{font-size:18px;color:#185FA5;margin-top:28px;border-left:4px solid #185FA5;padding-left:10px}"
        "h3{font-size:15px}blockquote{color:#6b7686;border-left:3px solid #ccc;padding-left:12px;margin:10px 0}"
        "table{border-collapse:collapse;margin:10px 0}td,th{border:1px solid #ddd;padding:6px 12px}"
        "code{background:#f4f5f7;padding:2px 6px;border-radius:4px}"
        "img{max-width:100%}hr{border:none;border-top:1px dashed #bbb;margin:28px 0}</style></head>"
        '<body><div id=c></div><script>'
        "const md=" + json.dumps(full) + ";"
        "document.getElementById('c').innerHTML=marked.parse(md);"
        "renderMathInElement(document.body,{delimiters:["
        "{left:'$$',right:'$$',display:true},"
        "{left:'$',right:'$',display:false}],throwOnError:false});"
        "</script></body></html>"
    )
    out_html = os.path.join("data", "outputs", f"{course}_讲义_北航大纲整本.html")
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print("HTML:", out_html)


if __name__ == "__main__":
    main()
