# -*- coding: utf-8 -*-
"""把 library 下的中小 txt 按类型合并为合集（大文件单独归档，不合并）。
输出：data/archive/collections/<类型>合集.txt
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

LIB = "data/library"
OUT_DIR = "data/archive/collections"
BIG_THRESHOLD = 100 * 1024      # 100KB 以上单独归档
TYPE_ZH = {
    "textbook": "教材",
    "other": "其他资料",
    "quiz": "习题练习",
    "template": "解题模板",
    "exam": "考研真题",
    "syllabus": "考研大纲",
    "ppt": "课程PPT",
}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    # 收集：{类型: [(科目, 文件名, 路径, 大小)]}
    buckets = {}
    big_files = []
    for subj in sorted(os.listdir(LIB)):
        subj_dir = os.path.join(LIB, subj)
        if not os.path.isdir(subj_dir):
            continue
        for dtype in sorted(os.listdir(subj_dir)):
            d = os.path.join(subj_dir, dtype)
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                if not fn.endswith(".txt"):
                    continue
                fp = os.path.join(d, fn)
                size = os.path.getsize(fp)
                if size >= BIG_THRESHOLD:
                    big_files.append((subj, dtype, fp, size))
                else:
                    buckets.setdefault(dtype, []).append((subj, fn, fp, size))
    # 写合集
    manifest = []
    for dtype, items in sorted(buckets.items()):
        zh = TYPE_ZH.get(dtype, dtype)
        out = os.path.join(OUT_DIR, f"{zh}合集.txt")
        parts = [f"===== 资料合集：{zh}（共 {len(items)} 份）=====\n"]
        by_subj = {}
        for subj, fn, fp, size in items:
            by_subj.setdefault(subj, []).append((fn, fp))
        for subj in sorted(by_subj):
            parts.append(f"\n{'='*20}【{subj}】{'='*20}")
            for fn, fp in by_subj[subj]:
                text = open(fp, encoding="utf-8", errors="ignore").read()
                parts.append(f"\n----- 来源：{fn} -----\n{text}")
        content = "\n".join(parts)
        with open(out, "w", encoding="utf-8") as f:
            f.write(content)
        manifest.append((zh, out, len(items), len(content) / 1024))
    print("合集生成：")
    for zh, out, n, kb in manifest:
        print(f"  {zh}合集: {n} 份, {kb:.0f}KB -> {out}")
    print(f"\n单独归档的大文件（>=100KB）：{len(big_files)} 个")
    for subj, dtype, fp, size in sorted(big_files, key=lambda x: -x[3]):
        print(f"  [{subj}/{dtype}] {os.path.basename(fp)} ({size/1024:.0f}KB)")
    # 输出上传清单供后续脚本用
    with open("data/archive/_upload_list.txt", "w", encoding="utf-8") as f:
        for zh, out, n, kb in manifest:
            f.write(os.path.abspath(out) + "\n")
        for subj, dtype, fp, size in big_files:
            f.write(os.path.abspath(fp) + "\n")


if __name__ == "__main__":
    main()
