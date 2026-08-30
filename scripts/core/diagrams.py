# -*- coding: utf-8 -*-
"""讲义示意图库：程序化生成工科 SVG 示意图（梁简图/剪力图弯矩图/微分关系/应力单元体/莫尔圆）。

设计原则：
- 纯手写 SVG（无 matplotlib 依赖），线条深灰(#333)、坐标轴浅灰(#999)、
  填充浅蓝(#e8f1fb)、标注 12px 中文字体。
- 每张图一个函数，返回完整 <svg> 字符串；match_diagrams(keyword) 按关键词返回 [(svg, caption)]。
- 图片以 data URI 内联进 Markdown（标准 ![]() 语法，KaTeX/HTML 渲染均可用）。
"""
import base64

# 基础配色（适配浅色主题）
INK = "#1f2937"        # 主线条/文字
AXIS = "#9ca3af"       # 坐标轴/辅助线
FILL = "#e8f1fb"       # 图形填充
FILL2 = "#fde8e8"      # 强调填充（红系）
RED = "#dc2626"        # 强调色
ACC = "#2563eb"        # 蓝色标注


def svg_data_uri(svg):
    """SVG -> Markdown 可用的 data URI。"""
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _wrap(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" font-family="SimHei, Microsoft YaHei, sans-serif">'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>'
            f'{body}</svg>')


# ---------- 1. 梁的三种静定形式 ----------
def beam_types():
    """简支梁 / 外伸梁 / 悬臂梁 三种静定梁简图。"""
    w, h = 640, 250

    def beam(y, x0, x1, supports):
        """画一根梁 + 支座符号。supports: [(x, 'pin'|'roller'|'fixed'|'free')]"""
        body = f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{INK}" stroke-width="3"/>'
        for x, kind in supports:
            if kind == "pin":        # 固定铰：三角 + 底线
                body += (f'<polygon points="{x},{y} {x-10},{y+18} {x+10},{y+18}" fill="none" stroke="{INK}" stroke-width="2"/>'
                         f'<line x1="{x-14}" y1="{y+18}" x2="{x+14}" y2="{y+18}" stroke="{INK}" stroke-width="2"/>')
            elif kind == "roller":   # 可动铰：三角 + 两滚子
                body += (f'<polygon points="{x},{y} {x-10},{y+18} {x+10},{y+18}" fill="none" stroke="{INK}" stroke-width="2"/>'
                         f'<circle cx="{x-5}" cy="{y+23}" r="3" fill="none" stroke="{INK}" stroke-width="1.5"/>'
                         f'<circle cx="{x+5}" cy="{y+23}" r="3" fill="none" stroke="{INK}" stroke-width="1.5"/>')
            elif kind == "fixed":    # 固定端：斜线阴影
                body += (f'<line x1="{x}" y1="{y-12}" x2="{x}" y2="{y+12}" stroke="{INK}" stroke-width="3"/>'
                         f'<line x1="{x}" y1="{y-12}" x2="{x-14}" y2="{y-6}" stroke="{AXIS}" stroke-width="1.5"/>'
                         f'<line x1="{x}" y1="{y}" x2="{x-14}" y2="{y+6}" stroke="{AXIS}" stroke-width="1.5"/>'
                         f'<line x1="{x}" y1="{y+12}" x2="{x-14}" y2="{y+18}" stroke="{AXIS}" stroke-width="1.5"/>')
        return body

    def arrow(x, y, dx, dy, color=INK):
        import math
        ang = math.atan2(dy, dx)
        L = 9
        a1 = (x + L * math.cos(ang + 2.6), y + L * math.sin(ang + 2.6))
        a2 = (x + L * math.cos(ang - 2.6), y + L * math.sin(ang - 2.6))
        return (f'<line x1="{x}" y1="{y}" x2="{x+dx}" y2="{y+dy}" stroke="{color}" stroke-width="2.5"/>'
                f'<polyline points="{x+dx},{y+dy} {a1[0]},{a1[1]} {x+dx},{y+dy} {a2[0]},{a2[1]}" '
                f'fill="none" stroke="{color}" stroke-width="2"/>')

    # 简支梁（跨中集中力 F）
    b1 = beam(60, 60, 260, [(70, "pin"), (250, "roller")])
    b1 += arrow(160, 45, 0, 18)
    b1 += f'<text x="150" y="35" font-size="13" fill="{INK}">F</text>'
    b1 += f'<text x="60" y="95" font-size="13" fill="{ACC}">(a) 简支梁</text>'
    # 外伸梁
    b2 = beam(140, 40, 300, [(90, "pin"), (250, "roller")])
    b2 += arrow(40, 125, 0, 18)
    b2 += arrow(300, 125, 0, 18)
    b2 += f'<text x="30" y="115" font-size="13" fill="{INK}">F</text>'
    b2 += f'<text x="308" y="115" font-size="13" fill="{INK}">F</text>'
    b2 += f'<text x="40" y="180" font-size="13" fill="{ACC}">(b) 外伸梁</text>'
    # 悬臂梁
    b3 = beam(220, 420, 600, [(420, "fixed")])
    b3 += arrow(600, 205, 0, 18)
    b3 += f'<text x="588" y="195" font-size="13" fill="{INK}">F</text>'
    b3 += f'<text x="420" y="255" font-size="13" fill="{ACC}">(c) 悬臂梁</text>'
    return _wrap(w, h, b1 + b2 + b3)


