# -*- coding: utf-8 -*-
"""稳健 OCR 大扫描件：渲染时限制最大边 <=1600px（自动降 dpi），避免大图 OOM 被杀。
用法: python ocr_scanned_safe.py <pdf路径> <输出txt> [每批页数=15]
"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

MAX_SIDE = 1600  # 最大边像素，控制单页像素面积 < 260 万

CHILD = r"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import fitz
from rapidocr_onnxruntime import RapidOCR
src, start, end, out, max_side = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], int(sys.argv[5])
ocr = RapidOCR()
doc = fitz.open(src)
parts = []
for i in range(start, min(end, doc.page_count)):
    page = doc[i]
    rect = page.rect
    # 自适应 dpi：让最长边 <= max_side
    longest = max(rect.width, rect.height)
    dpi = min(200, int(max_side / longest * 72))
    if dpi < 60:
        dpi = 60
    pix = page.get_pixmap(dpi=dpi)
    res, _ = ocr(pix.tobytes("png"))
    if res:
        parts.append(f"===== 第{i+1}页 =====\n" + "\n".join(l[1] for l in res))
doc.close()
with open(out, "w", encoding="utf-8") as f:
    f.write("\n\n".join(parts))
print(f"batch {start}-{end}: {len(parts)}页")
"""


def main():
    src = sys.argv[1]
    prefix = sys.argv[2]
    batch = int(sys.argv[3]) if len(sys.argv) > 3 else 15
    import fitz
    doc = fitz.open(src)
    total = doc.page_count
    doc.close()
    print(f"共 {total} 页，每批 {batch} 页（自适应 dpi，最长边<={MAX_SIDE}px）", flush=True)
    parts = []
    for start in range(0, total, batch):
        end = min(start + batch, total)
        tmp = f"{prefix}_part{start}.txt"
        r = subprocess.run([sys.executable, "-c", CHILD, src, str(start), str(end), tmp, str(MAX_SIDE)],
                           capture_output=True, text=True, encoding="utf-8", timeout=900)
        if r.returncode == 0 and os.path.exists(tmp):
            parts.append(open(tmp, encoding="utf-8").read())
            try:
                os.remove(tmp)
            except Exception:
                pass  # 沙箱可能拦截删除，保留为缓存
            print(f"  批 {start}-{end} OK", flush=True)
        else:
            print(f"  批 {start}-{end} 失败 rc={r.returncode}，逐页重试", flush=True)
            for i in range(start, end):
                tmp1 = f"{prefix}_p{i}.txt"
                r1 = subprocess.run([sys.executable, "-c", CHILD, src, str(i), str(i + 1), tmp1, str(MAX_SIDE)],
                                    capture_output=True, text=True, encoding="utf-8", timeout=300)
                if r1.returncode == 0 and os.path.exists(tmp1):
                    parts.append(open(tmp1, encoding="utf-8").read())
                    try:
                        os.remove(tmp1)
                    except Exception:
                        pass
                else:
                    print(f"    页{i+1} 失败", flush=True)
    with open(f"{prefix}.txt", "w", encoding="utf-8") as f:
        f.write("\n\n".join(parts))
    print(f"DONE: {prefix}.txt 合并完成，总 {len(parts)} 页", flush=True)


if __name__ == "__main__":
    main()
