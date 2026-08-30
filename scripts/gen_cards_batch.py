# -*- coding: utf-8 -*-
"""逐章生成卡片（每章子进程防崩溃），累积后整体保存到 PWA。
用法: python gen_cards_batch.py <科目> <subject_id>
"""
import json
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import models

CHILD = r"""
import sys, os, json
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.getcwd())
from core import export, models
course, chapter, subj = sys.argv[1], sys.argv[2], int(sys.argv[3])
t = models.load_tree(course)
try:
    cards = export.generate_cards(t, chapter, n=6, subject=subj)
    print(json.dumps(cards, ensure_ascii=False))
except Exception as e:
    print('__FAIL__' + str(e)[:80])
"""


def main():
    course = sys.argv[1]
    subj = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    t = models.load_tree(course)
    if t is None:
        print("无树")
        return
    chapters = [n["name"] for n in models.walk(t) if n["kind"] == "chapter"]
    print(f"{course}: {len(chapters)} 章")
    all_cards = []
    for ch in chapters:
        r = subprocess.run([sys.executable, "-c", CHILD, course, ch, str(subj)],
                           capture_output=True, text=True, encoding="utf-8", timeout=300)
        out = (r.stdout or "").strip().splitlines()
        if out and not out[-1].startswith("__FAIL__"):
            try:
                cards = json.loads(out[-1])
                all_cards.extend(cards)
                print(f"  {ch[:20]}: +{len(cards)}", flush=True)
            except Exception:
                print(f"  {ch[:20]}: 解析失败 rc={r.returncode}", flush=True)
        else:
            print(f"  {ch[:20]}: 失败 {out[-1] if out else r.returncode}", flush=True)
    from core import export
    export.save_cards_to_pwa(course, all_cards)
    print(f"{course}: 共 {len(all_cards)} 张卡片已同步 PWA", flush=True)


if __name__ == "__main__":
    main()
