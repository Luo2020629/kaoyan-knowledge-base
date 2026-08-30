# -*- coding: utf-8 -*-
"""北航2027 804大纲解析入库。
从 PDF 提取文本 -> 拆分工程热力学/材料力学两份 -> syllabus 类型入库(school=北航)。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ingest

PDF = "G:/2F20FA2D052D1440BE51CDBB4C7_1D8B091F_25642.pdf"


def extract_text():
    import fitz
    d = fitz.open(PDF)
    txt = "\n".join(p.get_text() for p in d)
    d.close()
    return txt


def split_courses(txt):
    """按 '第一部分工程热力学' / '第二部分材料力学' 切分。返回 (工程热力学文本, 材料力学文本)。"""
    m_eng = txt.find("第一部分工程热力学")
    m_mat = txt.find("第二部分材料力学")
    if m_eng < 0 or m_mat < 0:
        raise RuntimeError(f"段落定位失败: eng={m_eng} mat={m_mat}")
    eng = txt[m_eng:m_mat].strip()
    mat = txt[m_mat:].strip()
    return eng, mat


def save_ingest(course, text, name):
    """写入临时文件再 ingest_file(syllabus, 北航)。"""
    tmp = os.path.join("data", "library", "_tmp_syllabus.txt")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    item, status = ingest.ingest_file(tmp, course, doc_type="syllabus", dest_name=name, school="北航")
    os.remove(tmp)
    return item, status


def main():
    txt = extract_text()
    print("PDF 总文本:", len(txt), "字")
    eng, mat = split_courses(txt)
    # 加学校/大纲头注，便于 AI 识别优先级
    eng_hdr = f"# 北京航空航天大学 2027 硕士初试大纲（能源动力综合 804）· 工程热力学部分（占50%，75分）\n# 来源学校：北航（目标院校，最高优先级）\n\n{eng}"
    mat_hdr = f"# 北京航空航天大学 2027 硕士初试大纲（能源动力综合 804）· 材料力学部分（占50%，75分）\n# 来源学校：北航（目标院校，最高优先级）\n\n{mat}"
    for course, text, name in [
        ("工程热力学", eng_hdr, "北航2027大纲-工程热力学"),
        ("材料力学", mat_hdr, "北航2027大纲-材料力学"),
    ]:
        item, status = save_ingest(course, text, name)
        print(f"[{course}] {name}: {status} | {item.get('chars',0)}字 | school={item.get('school')}")
        # 若重复则覆盖（重跑时更新大纲）
        if status == "duplicated":
            print("  已存在同名大纲，为保持最新跳过覆盖")


if __name__ == "__main__":
    main()