# ---------- 2. 剪力图弯矩图：跨中集中力 ----------
def sfd_bmd_concentrated():
    """简支梁跨中受集中力 F：剪力图为阶梯形，弯矩图为三角形。"""
    w, h = 640, 300
    L = 480                      # 图区横向长度
    x0, y0 = 60, 60              # 剪力图原点（左上）
    body = ""

    def axes(ox, oy, label_x, label_y):
        return (f'<line x1="{ox}" y1="{oy}" x2="{ox+L}" y2="{oy}" stroke="{AXIS}" stroke-width="1.2"/>'
                f'<line x1="{ox}" y1="{oy}" x2="{ox}" y2="{oy-150}" stroke="{AXIS}" stroke-width="1.2"/>'
                f'<text x="{ox+L-4}" y="{oy+16}" font-size="12" fill="{INK}">{label_x}</text>'
                f'<text x="{ox-6}" y="{oy-140}" font-size="12" fill="{INK}">{label_y}</text>')

    def dash(x, oy):
        return f'<line x1="{x}" y1="{oy}" x2="{x}" y2="{oy-150}" stroke="{AXIS}" stroke-width="0.8" stroke-dasharray="4,4"/>'

    # —— 剪力图 ——
    oy = 60
    body += axes(x0, oy, "x", "Fs")
    mid = x0 + L / 2
    body += dash(mid, oy)
    body += (f'<polygon points="{x0},{oy-60} {mid},{oy-60} {mid},{oy-30} {x0+L},{oy-30} {x0+L},{oy} {x0},{oy}" '
             f'fill="{FILL}" stroke="none"/>')
    body += (f'<polyline points="{x0},{oy-60} {mid},{oy-60} {mid},{oy-30} {x0+L},{oy-30}" '
             f'fill="none" stroke="{RED}" stroke-width="2.5"/>')
    body += f'<text x="{x0+40}" y="{oy-50}" font-size="12" fill="{RED}">F/2</text>'
    body += f'<text x="{mid+30}" y="{oy-45}" font-size="12" fill="{RED}">-F/2</text>'
    # —— 弯矩图 ——
    oy2 = 220
    body += axes(x0, oy2, "x", "M")
    body += dash(mid, oy2)
    peak = oy2 - 120
    body += (f'<polygon points="{x0},{oy2} {mid},{peak} {x0+L},{oy2}" fill="{FILL}" stroke="none"/>')
    body += (f'<polyline points="{x0},{oy2} {mid},{peak} {x0+L},{oy2}" fill="none" stroke="{ACC}" stroke-width="2.5"/>')
    body += f'<text x="{mid-26}" y="{peak-8}" font-size="12" fill="{ACC}">FL/4</text>'
    return _wrap(w, h, body)


