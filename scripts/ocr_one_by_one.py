# -*- coding: utf-8 -*-
"""单路串行 OCR（每页独立子进程，防累积崩溃/资源耗尽）。
支持断点续跑：已生成的 p{i}.txt 自动跳过。
用法: python ocr_one_by_one.py <pdf路径> <输出txt>
"""
import glob
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

MAX_SIDE = 1600

CHILD = r"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import fitz
from rapidocr_onnxruntime import RapidOCR
src, idx, out, max_side = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
ocr = RapidOCR()
doc = fitz.open(src)
page = doc[idx]
rect = page.rect
longest = max(rect.width, rect.height)
dpi = min(200, int(max_side / longest * 72))
if dpi < 60:
    dpi = 60
pix = page.get_pixmap(dpi=dpi)
res, _ = ocr(pix.tobytes("png"))
doc.close()
if res:
    with open(out, "w", encoding="utf-8") as f:
        f.write("===== 第{}页 =====\n".format(idx + 1) + "\n".join(l[1] for l in res))
print(f"page {idx+1} ok {len(res) if res else 0}")
"""


def main():
    src = sys.argv[1]
    prefix = sys.argv[2]
    import fitz
    doc = fitz.open(src)
    total = doc.page_count
    doc.close()
    # 断点：统计已完成
    done_set = set()
    for f in glob.glob(f"{prefix}_p*.txt"):
        m = re.match(rf"{re.escape(prefix)}_p(\d+)\.txt", f)
        if m:
            done_set.add(int(m.group(1)))
    print(f"共 {total} 页，已存在 {len(done_set)} 页，开始串行处理...", flush=True)
    t0 = time.time()
    for i in range(total):
        if i in done_set:
            continue
        tmp = f"{prefix}_p{i}.txt"
        try:
            r = subprocess.run([sys.executable, "-c", CHILD, src, str(i), tmp, str(MAX_SIDE)],
                               capture_output=True, text=True, encoding="utf-8", timeout=240)
        except subprocess.TimeoutExpired:
            print(f"  页{i+1}: 超时，跳过", flush=True)
            continue
        if r.returncode != 0 or not os.path.exists(tmp):
            print(f"  页{i+1}: 失败 rc={r.returncode}，重试1次", flush=True)
            try:
                r = subprocess.run([sys.executable, "-c", CHILD, src, str(i), tmp, str(MAX_SIDE)],
                                   capture_output=True, text=True, encoding="utf-8", timeout=240)
            except Exception:
                pass
            if r.returncode != 0 or not os.path.exists(tmp):
                print(f"  页{i+1}: 重试仍失败", flush=True)
                continue
        if (i + 1) % 10 == 0:
            print(f"  {i+1}/{total} 页，耗时 {round(time.time()-t0,1)}s", flush=True)
    # 合并
    parts = []
    for i in range(total):
        f = f"{prefix}_p{i}.txt"
        if os.path.exists(f):
            parts.append(open(f, encoding="utf-8").read())
        else:
            parts.append(f"===== 第{i+1}页 =====\n(OCR失败)")
    with open(f"{prefix}.txt", "w", encoding="utf-8") as f:
        f.write("\n\n".join(parts))
    ok = sum(1 for i in range(total) if os.path.exists(f"{prefix}_p{i}.txt"))
    print(f"DONE: {prefix}.txt 合并完成，成功 {ok}/{total} 页，耗时 {round(time.time()-t0,1)}s", flush=True)


if __name__ == "__main__":
    main()
