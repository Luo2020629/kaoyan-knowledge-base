# -*- coding: utf-8 -*-
"""分段内容填充：每批 3 份资料一个子进程，避免单进程 AI 调用过多被杀。
用法: python batch_fill_content.py <科目> [--batch 3] [--start 0]
"""
import argparse
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ingest

BATCH_CODE = r"""
import os, sys, time
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.getcwd())
from core import ingest, pipeline, models
course, start, end = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
items = ingest.list_items(course)
by_type = {t: [it for it in items if it["type"] == t] for t in ingest.TYPES}
pool = by_type["ppt"] + by_type["textbook"] + by_type["other"]
sel = pool[start:end]
tree = models.load_tree(course)
cands = pipeline._candidate_names(tree)
t0 = time.time()
for it in sel:
    text = ingest.read_item_text(it["id"]) or ""
    for chunk in pipeline._chunk(text):
        try:
            data = pipeline.ai.chat_json(
                pipeline.prompts.CONTENT_FILL_SYS,
                pipeline.prompts.CONTENT_FILL_USER.format(
                    course=course, chapter=it["name"], school=it.get("school", "") or "未知",
                    candidates=cands, text=chunk))
        except Exception as e:
            print(f"  [{it['name']}] chunk AI失败 {str(e)[:50]}", flush=True)
            continue
        data = pipeline._norm_json(data, "points")
        for p in data.get("points", []):
            node = pipeline._match_or_create_point(tree, p.get("name", ""))
            if node is None:
                continue
            pipeline._merge_content(node, p, it.get("school", "") or "未知")
    print(f"  [{it['name']}] done {round(time.time()-t0,1)}s", flush=True)
models.save_tree(tree)
print(f"batch {start}-{end} DONE", flush=True)
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course")
    ap.add_argument("--batch", type=int, default=3)
    ap.add_argument("--start", type=int, default=0)
    args = ap.parse_args()

    items = ingest.list_items(args.course)
    by_type = {t: [it for it in items if it["type"] == t] for t in ingest.TYPES}
    pool = by_type["ppt"] + by_type["textbook"] + by_type["other"]
    names = [it["name"] for it in pool]
    print(f"{args.course}: 资料池 {len(pool)} 份")
    for i in range(0, len(pool), args.batch):
        if i < args.start:
            continue
        end = min(i + args.batch, len(pool))
        print(f"== 批次 [{i}:{end}] {'、'.join(names[i:end])}", flush=True)
        r = subprocess.run([sys.executable, "-c", BATCH_CODE, args.course, str(i), str(end)])
        if r.returncode != 0:
            print(f"!! 批次 {i}:{end} 进程被杀，重试单份...", flush=True)
            # 逐份重试
            for j in range(i, end):
                r2 = subprocess.run([sys.executable, "-c", BATCH_CODE, args.course, str(j), str(j + 1)])
                print(f"   单份 {names[j]} rc={r2.returncode}", flush=True)
    print("== 全部批次完成 ==", flush=True)


if __name__ == "__main__":
    main()