# ---------- 3. 剪力图弯矩图：均布载荷 ----------
def sfd_bmd_udl():
    """简支梁受均布载荷 q：剪力图为斜直线，弯矩图为抛物线。"""
    w, h = 640, 300
    L = 480
    x0, y0 = 60, 60
    body = ""

    def axes(ox, oy, label_x, label_y):
        return (f'<line x1="{ox}" y1="{oy}" x2="{ox+L}" y2="{oy}" stroke="{AXIS}" stroke-width="1.2"/>'
                f'<line x1="{ox}" y1="{oy}" x2="{ox}" y2="{oy-150}" stroke="{AXIS}" stroke-width="1.2"/>'
                f'<text x="{ox+L-4}" y="{oy+16}" font-size="12" fill="{INK}">{label_x}</text>'
                f'<text x="{ox-6}" y="{oy-140}" font-size="12" fill="{INK}">{label_y}</text>')

    def dash(x, oy):
        return f'<line x1="{x}" y1="{oy}" x2="{x}" y2="{oy-150}" stroke="{AXIS}" stroke-width="0.8" stroke-dasharray="4,4"/>'

    # 剪力图：斜线 +qL/2 -> -qL/2（跨中过零）
    oy = 60
    mid = x0 + L / 2
    body += axes(x0, oy, "x", "Fs")
    body += dash(mid, oy)
    body += (f'<polygon points="{x0},{oy-75} {x0+L},{oy-75} {x0+L},{oy} {x0},{oy}" '
             f'fill="{FILL}" stroke="none"/>')
    body += f'<line x1="{x0}" y1="{oy-75}" x2="{x0+L}" y2="{oy-75}" stroke="{RED}" stroke-width="2.5"/>'
    body += f'<text x="{x0+30}" y="{oy-64}" font-size="12" fill="{RED}">qL/2</text>'
    body += f'<text x="{x0+L-60}" y="{oy-64}" font-size="12" fill="{RED}">-qL/2</text>'
    # 弯矩图：抛物线（峰 qL²/8）
    oy2 = 220
    peak = oy2 - 120
    body += axes(x0, oy2, "x", "M")
    body += dash(mid, oy2)
    # 抛物线路径：M(x) = qx(L-x)/2，用二次贝塞尔近似
    body += (f'<path d="M {x0} {oy2} Q {mid} {peak} {x0+L} {oy2}" fill="{FILL}" stroke="none"/>')
    body += (f'<path d="M {x0} {oy2} Q {mid} {peak} {x0+L} {oy2}" fill="none" stroke="{ACC}" stroke-width="2.5"/>')
    body += f'<text x="{mid-30}" y="{peak-8}" font-size="12" fill="{ACC}">qL²/8</text>'
    return _wrap(w, h, body)


# ---------- 4. q-Fs-M 微分关系 ----------
def diff_relations():
    """载荷集度 q、剪力 Fs、弯矩 M 的微分关系：q=0 / q=常数 两情形。"""
    w, h = 640, 320
    body = ""
    L = 240
    x0, y0 = 60, 70

    def mini(ox, oy, kind):
        """kind: 'zero' -> q=0; 'const' -> q=常数。画 q/Fs/M 三行示意。"""
        out = ""
        # 行1: q 图（载荷）
        out += f'<text x="{ox-18}" y="{oy+4}" font-size="12" fill="{INK}">q</text>'
        out += f'<line x1="{ox}" y1="{oy}" x2="{ox+L}" y2="{oy}" stroke="{AXIS}" stroke-width="1"/>'
        if kind == "zero":
            out += f'<text x="{ox+40}" y="{oy+16}" font-size="11" fill="{INK}">q=0（无载荷段）</text>'
        else:
            out += (f'<rect x="{ox}" y="{oy-22}" width="{L}" height="22" fill="{FILL}" stroke="{INK}" stroke-width="1.5"/>'
                    f'<text x="{ox+40}" y="{oy-30}" font-size="11" fill="{INK}">q=常数（均布载荷段）</text>')
        # 行2: Fs 图
        oy2 = oy + 70
        out += f'<text x="{ox-18}" y="{oy2+4}" font-size="12" fill="{INK}">Fs</text>'
        out += f'<line x1="{ox}" y1="{oy2}" x2="{ox+L}" y2="{oy2}" stroke="{AXIS}" stroke-width="1"/>'
        if kind == "zero":
            out += (f'<line x1="{ox}" y1="{oy2-30}" x2="{ox+L}" y2="{oy2-30}" stroke="{RED}" stroke-width="2.5"/>'
                    f'<text x="{ox+40}" y="{oy2-38}" font-size="11" fill="{INK}">水平直线（Fs 常数）</text>')
        else:
            out += (f'<line x1="{ox}" y1="{oy2-45}" x2="{ox+L}" y2="{oy2-15}" stroke="{RED}" stroke-width="2.5"/>'
                    f'<text x="{ox+40}" y="{oy2-52}" font-size="11" fill="{INK}">斜直线（Fs 线性）</text>')
        # 行3: M 图
        oy3 = oy2 + 70
        out += f'<text x="{ox-18}" y="{oy3+4}" font-size="12" fill="{INK}">M</text>'
        out += f'<line x1="{ox}" y1="{oy3}" x2="{ox+L}" y2="{oy3}" stroke="{AXIS}" stroke-width="1"/>'
        if kind == "zero":
            out += (f'<line x1="{ox}" y1="{oy3-30}" x2="{ox+L}" y2="{oy3-45}" stroke="{ACC}" stroke-width="2.5"/>'
                    f'<text x="{ox+40}" y="{oy3-52}" font-size="11" fill="{INK}">斜直线（M 线性）</text>')
        else:
            out += (f'<path d="M {ox} {oy3-30} Q {ox+L/2} {oy3-60} {ox+L} {oy3-30}" fill="none" stroke="{ACC}" stroke-width="2.5"/>'
                    f'<text x="{ox+40}" y="{oy3-66}" font-size="11" fill="{INK}">抛物线（M 二次）</text>')
        return out

    body += mini(x0, y0, "zero")
    body += mini(x0 + 330, y0, "const")
    return _wrap(w, h, body)


