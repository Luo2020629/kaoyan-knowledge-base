# -*- coding: utf-8 -*-
"""把最新讲义 md 渲染成带 KaTeX 公式的 HTML 预览页。"""
import glob
import json
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "outputs")


def build(course):
    mds = sorted(glob.glob(os.path.join(OUT, f"{course}_handout_*.md")),
                 key=os.path.getmtime)
    if not mds:
        print("找不到", course, "讲义")
        return
    md = open(mds[-1], encoding="utf-8").read()
    html = (
        "<!doctype html><html lang=zh-CN><head><meta charset=utf-8>"
        '<link rel=stylesheet href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">'
        '<script src="https://cdn.jsdelivr.net/npm/marked@12/marked.min.js"></script>'
        '<script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>'
        '<script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>'
        "<style>body{max-width:840px;margin:28px auto;padding:0 24px;font-family:"
        "'Microsoft YaHei',sans-serif;line-height:1.85;color:#1c2733}"
        "h1{font-size:22px;border-bottom:2px solid #185FA5;padding-bottom:8px}"
        "h2{font-size:17px;color:#185FA5;margin-top:24px;border-left:4px solid #185FA5;padding-left:10px}"
        "h3{font-size:15px}blockquote{color:#6b7686;border-left:3px solid #ccc;padding-left:12px;margin:10px 0}"
        "table{border-collapse:collapse;margin:10px 0}td,th{border:1px solid #ddd;padding:6px 12px}"
        "code{background:#f4f5f7;padding:2px 6px;border-radius:4px}</style></head>"
        '<body><div id=c></div><script>'
        "const md=" + json.dumps(md) + ";"
        "document.getElementById('c').innerHTML=marked.parse(md);"
        "renderMathInElement(document.body,{delimiters:["
        "{left:'$$',right:'$$',display:true},"
        "{left:'$',right:'$',display:false}],throwOnError:false});"
        "</script></body></html>"
    )
    out = os.path.join(OUT, f"{course}_讲义预览.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("HTML:", os.path.abspath(out), "| 讲义", len(md), "字")


if __name__ == "__main__":
    import sys
    build(sys.argv[1] if len(sys.argv) > 1 else "材料力学")
