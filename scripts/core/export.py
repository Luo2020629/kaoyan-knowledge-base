# -*- coding: utf-8 -*-
"""输出模块：讲义/总结生成（Markdown，KaTeX 公式）+ 复习卡片导出（PWA 兼容 JSON）。"""
import json
import os
import random
import re

from . import ai, diagrams, ingest, models, prompts

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "outputs")


def _chapter_context(tree, chapter_name):
    """收集某章的全部素材：考纲/考情/薄弱点/内容/方法，用于生成讲义。"""
    ch = None
    for c in tree["children"]:
        if chapter_name and chapter_name in c["name"]:
            ch = c
            break
    if ch is None and tree["children"]:
        ch = tree["children"][0]
    outline_parts, exam_parts, weak_parts, content_parts = [], [], [], []
    for tp in ch["children"]:
        for pt in tp["children"]:
            if pt["outline"]["level"]:
                outline_parts.append(f"{pt['name']}（{pt['outline']['level']}）")
            ex = pt["exam"]
            if ex["frequency"] > 0:
                exam_parts.append(f"{pt['name']}: 考过{ex['frequency']}次 {ex['years']} {ex['types']}")
            if pt["personal"]["error_count"] > 0:
                weak_parts.append(f"{pt['name']}: 错{pt['personal']['error_count']}次, 错因{pt['personal']['error_types']}, {pt['personal']['notes']}")
            if pt["content"]["concept"]:
                ss = pt["content"].get("source_school") or ""
                tag = f"（口径:{ss}）" if ss else ""
                content_parts.append(f"### {pt['name']}{tag}\n{pt['content']['concept']}")
                for cf in pt["content"].get("conflicts", []):
                    content_parts.append(
                        f"- ⚠️口径冲突 {cf.get('from','?')}→{cf.get('to','?')}: "
                        f"{str(cf.get('old',''))[:60]} → {str(cf.get('new',''))[:60]}{cf.get('note','')}")
            for f in pt["content"]["formulas"]:
                content_parts.append(f"- 公式: {f}")
            for ex_ in pt["content"]["examples"]:
                content_parts.append(f"- 例题: {ex_}")
            for m in pt["methods"]:
                v = "已验证" if m.get("verified") else "待验证"
                content_parts.append(f"- 方法[{v}]: {m['title']} —— {m.get('scenario','')} {'; '.join(m.get('steps',[]))}")
    return {
        "chapter": ch["name"],
        "outline": "；".join(outline_parts) or "无",
        "exam": "；".join(exam_parts) or "无统计",
        "weak": "；".join(weak_parts) or "无",
        "text": "\n".join(content_parts) or "本章暂无内容素材",
    }


def _insert_diagrams(md):
    """后处理：扫描标题与正文，命中示意图库的考点即插入 data-URI 插图（每图仅插一次）。"""
    out = []
    seen = set()
    for line in md.split("\n"):
        out.append(line)
        m = re.match(r"^(#{2,4})\s+(.+)", line)
        if m:
            hits = diagrams.match_diagrams(m.group(2).strip())
        else:
            hits = diagrams.match_diagrams(line.strip())
        for svg, cap in hits:
            if cap in seen:
                continue
            seen.add(cap)
            out.append(f"\n![{cap}]({diagrams.svg_data_uri(svg)})\n")
    return "\n".join(out)


def _school_notice(tree, chapter_name):
    """检测本章素材的学校口径，返回概览区甄别提示（无则空串）。
    统考科目（数学/政治/英语）全国统一命题，无学校口径甄别需求——仅中性说明素材来源。"""
    from .ingest import is_national_exam
    ch = None
    for c in tree["children"]:
        if chapter_name and chapter_name in c["name"]:
            ch = c
            break
    if ch is None and tree["children"]:
        ch = tree["children"][0]
    schools = {}
    for tp in ch["children"]:
        for pt in tp["children"]:
            ss = pt["content"].get("source_school") or ""
            if ss:
                schools[ss] = schools.get(ss, 0) + 1
    if not schools:
        return ""
    parts = "、".join(f"{k}×{v}" for k, v in sorted(schools.items()))
    if is_national_exam(tree["name"]):
        return (f"\n> 📌 **素材来源**：本章内容整理自 {parts} 的教材/讲义。"
                f"该科目为**全国统考**（教育部统一命题），素材学校差异仅代表教材版本差异，"
                f"复习以全国统一考试大纲及权威教材为准。\n")
    return (f"\n> ⚠️ **口径甄别**：本章素材来源：{parts}。"
            f"本科教学资料（南航）与考研目标院校（北航）表述如有出入，**以北航为准**；"
            f"讲义正文对差异处已作提示。\n")