# ---------- 5. 应力单元体 ----------
def stress_element():
    """平面应力单元体：正应力 σx/σy + 切应力 τ。"""
    w, h = 320, 260
    cx, cy = 160, 120
    half = 55
    body = ""
    body += (f'<rect x="{cx-half}" y="{cy-half}" width="{2*half}" height="{2*half}" '
             f'fill="{FILL}" stroke="{INK}" stroke-width="2"/>')
    # 正应力箭头
    body += (f'<line x1="{cx-half-40}" y1="{cy}" x2="{cx-half}" y2="{cy}" stroke="{RED}" stroke-width="2.5"/>'
             f'<polygon points="{cx-half+2},{cy} {cx-half-8},{cy-5} {cx-half-8},{cy+5}" fill="{RED}"/>'
             f'<text x="{cx-half-64}" y="{cy+4}" font-size="13" fill="{RED}">σx</text>')
    body += (f'<line x1="{cx+half+40}" y1="{cy}" x2="{cx+half}" y2="{cy}" stroke="{RED}" stroke-width="2.5"/>'
             f'<polygon points="{cx+half-2},{cy} {cx+half+8},{cy-5} {cx+half+8},{cy+5}" fill="{RED}"/>'
             f'<text x="{cx+half+12}" y="{cy+4}" font-size="13" fill="{RED}">σx</text>')
    body += (f'<line x1="{cx}" y1="{cy-half-40}" x2="{cx}" y2="{cy-half}" stroke="{RED}" stroke-width="2.5"/>'
             f'<polygon points="{cx},{cy-half+2} {cx-5},{cy-half-8} {cx+5},{cy-half-8}" fill="{RED}"/>'
             f'<text x="{cx+6}" y="{cy-half-46}" font-size="13" fill="{RED}">σy</text>')
    body += (f'<line x1="{cx}" y1="{cy+half+40}" x2="{cx}" y2="{cy+half}" stroke="{RED}" stroke-width="2.5"/>'
             f'<polygon points="{cx},{cy+half-2} {cx-5},{cy+half+8} {cx+5},{cy+half+8}" fill="{RED}"/>'
             f'<text x="{cx+6}" y="{cy+half+52}" font-size="13" fill="{RED}">σy</text>')
    # 切应力（四边）简化：画上下边的 τ
    body += (f'<line x1="{cx-half+10}" y1="{cy-half}" x2="{cx-half+10}" y2="{cy-half-22}" stroke="{ACC}" stroke-width="2"/>'
             f'<polygon points="{cx-half+10},{cy-half-24} {cx-half+6},{cy-half-14} {cx-half+14},{cy-half-14}" fill="{ACC}"/>')
    body += (f'<text x="{cx-half+2}" y="{cy-half-30}" font-size="12" fill="{ACC}">τ</text>')
    return _wrap(w, h, body)


