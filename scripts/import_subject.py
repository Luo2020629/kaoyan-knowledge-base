# -*- coding: utf-8 -*-
"""科目批量入库：扫描 G:/<科目> 目录，启发式分类后入库。
用法: python import_subject.py <科目> [--max N]
规则: 章节/Ch/第X章->textbook(章节名入库)  答案/习题/作业->quiz  试卷/真题->exam
      大纲->syllabus  公式/结论/模板->template  .pptx->ppt  其余->other
      jpg/png 少量(<=10)走 OCR，大量跳过；超大 pdf 预检文本层，扫描件>40MB 跳过。
"""
import argparse
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ingest

OK_EXT = {".pdf", ".pptx", ".docx", ".txt", ".md"}
OCR_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SKIP_EXT = {".doc", ".ppt", ".rar", ".下载", ".xlsx", ".zip", ".html", ".css",
            ".wav", ".m4a", ".wmv", ".mp4", ".do"}


def classify(fn):
    low = fn.lower()
    if any(k in fn for k in ["试卷", "真题", "预测", "期末", "考题", "exam"]):
        return "exam"
    if any(k in fn for k in ["大纲", "考纲"]):
        return "syllabus"
    if any(k in fn for k in ["答案", "习题", "作业", "练习", "题库", "精练"]):
        return "quiz"
    if any(k in fn for k in ["公式", "积分表", "结论", "模板", "口诀"]):
        return "template"
    if re.search(r"(第[一二三四五六七八九十百0-9]+章|^ch\s?\d|^\d+章)", low):
        return "textbook"
    if any(k in fn for k in ["教材", "课本", "大学", "同济", "浙大", "上册", "下册"]):
        return "textbook"
    if low.endswith(".pptx"):
        return "ppt"
    return "other"


def clean_name(fn):
    """章节名规范化：'第一章　基本概念.pdf' -> '第一章 基本概念'"""
    name = os.path.splitext(fn)[0]
    name = re.sub(r"[\u3000]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    name = re.sub(r"[（(][^）)]*[)）]\d*$", "", name).strip()
    return name


def check_pdf(path):
    """预检 pdf：返回 (页数, 前3页文本字符数)。文本层 <30 字视为扫描件。"""
    try:
        import fitz
        doc = fitz.open(path)
        n = doc.page_count
        t = "".join(doc[i].get_text() for i in range(min(3, n)))
        doc.close()
        return n, len(t.strip())
    except Exception:
        return 0, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("subject")
    ap.add_argument("--max", type=int, default=28, help="最多入库文件数")
    ap.add_argument("--school", default="南航")
    ap.add_argument("--no-ocr", action="store_true", help="跳过所有图片（OCR 慢且对手写/拍照基本无效）")
    args = ap.parse_args()

    base = os.path.join("G:/", args.subject)
    if not os.path.isdir(base):
        print("目录不存在:", base)
        return

    rows = []
    for dp, _, fns in os.walk(base):
        for fn in fns:
            full = os.path.join(dp, fn)
            rows.append((full, fn))
    rows.sort(key=lambda r: r[1])

    picked, skipped, blocked = [], [], []
    for full, fn in rows:
        ext = os.path.splitext(fn)[1].lower()
        if ext in SKIP_EXT:
            blocked.append(fn)
            continue
        if ext not in OK_EXT and ext not in OCR_EXT:
            continue
        size = os.path.getsize(full)
        if ext == ".pdf" and size > 40 * 1024 * 1024:
            blocked.append(fn + " (>40MB 课本暂跳过)")
            continue
        if ext == ".pdf":
            n, textlen = check_pdf(full)
            if n == 0:
                blocked.append(fn + " (无法打开)")
                continue
            if textlen < 30:
                # 扫描件：整本 OCR 极慢且质量差，>1MB 一律跳过（OCR 通道仅保留小图）
                if size > 1024 * 1024:
                    blocked.append(f"{fn} (扫描件 {size//1048576}MB，OCR 过慢跳过)")
                    continue
        picked.append((full, fn))

    # OCR 图片：默认全部跳过（--no-ocr 显式），<=3 张时保留
    ocrs = [r for r in picked if os.path.splitext(r[1])[1].lower() in OCR_EXT]
    if args.no_ocr or len(ocrs) > 3:
        if ocrs:
            picked = [r for r in picked if r not in ocrs]
            skipped.append(f"图片 {len(ocrs)} 张跳过 OCR（rapidocr 对手写/拍照基本无效）")
    if len(picked) > args.max:
        extra = picked[args.max:]
        skipped.append(f"超上限，跳过 {len(extra)} 份: " + "、".join(fn for _, fn in extra[:8]))
        picked = picked[:args.max]

    print(f"== {args.subject}: 将入库 {len(picked)} 份 | 跳过 {len(skipped)} | 阻塞 {len(blocked)}")
    if blocked:
        print("阻塞(不入库):", "、".join(blocked[:10]) + (f" 等{len(blocked)}项" if len(blocked) > 10 else ""))

    done = {"ok": 0, "dup": 0, "err": 0}
    for full, fn in picked:
        dtype = classify(fn)
        try:
            item, status = ingest.ingest_file(full, args.subject, dtype,
                                              dest_name=clean_name(fn), school=args.school)
            tag = {"ok": "入库", "duplicate": "重复"}.get(status, status)
            if status == "ok":
                done["ok"] += 1
                print(f"  [{dtype:9s}] {fn[:46]:46s} {item.get('chars',0):>6}字 {item.get('method','')}")
            else:
                done["dup"] += 1
                print(f"  [{dtype:9s}] {fn[:46]:46s} -> {tag}")
        except Exception as e:
            done["err"] += 1
            print(f"  [ERR] {fn[:46]:46s} {str(e)[:60]}")
    if skipped:
        print("跳过说明:", skipped)
    print(f"== 完成: 入库 {done['ok']} | 重复 {done['dup']} | 失败 {done['err']}")


if __name__ == "__main__":
    main()
