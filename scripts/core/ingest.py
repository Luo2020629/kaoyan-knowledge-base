# -*- coding: utf-8 -*-
"""资料入库：八类资料的类型识别 + 文本抽取（PDF/PPT/Word/图片/TXT）。

八类: textbook(课本) / ppt(课程PPT) / exam(考研真题) / quiz(模拟练习题)
      / wrong(我的错题) / syllabus(考研大纲) / template(二级结论解题模板) / other(其他)

入库产物: data/library/<course>/<type>/<name>.txt  +  data/library/index.json
"""
import io
import json
import os
import shutil
import threading

try:
    import msvcrt  # Windows 文件锁
except ImportError:
    msvcrt = None

LIB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "library")
INDEX = os.path.join(LIB_DIR, "index.json")

TYPES = ["textbook", "ppt", "exam", "quiz", "wrong", "syllabus", "template", "other"]
TYPE_ZH = {
    "textbook": "课本", "ppt": "课程PPT", "exam": "考研真题", "quiz": "模拟练习题",
    "wrong": "我的错题", "syllabus": "考研大纲", "template": "二级结论模板", "other": "其他资料",
}

# 文件名关键字 -> 类型（用户未指定时启发式识别）
KEYWORD_RULES = [
    ("syllabus", ["大纲", "考纲", "考试大纲"]),
    ("exam", ["真题", "真卷", "历年真题", "试卷"]),
    ("quiz", ["模拟", "练习", "习题", "题库", "精练", "测试"]),
    ("wrong", ["错题", "易错", "错题本"]),
    ("template", ["二级结论", "模板", "结论", "技巧", "口诀", "总结"]),
    ("ppt", [".ppt", ".pptx"]),
    ("textbook", ["教材", "课本", "书", "第", "章"]),
]

# 学校口径：目标院校（默认北航）优先级最高，冲突以目标院校为准。
# 优先级顺序可在 config.json 的 school_priority 中调整（可配置，换目标院校不用改代码）。
CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
_DEFAULT_PRIORITY = ["北航", "南航", "其他"]


def _load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def school_priority():
    """返回有序学校列表（高优先在前），未知/空学校恒为最低。"""
    pri = _load_config().get("school_priority") or _DEFAULT_PRIORITY
    return [s for s in pri if s]


def target_school():
    """考研目标院校（默认北航）。"""
    return _load_config().get("target_school") or (school_priority()[0] if school_priority() else "北航")


def national_exams():
    """统考科目清单（数学/政治/英语等全国统考，无学校口径甄别需求）。"""
    return _load_config().get("national_exams") or []


def is_national_exam(course):
    """该课程是否统考科目（统考科目不做学校口径甄别，学校标记仅作溯源）。"""
    if not course:
        return False
    ex = national_exams()
    return course in ex or any(k in course for k in ex if len(k) <= 4)


def school_rank(school):
    """学校优先级数值：越高越优先，未知为 0。"""
    pri = school_priority()
    return len(pri) - pri.index(school) if school in pri else 0


# 兼容旧代码的常量（新代码请用 school_rank()）
SCHOOLS = [""] + school_priority()
SCHOOL_RANK = {s: school_rank(s) for s in SCHOOLS}


def detect_school(filename, name=""):
    """从文件名/资料名启发式识别来源学校。"""
    s = f"{filename} {name}"
    low = s.lower()
    if any(k in low for k in ["北航", "北京航空航天大学", "buaa"]):
        return "北航"
    if any(k in low for k in ["南航", "南京航空航天大学", "nuaa"]):
        return "南航"
    return ""


_index_lock = threading.Lock()


def _now_iso():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class _index_file_lock:
    """跨进程文件锁（Windows msvcrt）。防止多进程并发写 index.json 互相覆盖。"""

    def __enter__(self):
        if msvcrt is None:
            _index_lock.acquire()
            return self
        self._f = open(INDEX + ".lock", "a+")
        self._f.seek(0)
        msvcrt.locking(self._f.fileno(), msvcrt.LK_LOCK, 1)  # 阻塞等待锁
        return self

    def __exit__(self, *exc):
        if msvcrt is None:
            _index_lock.release()
            return False
        try:
            self._f.seek(0)
            msvcrt.locking(self._f.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            self._f.close()
        return False


def _init_index():
    os.makedirs(LIB_DIR, exist_ok=True)
    if not os.path.exists(INDEX):
        with open(INDEX, "w", encoding="utf-8") as f:
            json.dump({"items": []}, f, ensure_ascii=False, indent=2)


def _read_index():
    _init_index()
    with open(INDEX, encoding="utf-8") as f:
        return json.load(f)


def _save_index(idx):
    with open(INDEX, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=2)


def detect_type(filename, hint=None):
    if hint in TYPES:
        return hint
    low = filename.lower()
    for t, kws in KEYWORD_RULES:
        for kw in kws:
            if kw.lower() in low:
                return t
    return "other"


def extract_text(path):
    """按扩展名抽取文本；扫描件/图片走 OCR。返回 (text, method)。"""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".pdf":
            return _pdf_text(path)
        if ext in (".pptx",):
            return _pptx_text(path), "pptx"
        if ext in (".docx",):
            return _docx_text(path), "docx"
        if ext in (".txt", ".md"):
            with open(path, encoding="utf-8", errors="ignore") as f:
                return f.read(200000), "text"
        if ext in (".jpg", ".jpeg", ".png", ".bmp", ".webp"):
            return _ocr_image(path), "ocr"
        if ext in (".doc", ".ppt"):
            return "", "unsupported:老式 Office 格式，请先用 WPS/Office 另存为 .docx/.pptx 或 PDF"
    except Exception as e:  # noqa: BLE001
        return "", f"解析失败: {e}"
    return "", "unsupported:未知格式"


def _pdf_text(path):
    try:
        import fitz  # pymupdf
    except ImportError:
        return "", "no-pymupdf"
    doc = fitz.open(path)
    total = []
    for page in doc:
        total.append(page.get_text())
    doc.close()
    text = "\n".join(total)
    if len(text.strip()) < 50:  # 扫描件：无文本层，走 OCR
        return _ocr_pdf(path), "ocr"
    return text[:300000], "pdf-text"


def _ocr_pdf(path):
    import fitz
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    doc = fitz.open(path)
    parts = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=200)
        res, _ = ocr(pix.tobytes("png"))
        if res:
            parts.append(f"===== 第{i+1}页 =====\n" + "\n".join(line[1] for line in res))
    doc.close()
    return "\n".join(parts)[:300000]


