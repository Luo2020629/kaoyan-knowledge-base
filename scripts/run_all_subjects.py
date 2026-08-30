# -*- coding: utf-8 -*-
"""任务15驱动 v3（断点续跑版）。
- 全流水线: 航空发动机原理(骨架已有补阶段)、线性代数、概率论与数理统计、高数、政治教材、高等数学(补阶段)
- 补输出: 工程热力学、材料力学
- 收尾: 全科目渲染 HTML 预览
"""
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
PY = sys.executable
NEW = ["航空发动机原理", "线性代数", "概率论与数理统计", "高数", "政治教材", "高等数学"]
EXIST = ["工程热力学", "材料力学"]
ALL = NEW + EXIST


def ts():
    return time.strftime("%H:%M:%S")


t_all = time.time()
for s in NEW:
    t0 = time.time()
    print(f"\n[{ts()}] ===== [{s}] 全流水线 START =====", flush=True)
    r = subprocess.run([PY, "run_subject_pipeline.py", s])
    print(f"[{ts()}] ===== [{s}] DONE rc={r.returncode} 耗时{time.time()-t0:.0f}s =====", flush=True)

for s in EXIST:
    t0 = time.time()
    print(f"\n[{ts()}] ===== [{s}] 补输出 START =====", flush=True)
    code = f"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.getcwd())
from core import export, models
tree = models.load_tree('{s}')
if tree is None:
    print('!! 无树'); raise SystemExit(1)
try:
    md = export.generate_handout(tree, '')
    fp = export.save_output('{s}', 'handout', md)
    print(f'  讲义: {{len(md)}}字 插图{{md.count("data:image/svg")}}张 -> {{os.path.basename(fp)}}')
except Exception as e:
    print(f'  讲义失败: {{str(e)[:100]}}')
try:
    sm = export.generate_summary(tree)
    fp2 = export.save_output('{s}', 'summary', sm)
    print(f'  总结: {{len(sm)}}字 -> {{os.path.basename(fp2)}}')
except Exception as e:
    print(f'  总结失败: {{str(e)[:100]}}')
try:
    cards = export.generate_cards(tree)
    export.save_cards_to_pwa('{s}', cards)
    print(f'  卡片: {{len(cards)}}张 -> kaoyan-pwa/{s}_cards.json')
except Exception as e:
    print(f'  卡片失败: {{str(e)[:100]}}')
"""
    r = subprocess.run([PY, "-c", code])
    print(f"[{ts()}] ===== [{s}] DONE rc={r.returncode} 耗时{time.time()-t0:.0f}s =====", flush=True)

print(f"\n[{ts()}] == 渲染 HTML 预览 ==", flush=True)
try:
    import render_handout
    for s in ALL:
        try:
            render_handout.build(s)
        except Exception as e:
            print(f"  {s} HTML 失败: {str(e)[:80]}")
except Exception as e:
    print("HTML 渲染整体失败:", str(e)[:100])

print(f"\n[{ts()}] == 全部完成，总耗时 {time.time()-t_all:.0f}s ==", flush=True)