def generate_handout(tree, chapter_name=""):
    """生成四段式讲义，返回 Markdown 文本（含自动插图与口径甄别提示）。"""
    ctx = _chapter_context(tree, chapter_name)
    text = ai.chat(
        prompts.HANDOUT_SYS,
        prompts.HANDOUT_USER.format(
            course=tree["name"],
            chapter=ctx["chapter"],
            outline=ctx["outline"],
            exam=ctx["exam"],
            weak=ctx["weak"],
            text=ctx["text"][:16000],
        ),
        temperature=0.35,
    )
    md = f"# {tree['name']} · {ctx['chapter']} 讲义\n\n> 由讲义工作台 AI 生成\n\n" + text
    notice = _school_notice(tree, ctx["chapter"])
    if notice:
        md = md.replace("## 本章概览", "## 本章概览" + notice, 1)
    return _insert_diagrams(md)


def generate_summary(tree, chapter_name=""):
    ctx = _chapter_context(tree, chapter_name)
    text = ai.chat(
        prompts.SUMMARY_SYS,
        prompts.SUMMARY_USER.format(
            course=tree["name"],
            chapter=ctx["chapter"],
            text=ctx["text"][:12000],
        ),
        temperature=0.3,
    )
    return f"# {tree['name']} · {ctx['chapter']} 速览总结\n\n" + text


def save_output(course, kind, markdown):
    """kind: handout | summary，返回文件路径。"""
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = random.randrange(1000, 9999)
    fp = os.path.join(OUT_DIR, f"{course}_{kind}_{stamp}.md")
    with open(fp, "w", encoding="utf-8") as f:
        f.write(markdown)
    return fp


def list_outputs(course=None):
    out = []
    if os.path.isdir(OUT_DIR):
        for fn in os.listdir(OUT_DIR):
            if fn.endswith(".md"):
                out.append(os.path.join(OUT_DIR, fn))
    out.sort(reverse=True)
    return out


# ---------- 复习卡片导出（PWA 兼容） ----------
def _clean_formula(s):
    """Unicode 化公式：去 LaTeX 残留。"""
    s = s.replace("$", "").replace("\\(", "").replace("\\)", "").replace("\\[", "").replace("\\]", "")
    for k, v in {"\\times": "×", "\\cdot": "·", "\\Delta": "Δ", "\\pi": "π", "\\eta": "η",
                 "\\rho": "ρ", "\\alpha": "α", "\\beta": "β", "\\infty": "∞",
                 "\\approx": "≈", "\\le": "≤", "\\ge": "≥", "\\sqrt": "√", "\\int": "∫",
                 "\\sum": "Σ", "\\partial": "∂"}.items():
        s = s.replace(k, v)
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = re.sub(r"[{}\\]", "", s)
    return s.strip()


def generate_cards(tree, chapter_name="", n=8, subject=0):
    """按章节生成复习卡片，返回 PWA 兼容的卡片列表（subject 由调用方映射）。"""
    ctx = _chapter_context(tree, chapter_name)
    try:
        data = ai.chat_json(
            prompts.CARD_SYS,
            prompts.CARD_USER.format(
                course=tree["name"],
                chapter=ctx["chapter"],
                text=(ctx["text"] + "\n我的易错点: " + ctx["weak"])[:12000],
                n=n,
            ),
            temperature=0.4,
        )
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"卡片生成失败: {e}") from e
    if isinstance(data, dict):
        data = data.get("cards", [])
    cards = []
    for c in data:
        cards.append({
            "id": "%08x" % random.getrandbits(32),
            "subject": subject,
            "tags": f"{tree['name']},{ctx['chapter']},{c.get('type', '概念')}",
            "front": _clean_formula(str(c.get("front", ""))),
            "back": _clean_formula(str(c.get("back", ""))),
            "due": 0, "interval": 0, "ease": 2.5, "reps": 0, "lapses": 0,
        })
    return cards


def save_cards_to_pwa(course, cards, pwa_dir=None):
    """写入 kaoyan-pwa 的 <course>_cards.json（{"cards":[...]}）。
    卡片由树全量再生成，整体替换，避免重跑时重复堆积。pwa_dir 缺省从 config 读。
    """
    if pwa_dir is None:
        cfg_fp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
        try:
            with open(cfg_fp, encoding="utf-8") as f:
                pwa_dir = json.load(f).get("pwa_cards_path", "G:\\kaoyan-pwa")
        except Exception:  # noqa: BLE001
            pwa_dir = "G:\\kaoyan-pwa"
    fp = os.path.join(pwa_dir, f"{course}_cards.json")
    data = {"cards": cards}
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return fp