def _ocr_image(path):
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    res, _ = ocr(path)
    if not res:
        return ""
    return "\n".join(line[1] for line in res)


def _pptx_text(path):
    from pptx import Presentation
    prs = Presentation(path)
    parts = []
    for i, slide in enumerate(prs.slides):
        lines = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                lines.append(shape.text.strip())
        if lines:
            parts.append(f"===== 第{i+1}页 =====\n" + "\n".join(lines))
    return "\n\n".join(parts)[:300000]


def _docx_text(path):
    from docx import Document
    doc = Document(path)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for t in doc.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)[:300000]


def ingest_file(src_path, course, doc_type=None, dest_name=None, school=None):
    """入库单个文件。src_path 可以是磁盘路径或已上传的临时文件。返回索引项。"""
    base = os.path.basename(src_path)
    dtype = detect_type(base, doc_type)
    name = dest_name or os.path.splitext(base)[0]
    school = school if school in SCHOOLS else detect_school(base, name)

    with _index_file_lock():
        _init_index()
        idx = _read_index()
        # 同课程同类型同名去重
        for it in idx["items"]:
            if it["course"] == course and it["type"] == dtype and it["name"] == name:
                return it, "duplicated"

        dst_dir = os.path.join(LIB_DIR, course, dtype)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, name + ".txt")

    text, method = extract_text(src_path)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(f"# 来源: {base}\n# 类型: {TYPE_ZH.get(dtype, dtype)}  解析: {method}\n\n{text}")

    item = {
        "id": os.path.splitext(os.path.basename(dst))[0],
        "course": course,
        "type": dtype,
        "type_zh": TYPE_ZH.get(dtype, dtype),
        "name": name,
        "school": school,
        "source": base,
        "src_path": os.path.abspath(src_path),   # 原始文件完整路径（溯源）
        "src_size": os.path.getsize(src_path) if os.path.exists(src_path) else 0,
        "ingested_at": _now_iso(),                # 入库时间
        "method": method,
        "chars": len(text),
        "file": dst,
    }
    with _index_file_lock():
        idx = _read_index()
        idx["items"].append(item)
        _save_index(idx)
    return item, "ok"


def list_items(course=None, dtype=None, include_discard=False):
    _init_index()
    idx = _read_index()
    out = []
    for it in idx["items"]:
        if it.get("discard") and not include_discard:
            continue
        if course and it["course"] != course:
            continue
        if dtype and it["type"] != dtype:
            continue
        if "school" not in it:          # 旧数据兼容
            it["school"] = detect_school(it.get("source", ""), it.get("name", ""))
        out.append(it)
    return out


def read_item_text(item_id):
    _init_index()
    for it in _read_index()["items"]:
        if it["id"] == item_id:
            with open(it["file"], encoding="utf-8") as f:
                return f.read()
    return None


def list_courses():
    _init_index()
    courses = {}
    for it in _read_index()["items"]:
        if it.get("discard"):
            continue
        if "school" not in it:          # 旧数据兼容
            it["school"] = detect_school(it.get("source", ""), it.get("name", ""))
        s = it.get("school") or "未知"
        courses.setdefault(it["course"], {"types": set(), "count": 0, "schools": {}, "has_buaa_syllabus": False})
        courses[it["course"]]["types"].add(it["type"])
        courses[it["course"]]["count"] += 1
        courses[it["course"]]["schools"][s] = courses[it["course"]]["schools"].get(s, 0) + 1
        # 北航大纲徽标：school=北航 且 type=syllabus（含文件名带北航的）
        if it["type"] == "syllabus" and (it.get("school") == "北航" or
                                         "北航" in (it.get("name") or "") + (it.get("source") or "")):
            courses[it["course"]]["has_buaa_syllabus"] = True
    return [{"course": c, "count": v["count"], "types": sorted(v["types"]), "schools": v["schools"],
             "has_buaa_syllabus": v["has_buaa_syllabus"]}
            for c, v in courses.items()]
