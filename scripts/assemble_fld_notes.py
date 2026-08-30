# -*- coding: utf-8 -*-
"""组装工程流体力学结构化笔记（MD + HTML）。"""
import html
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OUT = "data/outputs/工程流体力学_结构化笔记.md"


def read(fp):
    return open(fp, encoding="utf-8").read()


def main():
    ch1 = read("data/outputs/工程流体力学_第1章笔记.md")
    ch2 = read("data/outputs/工程流体力学_第2章笔记.md")
    imgs = read("data/ocr_fld_imgs.txt")

    # 全书目录（来自 OCR 目录页）
    toc = """## 全书章节结构（第1章已有完整笔记，后续章节 OCR 完成后续补）

| 章节 | 内容 | 笔记状态 |
|------|------|---------|
| 第1章 流体的物理性质 | 流体力学特征、连续介质、压缩性、黏性、静压强、压强测量 | ✅ 已整理 |
| 第2章 流体运动学基本概念 | 运动描述方法、速度场、加速度、流线流管、连续性方程 | 🟡 前半已整理 |
| 第3章 流体动力学基本方程 | 欧拉方程、N-S方程、伯努利方程 | ⏳ OCR 中 |
| 第4章 相似原理 | 相似现象、相似准则数 | ⏳ 待 OCR |
| 第5章 湍流基础与不可压管流损失 | 流态判别、水头损失、圆管流速分布 | ⏳ 待 OCR |
| 第6章 边界层理论基础 | 边界层概念、分离、控制 | ⏳ 待 OCR |
| 第7章 气体动力学基本概念 | 微弱扰动、声速、马赫数 | ⏳ 待 OCR |
| 第8章 膨胀波、压缩波和激波 | 超声速流动、激波 | ⏳ 待 OCR |
| 第9章 一维定常可压缩管流 | 变截面管流、壅塞 | ⏳ 待 OCR |
| 第10章 二维定常超声速流 | 特征线法 | ⏳ 待 OCR |
| 第11章 气体动力学的某些工程应用 | 工程案例 | ⏳ 待 OCR |
"""

    # 习题部分整理
    ex = f"""## 第1章课后典型习题（来自笔记图片 OCR）

### 习题1-5 同心圆筒黏性转矩
两个同心圆筒套在一起，长 300mm，内简直径 200mm，外筒直径 210mm，两筒间充满相对密度 0.90、运动黏度 ν=0.260×10⁻³ m²/s 的液体，内筒以角速度 ω=10 rad/s 转动。求转动所需转矩。
> 考点：牛顿内摩擦定律 τ=μ·du/dy 在环形间隙中的应用，转矩 M = τ·A·r。

### 习题1-6 平行平板间隙流动
动力黏度 μ=0.048 Pa·s 的流体通过两平行平板间隙，间隙宽 δ=4mm，速度分布 u = c·y(δ−y)，最大流速 Umax=4 m/s。求最大流速位置和平板壁面切应力。
> 考点：速度梯度求切应力 τ = μ·du/dy，最大流速在间隙中线处。

### 习题1-7 矩形闸门静水压力
矩形闸门 AB 宽 1m，左侧为油（深 h₁=2m）+ 水（深 h₂=4m），油重度 7.84 kN/m³，右侧为大气，闸门倾角 α=60°。求闸门所受压力大小和作用点位置。
> 考点：分层面（油+水）静水压强分布、压力体计算、压力中心。

### 习题1-8~1-11 其他静水压力/泄流
- 1-8/1-9：水下闸门/1/4圆弧状闸门静水压力（涉及曲面压力体、压力中心）
- 1-10：汞+水多液体静压（密度 ρ=10³ kg/m³，汞 ρ=13.6×10³ kg/m³，U 形管差压）
- 1-11：盛水容器底部开圆孔（H=20cm，d=5cm），求泄流相关量
> 考点：液体静压强分布 p=ρgh、连通器原理、曲面总压力、孔口出流。

### 另有一道气体压缩题
空气体积压缩至 5×10⁵ Pa，求空气容积——考点：等温/绝热压缩的 pV 关系（pV=const 或 pVᵏ=const）。
"""

    full = f"""# 工程流体力学 · 结构化笔记

> 📖 教材：《流体动力学》（张堃元 金志光 编著）· 南航飞行器动力工程专业系列教材
> 🛠 生成方式：100 页扫描件 OCR 识别 + AI 结构化提炼（material-organizer 工作流）
> 📅 生成时间：2026-08-25 | 当前覆盖：第1章完整 + 第2章前半（OCR 持续进行中）

---

{toc}

---

{ch1}

---

{ch2}

---

{ex}

---

> ⚠️ **说明**：本笔记基于 OCR 识别文本提炼，公式与数据均来自原文；OCR 识别不清晰处以「[识别不清]」标注。第2章后半及第3-11章待 OCR 完成后追加。

---

## 🔑 关键词索引

| 关键词 | 所在章节 |
|--------|---------|
| 连续介质 | 第1章 |
| 压缩性/体积弹性模数 | 第1章 |
| 黏性/牛顿内摩擦定律 | 第1章 |
| 动力黏度/运动黏度 | 第1章 |
| 流体静压强/压力体 | 第1章 + 习题 |
| 速度梯度/切应力 | 第1章 + 习题1-5/1-6 |
| 流线/流管/连续性 | 第2章 |
| 静水压力/闸门 | 习题1-7~1-10 |
"""
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(full)
    print(f"MD 已保存: {OUT} ({len(full)} 字)")

    # HTML 版
    def md2html(md):
        import subprocess
        return md

    body = html.escape(full)
    # 简单 MD 渲染（标题/表格/公式保持）
    lines = full.split("\n")
    html_lines = []
    for ln in lines:
        if ln.startswith("# "):
            html_lines.append(f"<h1>{ln[2:]}</h1>")
        elif ln.startswith("## "):
            html_lines.append(f"<h2>{ln[3:]}</h2>")
        elif ln.startswith("### "):
            html_lines.append(f"<h3>{ln[4:]}</h3>")
        elif ln.startswith("> "):
            html_lines.append(f"<blockquote>{ln[2:]}</blockquote>")
        elif ln.startswith("|"):
            html_lines.append(ln)
        elif ln.startswith("- "):
            html_lines.append(f"<li>{ln[2:]}</li>")
        elif ln.strip() == "":
            html_lines.append("")
        else:
            html_lines.append(f"<p>{ln}</p>")
    html_body = "\n".join(html_lines)
    html_body = re.sub(r"(<li>[\s\S]*?</li>)(?!\s*<li>)", lambda m: "<ul>" + m.group(1) + "</ul>", html_body)
    html_body = re.sub(r"(\|[^\n]+\|\n\|[-| :]+\|\n((?:\|[^\n]+\|\n)+))",
                       lambda m: "<table>" + "".join(
                           "<tr>" + "".join(f"<td>{c.strip()}</td>" for c in row.strip("|").split("|")) + "</tr>"
                           for row in m.group(0).strip().split("\n") if not re.match(r"^[\s|:\-]+$", row)) + "</table>",
                       html_body)
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>工程流体力学 · 结构化笔记</title>
<style>
body{{max-width:880px;margin:28px auto;padding:0 24px;font-family:'Microsoft YaHei',sans-serif;line-height:1.9;color:#1c2733;background:#fff}}
h1{{font-size:24px;border-bottom:3px solid #0b5cd6;padding-bottom:10px;color:#0b3d7a}}
h2{{font-size:19px;color:#0b5cd6;margin-top:30px;border-left:5px solid #0b5cd6;padding-left:12px}}
h3{{font-size:16px;color:#333}}
blockquote{{background:#f0f6ff;border-left:4px solid #8fc1ff;padding:8px 14px;margin:10px 0;color:#46627f;border-radius:0 6px 6px 0}}
table{{border-collapse:collapse;margin:12px 0;width:100%}}
td,th{{border:1px solid #d8e0ea;padding:7px 10px;font-size:13px}}
tr:nth-child(even){{background:#f7fafd}}
li{{margin:4px 0}}
p{{margin:8px 0}}
</style></head><body>
{html_body}
</body></html>"""
    html_out = OUT.replace(".md", ".html")
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"HTML 已保存: {html_out}")


if __name__ == "__main__":
    main()