# ---------- 6. 莫尔圆 ----------
def mohr_circle():
    """平面应力状态的莫尔圆：σ-τ 坐标系。"""
    w, h = 340, 260
    cx, cy = 170, 130
    R = 70
    body = ""
    # 坐标轴
    body += (f'<line x1="20" y1="{cy}" x2="320" y2="{cy}" stroke="{AXIS}" stroke-width="1.2"/>'
             f'<line x1="{cx}" y1="20" x2="{cx}" y2="240" stroke="{AXIS}" stroke-width="1.2"/>'
             f'<text x="306" y="{cy+18}" font-size="13" fill="{INK}">σ</text>'
             f'<text x="{cx+8}" y="30" font-size="13" fill="{INK}">τ</text>')
    # 圆
    body += f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="{FILL}" stroke="{ACC}" stroke-width="2"/>'
    # 圆心标记
    body += (f'<circle cx="{cx}" cy="{cy}" r="2.5" fill="{RED}"/>'
             f'<text x="{cx+8}" y="{cy-8}" font-size="12" fill="{INK}">C(σm, 0)</text>')
    # 直径端点（σx,τ）与（σy,-τ）
    a = (cx + 45, cy - 55)
    b = (cx - 45, cy + 55)
    body += (f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{RED}" stroke-width="1.8" stroke-dasharray="5,3"/>'
             f'<circle cx="{a[0]}" cy="{a[1]}" r="3" fill="{RED}"/>'
             f'<circle cx="{b[0]}" cy="{b[1]}" r="3" fill="{RED}"/>'
             f'<text x="{a[0]+6}" y="{a[1]-6}" font-size="12" fill="{RED}">(σx, τ)</text>'
             f'<text x="{b[0]-70}" y="{b[1]+16}" font-size="12" fill="{RED}">(σy, -τ)</text>')
    # 主应力点
    p1 = (cx + R, cy)
    p2 = (cx - R, cy)
    body += (f'<circle cx="{p1[0]}" cy="{p1[1]}" r="3" fill="{INK}"/>'
             f'<text x="{p1[0]+6}" y="{p1[1]-6}" font-size="12" fill="{INK}">σ1</text>'
             f'<circle cx="{p2[0]}" cy="{p2[1]}" r="3" fill="{INK}"/>'
             f'<text x="{p2[0]-28}" y="{p2[1]-6}" font-size="12" fill="{INK}">σ2</text>')
    return _wrap(w, h, body)


# ---------- 关键词匹配 ----------
_RULES = [
    (("静定梁", "支座", "受弯杆件"), ("beam_types", "梁的三种静定形式")),
    (("剪力图和弯矩图", "剪力图", "弯矩图", "作图"), ("sfd_bmd_concentrated", "简支梁跨中集中力：剪力图与弯矩图")),
    (("剪力图和弯矩图", "剪力图", "弯矩图", "作图"), ("sfd_bmd_udl", "简支梁均布载荷：剪力图与弯矩图")),
    (("微分关系", "载荷集度"), ("diff_relations", "q-Fs-M 微分关系的图形特征")),
    (("应力单元体", "单元体", "应力状态"), ("stress_element", "平面应力单元体")),
    (("应力圆", "莫尔圆", "强度理论"), ("mohr_circle", "平面应力状态的莫尔圆")),
]

_FUNCS = {
    "beam_types": beam_types,
    "sfd_bmd_concentrated": sfd_bmd_concentrated,
    "sfd_bmd_udl": sfd_bmd_udl,
    "diff_relations": diff_relations,
    "stress_element": stress_element,
    "mohr_circle": mohr_circle,
}


def match_diagrams(keyword):
    """按关键词返回 [(svg, caption)]，未命中返回 []。"""
    out = []
    for kws, (fn, cap) in _RULES:
        if any(k in keyword for k in kws):
            svg = _FUNCS[fn]()
            out.append((svg, cap))
    return out
