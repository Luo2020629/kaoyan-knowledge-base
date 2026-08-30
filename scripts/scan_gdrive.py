# -*- coding: utf-8 -*-
"""扫描 G 盘各科目目录，输出可加工/阻塞文件清单与统计。"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

SUBJECTS = [
    "概率论与数理统计", "高等数学", "高数", "工程流体力学",
    "工程热力学", "航空发动机原理", "线性代数", "政治教材",
]

OK_EXT = {".pdf", ".pptx", ".docx", ".txt", ".md"}
OCR_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
BLOCK_EXT = {".doc", ".ppt", ".rar", ".下载", ".xlsx", ".PDF", ".PPT", ".DOC"}


def scan(root):
    rows = []
    for dirpath, dirnames, filenames in os.walk(root):
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            ext = os.path.splitext(fn)[1].lower()
            size = os.path.getsize(full)
            rows.append((dirpath, fn, ext, size))
    return rows


total = {"ok": 0, "ocr": 0, "block": 0, "other": 0}
for sub in SUBJECTS:
    base = os.path.join("G:/", sub)
    if not os.path.isdir(base):
        print(f"## {sub}: 目录不存在")
        continue
    rows = scan(base)
    ok = [r for r in rows if r[2] in OK_EXT]
    ocr = [r for r in rows if r[2] in OCR_EXT]
    block = [r for r in rows if r[2] in BLOCK_EXT or r[2] == ".doc" or r[2] == ".ppt"]
    other = [r for r in rows if r not in ok and r not in ocr and r not in block]
    total["ok"] += len(ok); total["ocr"] += len(ocr); total["block"] += len(block); total["other"] += len(other)

    print(f"\n## {sub}  共 {len(rows)} 文件")
    print(f"  ✅可解析 {len(ok)}: " + ", ".join(f"{r[2][1:]}×{sum(1 for x in ok if x[2]==r[2])}" for r in {x[2]: x for x in ok}.values()))
    print(f"  🖼️ OCR 图片 {len(ocr)}: " + ", ".join(f"{r[2][1:]}×{sum(1 for x in ocr if x[2]==r[2])}" for r in {x[2]: x for x in ocr}.values()))
    if block:
        from collections import Counter
        c = Counter(r[2] for r in block)
        print(f"  ⛔阻塞 {len(block)}: " + ", ".join(f"{k}×{v}" for k, v in c.items()))
    if other:
        from collections import Counter
        c = Counter(r[2] for r in other)
        print(f"  ❓其他 {len(other)}: " + ", ".join(f"{k}×{v}" for k, v in c.items()))
    # 可解析文件按子目录列出前若干
    print("  可解析文件示例:")
    for r in ok[:12]:
        rel = os.path.relpath(r[0], base)
        mb = r[3] / 1024 / 1024
        print(f"    [{rel}] {r[1]}  ({mb:.1f}MB)")

print(f"\n==== 总计: 可解析 {total['ok']} | OCR {total['ocr']} | 阻塞 {total['block']} | 其他 {total['other']} ====")
