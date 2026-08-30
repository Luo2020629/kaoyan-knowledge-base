# -*- coding: utf-8 -*-
"""并行稳健 OCR：每页一个子进程（防单进程累积崩溃），3 路并行加速。
用法: python ocr_scanned_parallel.py <pdf路径> <输出txt>
"""
import concurrent.futures
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

MAX_SIDE = 1600
WORKERS = 3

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
print(f"page {idx+1} ok {len(res) if res else 0}行")
"""


def ocr_page(args):
    src, idx, tmp, max_side = args
    r = subprocess.run([sys.executable, "-c", CHILD, src, str(idx), tmp, str(max_side)],
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    if r.returncode == 0 and os.path.exists(tmp):
        return open(tmp, encoding="utf-8").read(), idx
    return "", idx


def main():
    src = sys.argv[1]
    prefix = sys.argv[2]
    import fitz
    doc = fitz.open(src)
    total = doc.page_count
    doc.close()
    print(f"共 {total} 页，{WORKERS} 路并行，每页独立子进程（最长边<={MAX_SIDE}px）", flush=True)
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = {ex.submit(ocr_page, (src, i, f"{prefix}_p{i}.txt", MAX_SIDE)): i for i in range(total)}
        done = 0
        for fut in concurrent.futures.as_completed(futures):
            text, idx = fut.result()
            if text:
                results[idx] = text
                done += 1
            if done % 20 == 0:
                print(f"  已完成 {done}/{total} 页", flush=True)
    # 按页码合并
    parts = [results.get(i, f"===== 第{i+1}页 =====\n(OCR失败)") for i in range(total)]
    with open(f"{prefix}.txt", "w", encoding="utf-8") as f:
        f.write("\n\n".join(parts))
    ok = sum(1 for i in range(total) if i in results)
    print(f"DONE: {prefix}.txt 合并完成，成功 {ok}/{total} 页", flush=True)


if __name__ == "__main__":
    main()
