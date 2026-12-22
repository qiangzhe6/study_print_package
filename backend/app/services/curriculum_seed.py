"""Idempotent curriculum seeding for grades 1-6, three subjects.

This service turns the project curriculum package (``app.curriculum``) into
published learning content:

* ``curriculum_units``: knowledge-unit outline for math / Chinese / English in
  all 12 semesters (grade 1-6, 上册/下册).
* Chinese: original vocabulary, character cards, dictation, public-domain
  poems, accumulation cards, method cards, reading passages and writing
  prompts.  Real textbook-extracted items already imported from user PDFs are
  preserved and never overwritten.
* English: original words, phrases, sentences, grammar exercises, reading
  passages with questions, and writing tasks.
* Math: arithmetic practice extracted from the user's real PDF worksheets
  (answers computed by the AST checker), real word problems verified by hand,
  and original word problems / calculations for every semester.

Every published row carries ``source_note`` and ``rights_basis``.  Originals
are explicitly labelled ``原创生成`` and never claim to be textbook excerpts.
Each seeded legacy row is also mirrored into ``v12_contents`` with a stable
``SEED-`` content code so the admin V1.2 views stay consistent.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from sqlalchemy.orm import Session

from app.curriculum import chinese_data_reading as c_reading
from app.curriculum import chinese_data_words as c_words
from app.curriculum import english_data
from app.curriculum import math_data
from app.curriculum import supplemental
from app.curriculum.outline import (
    GRADE_LABELS,
    MATH_UNITS,
    PROVENANCE_ORIGINAL,
    PROVENANCE_USER,
    SEMESTERS,
    SEMESTER_CODES,
    chinese_unit_count,
    chinese_units,
    code_prefix,
    english_unit_count,
    is_english_writing,
    semester_key,
)
from app.models.models import (
    ChineseItem,
    CurriculumUnit,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    ReadingPassage,
    ReadingQuestion,
    V12Content,
    WritingTask,
)
from app.services.reference_import import _ensure_source_file

ALL_KEYS = [f"{grade}{SEMESTER_CODES[semester]}" for grade in range(1, 7) for semester in SEMESTERS]

CHINESE_SOURCE_NOTE = "原创生成：依据小学语文课程标准学段目标编写的原创学习卡，非教材原文"
CHINESE_POEM_NOTE = "原创生成：公版古诗原文，注释、译文与学习编排为原创整理，非教材原文"
ENGLISH_SOURCE_NOTE = "原创生成：按小学英语主题编写的原创学习内容，非教材原文"
MATH_ORIGINAL_NOTE = "原创生成：按小学数学课程单元编写的练习题，答案经程序/人工核验，非教材原题"
MATH_REAL_CALC_NOTE = "提取自用户提供的数学口算 PDF，算式答案由程序计算校验"
MATH_REAL_WORD_NOTE = "提取自用户提供的数学 PDF，答案经人工核验"

ENGLISH_UNIT_BLUEPRINT = [
    ("词汇与语音", "核心词汇、语音与拼读", ["核心词汇", "语音", "词形变化"]),
    ("句型与语法", "核心句型、语法与交际", ["重点句型", "语法要点", "情景交际"]),
    ("阅读与理解", "短文阅读与信息提取", ["提取信息", "推理判断", "词义猜测"]),
    ("写作与表达", "书面表达与书写规范", ["书写规范", "看图写话", "连句成篇"]),
]

ORIGINAL_CALCULATION_UNITS = {
    "3B": "除数是一位数的除法",
    "5A": "小数乘法",
    "5B": "分数的加法和减法",
    "6A": "分数乘法",
    "6B": "比例",
}


def _hash(*parts) -> str:
    raw = "|".join(str(part or "") for part in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _status(publish: bool) -> str:
    return "published" if publish else "review"


# ---------------------------------------------------------------------------
# Curriculum units
# ---------------------------------------------------------------------------

def _upsert_unit(
    db: Session,
    grade_map: dict[int, Grade],
    *,
    subject: str,
    grade: int,
    semester: str,
    unit_no: int,
    unit_name: str,
    theme: str | None,
    knowledge_points: list[str],
    source_note: str,
    status: str,
) -> str:
    code = f"{code_prefix(subject, grade, semester)}-U{unit_no:02d}"
    row = db.query(CurriculumUnit).filter_by(unit_code=code).first()
    values = {
        "subject_code": subject,
        "grade_id": grade_map[grade].id,
        "semester": semester,
        "unit_no": unit_no,
        "unit_name": unit_name,
        "theme": theme,
        "knowledge_points": list(knowledge_points),
        "sort_order": unit_no,
        "source_note": source_note,
        "rights_basis": PROVENANCE_ORIGINAL,
        "status": status,
        "content_hash": _hash("unit", subject, grade, semester, code, unit_name),
    }
    if row is None:
        row = CurriculumUnit(unit_code=code, **values)
        db.add(row)
    else:
        for key, value in values.items():
            setattr(row, key, value)
    db.flush()
    return code


def _english_units(key: str) -> list[dict]:
    grade = int(key[0])
    semester = "上册" if key.endswith("A") else "下册"
    theme = english_data.ENGLISH[key]["theme"]
    count = english_unit_count(grade, semester)
    units: list[dict] = []
    for index in range(1, count + 1):
        unit_name, unit_theme, points = ENGLISH_UNIT_BLUEPRINT[(index - 1) % len(ENGLISH_UNIT_BLUEPRINT)]
        units.append(
            {
                "unit_no": index,
                "unit_name": f"Unit {index}",
                "theme": f"{theme}：{unit_theme}",
                "knowledge_points": list(points),
            }
        )
    return units


def _spread_unit(units: list[dict], total: int, index: int) -> str:
    """Spread ``total`` items deterministically across the unit list."""
    if not units:
        return ""
    if total <= 0:
        return units[0]["unit_name"]
    slot = (index * len(units)) // max(total, 1)
    slot = min(max(slot, 0), len(units) - 1)
    return units[slot]["unit_name"]


def _seed_units(db: Session, grade_map: dict[int, Grade], status: str) -> dict[str, list[dict]]:
    units_out: dict[str, list[dict]] = {"math": [], "chinese": [], "english": []}
    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        for index, unit in enumerate(MATH_UNITS[key], start=1):
            code = _upsert_unit(
                db, grade_map, subject="math", grade=grade, semester=semester,
                unit_no=index, unit_name=unit["unit_name"], theme=None,
                knowledge_points=unit.get("knowledge_points") or [],
                source_note="原创生成：依据小学数学课程标准整理的知识单元目录，序号为单元顺序，非教材目录原文",
                status=status,
            )
            units_out["math"].append({"unit_code": code, "subject": "math", "grade": grade, "semester": semester, "unit_no": index, "unit_name": unit["unit_name"]})
        for index, unit in enumerate(chinese_units(grade, semester), start=1):
            code = _upsert_unit(
                db, grade_map, subject="chinese", grade=grade, semester=semester,
                unit_no=index, unit_name=unit["unit_name"], theme=unit.get("theme"),
                knowledge_points=unit.get("knowledge_points") or [],
                source_note="原创生成：单元序号按人教版小学语文教材单元编排，主题与知识点为原创整理，非教材目录原文",
                status=status,
            )
            units_out["chinese"].append({"unit_code": code, "subject": "chinese", "grade": grade, "semester": semester, "unit_no": index, "unit_name": unit["unit_name"]})
        for index, unit in enumerate(_english_units(key), start=1):
            code = _upsert_unit(
                db, grade_map, subject="english", grade=grade, semester=semester,
                unit_no=index, unit_name=unit["unit_name"], theme=unit.get("theme"),
                knowledge_points=unit.get("knowledge_points") or [],
                source_note="原创生成：单元序号按人教版PEP小学英语教材单元编排，主题内容为原创整理，非教材原文",
                status=status,
            )
            units_out["english"].append({"unit_code": code, "subject": "english", "grade": grade, "semester": semester, "unit_no": index, "unit_name": unit["unit_name"]})
    return units_out


def _unit_name(subject: str, key: str, role: str) -> str:
    grade = int(key[0])
    semester = "上册" if key.endswith("A") else "下册"
    if subject == "chinese":
        units = [unit["unit_name"] for unit in chinese_units(grade, semester)]
        if role in {"character", "word", "dictation"}:
            return units[0]
        if role in {"poem", "accumulation"}:
            return units[2] if len(units) > 2 else units[0]
        if role == "method":
            return units[1] if len(units) > 1 else units[0]
        if role == "reading":
            return units[0]
        if role == "writing":
            return units[-1]
        return units[0]
    if subject == "english":
        units = [unit["unit_name"] for unit in _english_units(key)]
        return units[0]
    if role == "calculation":
        return ORIGINAL_CALCULATION_UNITS.get(key, MATH_UNITS[key][0]["unit_name"])
    return MATH_UNITS[key][0]["unit_name"]


# ---------------------------------------------------------------------------
# Backfill unit names for legacy / user-provided rows
# ---------------------------------------------------------------------------

def _backfill_existing_units(db: Session, grade_map: dict[int, Grade]) -> None:
    """Map every published item to a numbered unit when its unit is missing/stale.

    * Seeded rows are already placed by :func:`_seed_chinese` / :func:`_seed_english`.
    * User-provided rows that lack unit metadata are distributed deterministically
      across that semester's unit list (orders are stable, so repeated seeding is a
      no-op once every row has a valid unit name).
    """
    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        cn_units = [unit["unit_name"] for unit in chinese_units(grade, semester)]
        cn_valid = set(cn_units)
        for item_type in ("character", "word", "dictation", "poem", "article"):
            rows = (
                db.query(ChineseItem)
                .filter_by(grade_id=grade_id, semester=semester, item_type=item_type)
                .order_by(ChineseItem.sort_order, ChineseItem.id)
                .all()
            )
            pending = [row for row in rows if (row.unit_name or "").strip() not in cn_valid]
            for index, row in enumerate(pending):
                row.unit_name = cn_units[index % len(cn_units)]

        en_units = [unit["unit_name"] for unit in _english_units(key)]
        en_valid = set(en_units)
        for item_type in ("word", "phrase", "sentence"):
            rows = (
                db.query(EnglishItem)
                .filter_by(grade_id=grade_id, semester=semester, item_type=item_type)
                .order_by(EnglishItem.id)
                .all()
            )
            pending = [row for row in rows if (row.unit_name or "").strip() not in en_valid]
            for index, row in enumerate(pending):
                row.unit_name = en_units[index % len(en_units)]

        exercises = (
            db.query(EnglishExercise)
            .filter_by(grade_id=grade_id, semester=semester)
            .order_by(EnglishExercise.id)
            .all()
        )
        pending_ex = [row for row in exercises if (row.unit_name or "").strip() not in en_valid]
        for index, row in enumerate(pending_ex):
            row.unit_name = en_units[index % len(en_units)]

        for subject_code, valid_units in (("chinese", cn_units), ("english", en_units)):
            valid = set(valid_units)
            passages = (
                db.query(ReadingPassage)
                .filter_by(grade_id=grade_id, semester=semester, subject_code=subject_code)
                .order_by(ReadingPassage.id)
                .all()
            )
            pending_passages = [row for row in passages if (row.unit_name or "").strip() not in valid]
            for index, row in enumerate(pending_passages):
                row.unit_name = valid_units[index % len(valid_units)]

        tasks = (
            db.query(WritingTask)
            .filter_by(grade_id=grade_id, semester=semester)
            .order_by(WritingTask.id)
            .all()
        )
        for subject_code, valid_units in (("chinese", cn_units), ("english", en_units)):
            valid = set(valid_units)
            pending_tasks = [
                row
                for row in tasks
                if (is_english_writing(row.subject_code, row.genre) == (subject_code == "english"))
                and (row.unit_name or "").strip() not in valid
            ]
            for index, row in enumerate(pending_tasks):
                row.unit_name = valid_units[index % len(valid_units)]

    # Legacy 1A real word problems were imported without a semester.
    real_1a = math_data.REAL_WORD_PROBLEMS.get("1A", [])
    if real_1a:
        grade_one = grade_map[1]
        stem_map = {item["stem"]: item for item in real_1a}
        rows = (
            db.query(MathWordProblem)
            .filter_by(grade_id=grade_one.id)
            .order_by(MathWordProblem.id)
            .all()
        )
        unit_names = [unit["unit_name"] for unit in MATH_UNITS["1A"]]
        for row in rows:
            if row.stem in stem_map:
                if not row.semester:
                    row.semester = "上册"
                if (row.unit_name or "").strip() not in unit_names:
                    row.unit_name = stem_map[row.stem].get("unit_name") or unit_names[0]
    db.flush()


def _generate_word_problem_item(grade: int, key: str, difficulty: str, seq: int) -> dict:
    """Deterministically generate an original, program-verified word problem."""
    import random as _random

    rng = _random.Random(f"gap-wp|{key}|{difficulty}|{seq}")
    scale = {1: 9, 2: 20, 3: 50, 4: 100, 5: 150, 6: 200}[grade]

    if difficulty == "basic":
        template = seq % 6
        if template == 0:
            a = rng.randint(2, max(3, scale))
            b = rng.randint(2, max(3, scale))
            total = a + b
            return {
                "stem": f"图书角原来有 {a} 本书，又放进了 {b} 本，现在一共有多少本书？",
                "answer": f"{a}+{b}={total}（本）",
                "explanation": f"求一共有多少本，用加法计算：{a}+{b}={total}（本）。",
                "knowledge_tags": ["加法"],
            }
        if template == 1:
            a = rng.randint(scale + 3, scale * 2 + 3)
            b = rng.randint(1, a - 1)
            left = a - b
            return {
                "stem": f"停车场有 {a} 辆车，开走了 {b} 辆，还剩多少辆？",
                "answer": f"{a}-{b}={left}（辆）",
                "explanation": f"求还剩多少辆，用减法计算：{a}-{b}={left}（辆）。",
                "knowledge_tags": ["减法"],
            }
        if template == 2:
            a = rng.randint(2, min(9, max(4, scale)))
            b = rng.randint(2, min(9, max(4, scale)))
            total = a * b
            return {
                "stem": f"每盒铅笔有 {a} 支，{b} 盒一共有多少支铅笔？",
                "answer": f"{a}×{b}={total}（支）",
                "explanation": f"求 {b} 个 {a} 是多少，用乘法计算：{a}×{b}={total}（支）。",
                "knowledge_tags": ["乘法"],
            }
        if template == 3:
            b = rng.randint(2, 9)
            q = rng.randint(2, max(3, min(scale, 12)))
            a = b * q
            return {
                "stem": f"把 {a} 个苹果平均分给 {b} 个小朋友，每个小朋友分到多少个？",
                "answer": f"{a}÷{b}={q}（个）",
                "explanation": f"把 {a} 平均分成 {b} 份，用除法计算：{a}÷{b}={q}（个）。",
                "knowledge_tags": ["除法"],
            }
        if template == 4:
            a = rng.randint(scale, scale * 2 + 5)
            b = rng.randint(3, a - 1)
            left = a - b
            return {
                "stem": f"小明有 {a} 元，买文具用了 {b} 元，还剩多少元？",
                "answer": f"{a}-{b}={left}（元）",
                "explanation": f"用原有的钱减去花掉的钱：{a}-{b}={left}（元）。",
                "knowledge_tags": ["减法"],
            }
        a = rng.randint(3, scale + 2)
        b = rng.randint(2, max(3, scale // 2))
        total = a + b
        return {
            "stem": f"二（1）班有男生 {a} 人，女生比男生多 {b} 人，女生有多少人？",
            "answer": f"{a}+{b}={total}（人）",
            "explanation": f"女生人数比男生多 {b} 人，用加法：{a}+{b}={total}（人）。",
            "knowledge_tags": ["加法"],
        }

    if difficulty == "intermediate":
        template = seq % 6
        if template == 0:
            a = rng.randint(2, 8)
            b = rng.randint(2, 5)
            total = a * b
            divisors = [d for d in range(2, min(10, total) + 1) if total % d == 0]
            c = rng.choice(divisors) if divisors else b
            per = total // c
            return {
                "stem": f"每箱牛奶有 {a} 瓶，{b} 箱牛奶平均分给 {c} 个班，每个班分到多少瓶？",
                "answer": f"{a}×{b}={total}（瓶），{total}÷{c}={per}（瓶）",
                "explanation": f"先求牛奶总数 {a}×{b}={total}（瓶），再平均分：{total}÷{c}={per}（瓶）。",
                "knowledge_tags": ["乘除两步计算"],
            }
        if template == 1:
            a = rng.randint(scale * 2, scale * 3 + 10)
            b = rng.randint(1, max(1, a // 3))
            c = rng.randint(1, max(1, a - b - 1))
            left = a - b - c
            return {
                "stem": f"一本书有 {a} 页，小红第一天看了 {b} 页，第二天看了 {c} 页，还剩多少页没看？",
                "answer": f"{a}-{b}-{c}={left}（页）",
                "explanation": f"用总页数连续减去两天看的页数：{a}-{b}-{c}={left}（页）。",
                "knowledge_tags": ["连减"],
            }
        if template == 2:
            a = rng.randint(5, max(8, scale))
            b = rng.randint(2, a - 1)
            perimeter = 2 * (a + b)
            return {
                "stem": f"一个长方形花坛长 {a} 米，宽 {b} 米，它的周长是多少米？",
                "answer": f"({a}+{b})×2={perimeter}（米）",
                "explanation": f"长方形周长 =（长+宽）×2，即 ({a}+{b})×2={perimeter}（米）。",
                "knowledge_tags": ["长方形周长"],
            }
        if template == 3:
            a = rng.randint(2, 8)
            b = rng.randint(2, 9)
            c = rng.randint(1, 15)
            total = a * b + c
            return {
                "stem": f"每张桌子坐 {a} 人，{b} 张桌子坐了多少人？如果又来了 {c} 人，现在一共有多少人？",
                "answer": f"{a}×{b}={a*b}（人），{a*b}+{c}={total}（人）",
                "explanation": f"先求 {b} 张桌子坐的人数 {a}×{b}={a*b}（人），再加上又来的 {c} 人：{a*b}+{c}={total}（人）。",
                "knowledge_tags": ["乘加两步计算"],
            }
        if template == 4:
            a = rng.randint(scale * 2, scale * 3 + 10)
            b = rng.randint(5, max(6, a // 2))
            c = rng.randint(3, max(4, a - b - 1))
            left = a - b - c
            return {
                "stem": f"商店有 {a} 千克大米，上午卖出 {b} 千克，下午卖出 {c} 千克，还剩多少千克？",
                "answer": f"{a}-{b}-{c}={left}（千克）",
                "explanation": f"原有大米减去上午和下午卖出的质量：{a}-{b}-{c}={left}（千克）。",
                "knowledge_tags": ["连减"],
            }
        a = rng.randint(2, 9)
        b = rng.randint(2, 6)
        total = a * b
        divisors = [d for d in range(2, total + 1) if total % d == 0]
        c = rng.choice(divisors) if divisors else 1
        per = total // c
        return {
            "stem": f"{b} 个班每班捐书 {a} 本，一共捐了多少本？把这些书平均放在 {c} 个书架上，每个书架放多少本？",
            "answer": f"{b}×{a}={total}（本），{total}÷{c}={per}（本）",
            "explanation": f"先求捐书总数 {b}×{a}={total}（本），再平均分：{total}÷{c}={per}（本）。",
            "knowledge_tags": ["乘除两步计算"],
        }

    # advanced
    template = seq % 6
    if template == 0:
        a = rng.randint(4, max(6, scale // 2 + 6))
        b = rng.randint(2, 4)
        total = a + a * b
        return {
            "stem": f"果园里有苹果树 {a} 棵，梨树的棵数是苹果树的 {b} 倍，两种果树一共有多少棵？",
            "answer": f"{a}+{a}×{b}={total}（棵）",
            "explanation": f"梨树有 {a}×{b}={a*b}（棵），两种树共有 {a}+{a*b}={total}（棵）。",
            "knowledge_tags": ["倍数问题"],
        }
    if template == 1:
        a = rng.randint(3, 9)
        b = rng.randint(3, 8)
        total = a * b
        divisors = [d for d in range(2, 12) if total % d == 0 and d != b]
        c = rng.choice(divisors) if divisors else 1
        rows = total // c
        return {
            "stem": f"同学们排队做操，每行站 {a} 人，站了 {b} 行。如果每行改站 {c} 人，可以站多少行？",
            "answer": f"{a}×{b}={total}（人），{total}÷{c}={rows}（行）",
            "explanation": f"总人数不变：{a}×{b}={total}（人），再按每行 {c} 人排队：{total}÷{c}={rows}（行）。",
            "knowledge_tags": ["归总问题"],
        }
    if template == 2:
        x = rng.randint(2, max(4, min(scale, 20)))
        a = rng.randint(2, 7)
        b = rng.randint(2, 25)
        c = a * x + b
        return {
            "stem": f"一个数的 {a} 倍加上 {b} 等于 {c}，这个数是多少？",
            "answer": f"({c}-{b})÷{a}={x}",
            "explanation": f"用逆运算求解：({c}-{b})÷{a}={x}，检验：{x}×{a}+{b}={c}。",
            "knowledge_tags": ["逆运算"],
        }
    if template == 3:
        b = rng.randint(5, max(8, scale // 2))
        diff = rng.randint(2, 10) * 2
        a = b + diff
        give = diff // 2
        return {
            "stem": f"甲有 {a} 元，乙有 {b} 元，甲给乙多少元后两人的钱数同样多？",
            "answer": f"({a}-{b})÷2={give}（元）",
            "explanation": f"两人相差 {a}-{b}={diff}（元），把相差的一半给乙：{diff}÷2={give}（元）。",
            "knowledge_tags": ["移多补少"],
        }
    if template == 4:
        seg = rng.randint(2, 8)
        pieces = rng.randint(3, 9)
        length = seg * pieces
        cuts = pieces - 1
        return {
            "stem": f"一根木料长 {length} 米，每 {seg} 米锯成一段，一共要锯多少次？",
            "answer": f"{length}÷{seg}-1={cuts}（次）",
            "explanation": f"可以锯成 {length}÷{seg}={pieces}（段），锯的次数比段数少 1：{pieces}-1={cuts}（次）。",
            "knowledge_tags": ["植树与间隔"],
        }
    speed = rng.randint(40, 75)
    minutes = rng.randint(3, 8)
    distance = speed * minutes
    divisors = [d for d in range(30, 121) if distance % d == 0 and d != speed]
    speed_back = rng.choice(divisors) if divisors else max(1, speed // 2)
    back_minutes = distance // speed_back
    return {
        "stem": f"小明从家到学校每分钟走 {speed} 米，走了 {minutes} 分钟。回家时每分钟走 {speed_back} 米，需要多少分钟？",
        "answer": f"{speed}×{minutes}={distance}（米），{distance}÷{speed_back}={back_minutes}（分钟）",
        "explanation": f"路程 = 速度×时间 = {speed}×{minutes}={distance}（米），返回时间 = 路程÷速度 = {distance}÷{speed_back}={back_minutes}（分钟）。",
        "knowledge_tags": ["行程问题"],
    }


# ---------------------------------------------------------------------------
# V12 mirror
# ---------------------------------------------------------------------------

def _mirror(
    db: Session,
    *,
    subject: str,
    content_type: str,
    grade_id: int,
    semester: str,
    unit_name: str,
    legacy_table: str,
    legacy_id: int,
    payload: dict,
    content_hash: str,
    source_note: str,
    rights_basis: str,
    status: str,
) -> None:
    code = f"SEED-{subject[0].upper()}-{legacy_table[:8]}-{content_hash[:28]}"
    row = db.query(V12Content).filter_by(content_code=code).first()
    values = {
        "subject_code": subject,
        "content_type": content_type,
        "grade_id": grade_id,
        "semester": semester,
        "unit_code": None,
        "lesson_code": None,
        "payload": payload,
        "source_file_id": None,
        "source_note": source_note,
        "rights_basis": rights_basis,
        "status": status,
        "content_hash": content_hash,
        "legacy_table": legacy_table,
        "legacy_id": legacy_id,
    }
    if row is None:
        db.add(V12Content(content_code=code, **values))
    else:
        for key, value in values.items():
            setattr(row, key, value)


# ---------------------------------------------------------------------------
# Chinese
# ---------------------------------------------------------------------------

def _seed_chinese(db: Session, grade_map: dict[int, Grade], status: str, stats: Counter) -> None:
    items = db.query(ChineseItem).all()
    by_hash = {item.content_hash: item for item in items if item.content_hash}
    by_key: dict[tuple, ChineseItem] = {}
    for item in items:
        if item.status == "published":
            by_key.setdefault((item.grade_id, item.item_type, item.content or "", item.semester or ""), item)

    def upsert(
        *,
        key: str,
        item_type: str,
        content: str,
        pinyin: str | None,
        sort_order: int,
        fields: dict,
        source_note: str,
        v12_type: str,
        payload_extra: dict | None = None,
    ) -> ChineseItem | None:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        content_hash = _hash("chinese", grade_id, semester, item_type, content, pinyin or "")
        item = by_hash.get(content_hash)
        if item is None:
            item = by_key.get((grade_id, item_type, content, semester))
            if item is not None and item.rights_basis == PROVENANCE_USER:
                stats["skipped_real"] += 1
                return None
        values = {
            "item_type": item_type,
            "grade_id": grade_id,
            "semester": semester,
            "textbook_version_id": None,
            "lesson_name": None,
            "title": fields.pop("title", content if item_type != "poem" else fields.get("title")),
            "content": content,
            "pinyin": pinyin,
            "annotation": fields.get("annotation"),
            "character_category": fields.get("character_category"),
            "radical": fields.get("radical"),
            "stroke_count": fields.get("stroke_count"),
            "structure": fields.get("structure"),
            "stroke_order": None,
            "words_json": fields.get("words_json"),
            "sort_order": sort_order,
            "dictation_prompt": fields.get("dictation_prompt"),
            "memorize_scope": fields.get("memorize_scope"),
            "prompt_mode": fields.get("prompt_mode"),
            "source_file_id": None,
            "source_note": source_note,
            "rights_basis": PROVENANCE_ORIGINAL,
            "status": status,
            "content_hash": content_hash,
            **fields,
        }
        if item is None:
            item = ChineseItem(**values)
            db.add(item)
            stats["chinese_created"] += 1
        else:
            for field, value in values.items():
                setattr(item, field, value)
            stats["chinese_updated"] += 1
        db.flush()
        by_hash[content_hash] = item
        by_key[(grade_id, item_type, content, semester)] = item
        _mirror(
            db, subject="chinese", content_type=v12_type, grade_id=grade_id,
            semester=semester, unit_name=values.get("unit_name") or _unit_name("chinese", key, item_type),
            legacy_table="chinese_items", legacy_id=item.id,
            payload={
                "title": item.title,
                "content": item.content,
                "pinyin": item.pinyin,
                "annotation": item.annotation,
                "semester": semester,
                "unit_name": values.get("unit_name"),
                **(payload_extra or {}),
            },
            content_hash=content_hash, source_note=source_note,
            rights_basis=PROVENANCE_ORIGINAL, status=status,
        )
        return item

    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        order = 0
        unit_specs = chinese_units(grade, semester)
        unit_names = [unit["unit_name"] for unit in unit_specs]
        char_total = len(c_words.CHARACTERS[key])
        word_total = len(c_words.WORDS[key])
        poem_total = len(c_reading.POEMS[key])
        prompt_total = len(c_reading.WRITING_PROMPTS[key])

        for char_index, (char, pinyin, radical, stroke_count, structure, words) in enumerate(c_words.CHARACTERS[key]):
            order += 1
            upsert(
                key=key, item_type="character", content=char, pinyin=pinyin,
                sort_order=100 + order,
                fields={
                    "title": char,
                    "annotation": f"部首：{radical}；笔画：{stroke_count}；结构：{structure}",
                    "character_category": "category_1",
                    "radical": radical,
                    "stroke_count": stroke_count,
                    "structure": structure,
                    "words_json": list(words),
                    "unit_name": _spread_unit(unit_specs, char_total, char_index),
                },
                source_note=CHINESE_SOURCE_NOTE, v12_type="生字",
                payload_extra={"radical": radical, "stroke_count": stroke_count, "structure": structure, "words": list(words)},
            )
        # Second category: currently a subset of original characters is marked for recognition.
        # Keep every character in its own unit slot; category metadata is exposed per item.

        for index, (word, pinyin, meaning, example) in enumerate(c_words.WORDS[key], start=1):
            annotation = f"释义：{meaning}；例句：{example}"
            word_unit = _spread_unit(unit_specs, word_total, index - 1)
            upsert(
                key=key, item_type="word", content=word, pinyin=pinyin,
                sort_order=200 + index,
                fields={"title": word, "annotation": annotation, "unit_name": word_unit},
                source_note=CHINESE_SOURCE_NOTE, v12_type="词语",
                payload_extra={"meaning": meaning, "example_sentence": example},
            )
            upsert(
                key=key, item_type="dictation", content=word, pinyin=pinyin,
                sort_order=300 + index,
                fields={
                    "title": word,
                    "annotation": f"看拼音写词语：{pinyin}",
                    "dictation_prompt": f"{pinyin}（{len(word)}个字）",
                    "memorize_scope": "词语",
                    "prompt_mode": "pinyin",
                    "unit_name": word_unit,
                },
                source_note=CHINESE_SOURCE_NOTE, v12_type="听写",
                payload_extra={"pinyin": pinyin},
            )

        for poem_index, poem in enumerate(c_reading.POEMS[key]):
            upsert(
                key=key, item_type="poem", content=poem["content"], pinyin=None,
                sort_order=400 + poem_index + 1,
                fields={
                    "title": poem["title"],
                    "annotation": poem["annotation"],
                    "unit_name": _spread_unit(unit_specs, poem_total, poem_index),
                },
                source_note=CHINESE_POEM_NOTE, v12_type="古诗",
            )

        acc_title, acc_words = c_reading.ACCUMULATION[key]
        upsert(
            key=key, item_type="article", content="\n".join(acc_words), pinyin=None,
            sort_order=460,
            fields={
                "title": f"日积月累：{acc_title}",
                "annotation": f"学习目标：正确朗读、背诵并积累“{acc_title}”中的词语和名句。",
                "lesson_name": acc_title,
                "unit_name": _spread_unit(unit_specs, 2, 0),
            },
            source_note=CHINESE_SOURCE_NOTE, v12_type="日积月累",
        )

        method_title, method_body = c_reading.METHOD_CARDS[key]
        upsert(
            key=key, item_type="article", content=method_body, pinyin=None,
            sort_order=470,
            fields={
                "title": method_title,
                "annotation": "原创学习方法卡：阅读与习作方法提示。",
                "lesson_name": method_title,
                "unit_name": _spread_unit(unit_specs, 2, 1),
            },
            source_note=CHINESE_SOURCE_NOTE, v12_type="方法卡",
        )

        reading = c_reading.READINGS[key]
        passage_code = f"C{key}-SEED-R01"
        passage = db.query(ReadingPassage).filter_by(passage_code=passage_code).first()
        passage_hash = _hash("chinese_reading", passage_code, reading["title"], reading["body"])
        passage_values = {
            "grade_id": grade_id,
            "subject_code": "chinese",
            "title": reading["title"],
            "body": reading["body"],
            "genre": reading.get("genre") or "记叙文",
            "difficulty": "basic",
            "semester": semester,
            "unit_name": _spread_unit(unit_specs, 1, 0),
            "source_file_id": None,
            "source_note": CHINESE_SOURCE_NOTE,
            "rights_basis": PROVENANCE_ORIGINAL,
            "status": status,
            "content_hash": passage_hash,
        }
        if passage is None:
            passage = ReadingPassage(passage_code=passage_code, **passage_values)
            db.add(passage)
            stats["chinese_readings_created"] += 1
        else:
            for field, value in passage_values.items():
                setattr(passage, field, value)
            stats["chinese_readings_updated"] += 1
        db.flush()
        for q_index, (question, answer, explanation) in enumerate(reading["questions"], start=1):
            q_row = db.query(ReadingQuestion).filter_by(passage_id=passage.id, question_no=q_index).first()
            q_values = {
                "question_type": "简答题",
                "question_text": question,
                "options_json": None,
                "answer": answer,
                "explanation": explanation,
                "points": 3,
            }
            if q_row is None:
                db.add(ReadingQuestion(passage_id=passage.id, question_no=q_index, **q_values))
            else:
                for field, value in q_values.items():
                    setattr(q_row, field, value)
        _mirror(
            db, subject="chinese", content_type="阅读文章", grade_id=grade_id,
            semester=semester, unit_name=passage_values["unit_name"],
            legacy_table="reading_passages", legacy_id=passage.id,
            payload={"title": passage.title, "body": passage.body, "genre": passage.genre, "passage_code": passage_code},
            content_hash=passage_hash, source_note=CHINESE_SOURCE_NOTE,
            rights_basis=PROVENANCE_ORIGINAL, status=status,
        )
        stats["chinese_readings_seen"] += 1

        # Supplemental original passages top each grade/semester up to >= 10.
        for slot in range(9):
            extra = supplemental.chinese_reading_supplement(slot, grade, semester)
            extra_code = f"C{key}-SEED-R{slot + 2:02d}"
            extra_row = db.query(ReadingPassage).filter_by(passage_code=extra_code).first()
            extra_hash = _hash("chinese_reading", extra_code, extra["title"], extra["body"])
            extra_values = {
                "grade_id": grade_id,
                "subject_code": "chinese",
                "title": extra["title"],
                "body": extra["body"],
                "genre": extra.get("genre") or "记叙文",
                "difficulty": "basic",
                "semester": semester,
                "unit_name": _spread_unit(unit_specs, 10, slot + 1),
                "source_file_id": None,
                "source_note": CHINESE_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": extra_hash,
            }
            if extra_row is None:
                extra_row = ReadingPassage(passage_code=extra_code, **extra_values)
                db.add(extra_row)
                stats["chinese_readings_created"] += 1
            else:
                for field, value in extra_values.items():
                    setattr(extra_row, field, value)
                stats["chinese_readings_updated"] += 1
            db.flush()
            for q_index, (question, answer, explanation) in enumerate(extra["questions"], start=1):
                q_row = db.query(ReadingQuestion).filter_by(passage_id=extra_row.id, question_no=q_index).first()
                q_values = {
                    "question_type": "简答题",
                    "question_text": question,
                    "options_json": None,
                    "answer": answer,
                    "explanation": explanation,
                    "points": 3,
                }
                if q_row is None:
                    db.add(ReadingQuestion(passage_id=extra_row.id, question_no=q_index, **q_values))
                else:
                    for field, value in q_values.items():
                        setattr(q_row, field, value)
            _mirror(
                db, subject="chinese", content_type="阅读文章", grade_id=grade_id,
                semester=semester, unit_name=extra_values["unit_name"],
                legacy_table="reading_passages", legacy_id=extra_row.id,
                payload={"title": extra_row.title, "body": extra_row.body, "genre": extra_row.genre, "passage_code": extra_code},
                content_hash=extra_hash, source_note=CHINESE_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )
            stats["chinese_readings_seen"] += 1

        for prompt_index, (genre, title, requirements, ref_words, ref_patterns) in enumerate(c_reading.WRITING_PROMPTS[key]):
            index = prompt_index + 1
            writing_hash = _hash("chinese_writing", grade_id, semester, title, requirements)
            task = db.query(WritingTask).filter_by(content_hash=writing_hash).first()
            if task is None:
                task = (
                    db.query(WritingTask)
                    .filter_by(grade_id=grade_id, subject_code="chinese", semester=semester, title_or_prompt=title)
                    .first()
                )
                if task is not None and task.rights_basis == PROVENANCE_USER:
                    stats["skipped_real"] += 1
                    continue
            task_values = {
                "grade_id": grade_id,
                "subject_code": "chinese",
                "genre": genre,
                "title_or_prompt": title,
                "requirements": requirements,
                "suggested_length": "不少于3句话" if grade <= 2 else ("不少于300字" if grade <= 4 else "不少于450字"),
                "writing_lines": 8 if grade <= 2 else 12,
                "outline_tips": f"参考词语：{ref_words}\n参考句型：{ref_patterns}",
                "rubric": None,
                "picture_prompt": ref_words,
                "semester": semester,
                "unit_name": _spread_unit(unit_specs, prompt_total, prompt_index),
                "source_file_id": None,
                "source_note": CHINESE_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": writing_hash,
            }
            if task is None:
                task = WritingTask(**task_values)
                db.add(task)
                stats["chinese_writing_created"] += 1
            else:
                for field, value in task_values.items():
                    setattr(task, field, value)
                stats["chinese_writing_updated"] += 1
            db.flush()
            _mirror(
                db, subject="chinese", content_type="作文任务", grade_id=grade_id,
                semester=semester, unit_name=task.unit_name,
                legacy_table="writing_tasks", legacy_id=task.id,
                payload={"title": title, "genre": genre, "requirements": requirements, "semester": semester, "unit_name": task.unit_name},
                content_hash=writing_hash, source_note=CHINESE_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )

        # Supplemental original writing tasks top each grade/semester up to >= 10.
        for slot in range(8):
            genre, title, requirements, ref_words, ref_patterns = supplemental.chinese_writing_supplement(slot, grade, semester)
            writing_hash = _hash("chinese_writing", grade_id, semester, title, requirements)
            task = db.query(WritingTask).filter_by(content_hash=writing_hash).first()
            if task is None:
                task = (
                    db.query(WritingTask)
                    .filter_by(grade_id=grade_id, subject_code="chinese", semester=semester, title_or_prompt=title)
                    .first()
                )
                if task is not None and task.rights_basis == PROVENANCE_USER:
                    stats["skipped_real"] += 1
                    continue
            task_values = {
                "grade_id": grade_id,
                "subject_code": "chinese",
                "genre": genre,
                "title_or_prompt": title,
                "requirements": requirements,
                "suggested_length": "不少于3句话" if grade <= 2 else ("不少于300字" if grade <= 4 else "不少于450字"),
                "writing_lines": 8 if grade <= 2 else 12,
                "outline_tips": f"参考词语：{ref_words}\n参考句型：{ref_patterns}",
                "rubric": None,
                "picture_prompt": ref_words,
                "semester": semester,
                "unit_name": _spread_unit(unit_specs, 10, slot + 2),
                "source_file_id": None,
                "source_note": CHINESE_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": writing_hash,
            }
            if task is None:
                task = WritingTask(**task_values)
                db.add(task)
                stats["chinese_writing_created"] += 1
            else:
                for field, value in task_values.items():
                    setattr(task, field, value)
                stats["chinese_writing_updated"] += 1
            db.flush()
            _mirror(
                db, subject="chinese", content_type="作文任务", grade_id=grade_id,
                semester=semester, unit_name=task.unit_name,
                legacy_table="writing_tasks", legacy_id=task.id,
                payload={"title": title, "genre": genre, "requirements": requirements, "semester": semester, "unit_name": task.unit_name},
                content_hash=writing_hash, source_note=CHINESE_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )


# ---------------------------------------------------------------------------
# English
# ---------------------------------------------------------------------------

def _seed_english(db: Session, grade_map: dict[int, Grade], status: str, stats: Counter) -> None:
    items = db.query(EnglishItem).all()
    by_hash = {item.content_hash: item for item in items if item.content_hash}
    by_key: dict[tuple, EnglishItem] = {}
    for item in items:
        if item.status == "published":
            by_key.setdefault((item.grade_id, item.item_type, item.english_text or "", item.semester or ""), item)

    def upsert_item(
        *, key: str, item_type: str, text: str, meaning: str, sort_order: int,
        phonetic: str | None = None, pos: str | None = None, example: str | None = None,
        plural: str | None = None, past: str | None = None, v12_type: str,
        unit_name: str | None = None, payload_extra: dict | None = None,
    ) -> None:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        content_hash = _hash("english", grade_id, semester, item_type, text)
        item = by_hash.get(content_hash)
        if item is None:
            item = by_key.get((grade_id, item_type, text, semester))
            if item is not None and item.rights_basis == PROVENANCE_USER:
                stats["skipped_real"] += 1
                return
        unit_name = unit_name or _unit_name("english", key, item_type)
        values = {
            "item_type": item_type,
            "grade_id": grade_id,
            "semester": semester,
            "textbook_version_id": None,
            "unit_name": unit_name,
            "english_text": text,
            "chinese_meaning": meaning,
            "phonetic": phonetic,
            "part_of_speech": pos,
            "example_sentence": example,
            "plural_form": plural,
            "past_form": past,
            "source_file_id": None,
            "source_note": ENGLISH_SOURCE_NOTE,
            "rights_basis": PROVENANCE_ORIGINAL,
            "status": status,
            "content_hash": content_hash,
        }
        if item is None:
            item = EnglishItem(**values)
            db.add(item)
            stats["english_items_created"] += 1
        else:
            for field, value in values.items():
                setattr(item, field, value)
            stats["english_items_updated"] += 1
        db.flush()
        by_hash[content_hash] = item
        by_key[(grade_id, item_type, text, semester)] = item
        _mirror(
            db, subject="english", content_type=v12_type, grade_id=grade_id,
            semester=semester, unit_name=unit_name, legacy_table="english_items",
            legacy_id=item.id,
            payload={
                "english_text": text, "meaning": meaning, "phonetic": phonetic,
                "part_of_speech": pos, "example_sentence": example,
                "plural_form": plural, "past_form": past,
                "semester": semester, "unit_name": unit_name, **(payload_extra or {}),
            },
            content_hash=content_hash, source_note=ENGLISH_SOURCE_NOTE,
            rights_basis=PROVENANCE_ORIGINAL, status=status,
        )

    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        data = english_data.ENGLISH[key]
        unit_specs = _english_units(key)
        words_total = len(data["words"])
        phrases_total = len(data["phrases"])
        sentences_total = len(data["sentences"])
        exercises_total = len(data["exercises"])
        writing_total = len(data["writing"])

        for index, word in enumerate(data["words"], start=1):
            upsert_item(
                key=key, item_type="word", text=word["word"], meaning=word["meaning"],
                sort_order=100 + index, phonetic=word.get("phonetic"),
                pos=word.get("part_of_speech"), example=word.get("example"),
                plural=word.get("plural"), past=word.get("past"), v12_type="单词",
                unit_name=_spread_unit(unit_specs, words_total, index - 1),
            )
        for index, (phrase, meaning) in enumerate(data["phrases"], start=1):
            upsert_item(
                key=key, item_type="phrase", text=phrase, meaning=meaning,
                sort_order=200 + index, v12_type="短语",
                unit_name=_spread_unit(unit_specs, phrases_total, index - 1),
            )
        for index, (sentence, meaning) in enumerate(data["sentences"], start=1):
            upsert_item(
                key=key, item_type="sentence", text=sentence, meaning=meaning,
                sort_order=300 + index, v12_type="句型",
                unit_name=_spread_unit(unit_specs, sentences_total, index - 1),
            )

        # grammar / sentence exercises
        for index, exercise in enumerate(data["exercises"], start=1):
            content_hash = _hash("english_exercise", grade_id, semester, exercise["type"], exercise["prompt"])
            row = db.query(EnglishExercise).filter_by(content_hash=content_hash).first()
            if row is None:
                row = (
                    db.query(EnglishExercise)
                    .filter_by(grade_id=grade_id, semester=semester, prompt=exercise["prompt"])
                    .first()
                )
                if row is not None and row.rights_basis == PROVENANCE_USER:
                    stats["skipped_real"] += 1
                    continue
            unit_name = _spread_unit(unit_specs, exercises_total, index - 1)
            values = {
                "grade_id": grade_id,
                "semester": semester,
                "unit_name": unit_name,
                "exercise_type": exercise["type"],
                "prompt": exercise["prompt"],
                "answer": exercise["answer"],
                "explanation": exercise["explanation"],
                "difficulty": "intermediate" if exercise.get("difficulty") == "进阶" else "basic",
                "source_file_id": None,
                "source_note": ENGLISH_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": content_hash,
            }
            if row is None:
                row = EnglishExercise(**values)
                db.add(row)
                stats["english_exercises_created"] += 1
            else:
                for field, value in values.items():
                    setattr(row, field, value)
                stats["english_exercises_updated"] += 1
            db.flush()
            _mirror(
                db, subject="english", content_type="语法", grade_id=grade_id,
                semester=semester, unit_name=unit_name, legacy_table="english_exercises",
                legacy_id=row.id,
                payload={"question_type": row.exercise_type, "question_text": row.prompt, "answer": row.answer, "explanation": row.explanation, "semester": semester, "unit_name": unit_name},
                content_hash=content_hash, source_note=ENGLISH_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )

        # Supplemental original exercises: every unit/type has >= 10 questions.
        exercise_types: list[str] = list(supplemental.CORE_EXERCISE_TYPES)
        for exercise in data["exercises"]:
            if exercise["type"] not in exercise_types:
                exercise_types.append(exercise["type"])
        for unit in unit_specs:
            for exercise_type in exercise_types:
                existing_rows = (
                    db.query(EnglishExercise)
                    .filter_by(
                        grade_id=grade_id,
                        semester=semester,
                        unit_name=unit["unit_name"],
                        exercise_type=exercise_type,
                        status="published",
                    )
                    .all()
                )
                existing_prompts = {row.prompt for row in existing_rows}
                missing = 10 - len(existing_rows)
                attempts = 0
                while missing > 0 and attempts < 60:
                    extra = supplemental.english_exercise_supplement(
                        key, exercise_type, unit["unit_no"], attempts
                    )
                    attempts += 1
                    if extra["prompt"] in existing_prompts:
                        continue
                    content_hash = _hash(
                        "english_exercise", grade_id, semester, unit["unit_name"],
                        exercise_type, extra["prompt"],
                    )
                    row = db.query(EnglishExercise).filter_by(content_hash=content_hash).first()
                    values = {
                        "grade_id": grade_id,
                        "semester": semester,
                        "unit_name": unit["unit_name"],
                        "exercise_type": exercise_type,
                        "prompt": extra["prompt"],
                        "answer": extra["answer"],
                        "explanation": extra["explanation"],
                        "difficulty": "intermediate" if extra.get("difficulty") == "进阶" else "basic",
                        "source_file_id": None,
                        "source_note": ENGLISH_SOURCE_NOTE,
                        "rights_basis": PROVENANCE_ORIGINAL,
                        "status": status,
                        "content_hash": content_hash,
                    }
                    if row is None:
                        row = EnglishExercise(**values)
                        db.add(row)
                        stats["english_exercises_created"] += 1
                    else:
                        for field, value in values.items():
                            setattr(row, field, value)
                        stats["english_exercises_updated"] += 1
                    db.flush()
                    _mirror(
                        db, subject="english", content_type="语法", grade_id=grade_id,
                        semester=semester, unit_name=unit["unit_name"],
                        legacy_table="english_exercises", legacy_id=row.id,
                        payload={"question_type": row.exercise_type, "question_text": row.prompt, "answer": row.answer, "explanation": row.explanation, "semester": semester, "unit_name": unit["unit_name"]},
                        content_hash=content_hash, source_note=ENGLISH_SOURCE_NOTE,
                        rights_basis=PROVENANCE_ORIGINAL, status=status,
                    )
                    existing_prompts.add(extra["prompt"])
                    missing -= 1

        # reading passage
        reading = data["reading"]
        passage_code = f"E{key}-SEED-R01"
        passage = db.query(ReadingPassage).filter_by(passage_code=passage_code).first()
        passage_hash = _hash("english_reading", passage_code, reading["title"], reading["body"])
        passage_values = {
            "grade_id": grade_id,
            "subject_code": "english",
            "title": reading["title"],
            "body": reading["body"],
            "genre": reading.get("genre") or "记叙文",
            "difficulty": "basic",
            "semester": semester,
            "unit_name": _spread_unit(unit_specs, 1, 0),
            "source_file_id": None,
            "source_note": ENGLISH_SOURCE_NOTE,
            "rights_basis": PROVENANCE_ORIGINAL,
            "status": status,
            "content_hash": passage_hash,
        }
        if passage is None:
            passage = ReadingPassage(passage_code=passage_code, **passage_values)
            db.add(passage)
            stats["english_readings_created"] += 1
        else:
            for field, value in passage_values.items():
                setattr(passage, field, value)
            stats["english_readings_updated"] += 1
        db.flush()
        for q_index, question in enumerate(reading["questions"], start=1):
            q_row = db.query(ReadingQuestion).filter_by(passage_id=passage.id, question_no=q_index).first()
            q_type = "选择题" if question.get("options") else "简答题"
            q_values = {
                "question_type": q_type,
                "question_text": question["question"],
                "options_json": question.get("options"),
                "answer": question["answer"],
                "explanation": question["explanation"],
                "points": 3,
            }
            if q_row is None:
                db.add(ReadingQuestion(passage_id=passage.id, question_no=q_index, **q_values))
            else:
                for field, value in q_values.items():
                    setattr(q_row, field, value)
        _mirror(
            db, subject="english", content_type="阅读文章", grade_id=grade_id,
            semester=semester, unit_name=passage_values["unit_name"],
            legacy_table="reading_passages", legacy_id=passage.id,
            payload={"title": passage.title, "body": passage.body, "genre": passage.genre, "passage_code": passage_code},
            content_hash=passage_hash, source_note=ENGLISH_SOURCE_NOTE,
            rights_basis=PROVENANCE_ORIGINAL, status=status,
        )

        # Supplemental original English passages top each grade/semester up to >= 10.
        for slot in range(9):
            extra = supplemental.english_reading_supplement(slot, grade, semester)
            extra_code = f"E{key}-SEED-R{slot + 2:02d}"
            extra_row = db.query(ReadingPassage).filter_by(passage_code=extra_code).first()
            extra_hash = _hash("english_reading", extra_code, extra["title"], extra["body"])
            extra_values = {
                "grade_id": grade_id,
                "subject_code": "english",
                "title": extra["title"],
                "body": extra["body"],
                "genre": extra.get("genre") or "记叙文",
                "difficulty": "basic",
                "semester": semester,
                "unit_name": _spread_unit(unit_specs, 10, slot + 1),
                "source_file_id": None,
                "source_note": ENGLISH_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": extra_hash,
            }
            if extra_row is None:
                extra_row = ReadingPassage(passage_code=extra_code, **extra_values)
                db.add(extra_row)
                stats["english_readings_created"] += 1
            else:
                for field, value in extra_values.items():
                    setattr(extra_row, field, value)
                stats["english_readings_updated"] += 1
            db.flush()
            for q_index, question in enumerate(extra["questions"], start=1):
                q_row = db.query(ReadingQuestion).filter_by(passage_id=extra_row.id, question_no=q_index).first()
                q_type = "选择题" if question.get("options") else "简答题"
                q_values = {
                    "question_type": q_type,
                    "question_text": question["question"],
                    "options_json": question.get("options"),
                    "answer": question["answer"],
                    "explanation": question["explanation"],
                    "points": 3,
                }
                if q_row is None:
                    db.add(ReadingQuestion(passage_id=extra_row.id, question_no=q_index, **q_values))
                else:
                    for field, value in q_values.items():
                        setattr(q_row, field, value)
            _mirror(
                db, subject="english", content_type="阅读文章", grade_id=grade_id,
                semester=semester, unit_name=extra_values["unit_name"],
                legacy_table="reading_passages", legacy_id=extra_row.id,
                payload={"title": extra_row.title, "body": extra_row.body, "genre": extra_row.genre, "passage_code": extra_code},
                content_hash=extra_hash, source_note=ENGLISH_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )

        # writing tasks
        for task_index, task_spec in enumerate(data["writing"]):
            title = task_spec["title"]
            requirements = task_spec["requirements"]
            writing_hash = _hash("english_writing", grade_id, semester, title, requirements)
            task = db.query(WritingTask).filter_by(content_hash=writing_hash).first()
            if task is None:
                task = (
                    db.query(WritingTask)
                    .filter_by(grade_id=grade_id, subject_code="english", semester=semester, title_or_prompt=title)
                    .first()
                )
                if task is not None and task.rights_basis == PROVENANCE_USER:
                    stats["skipped_real"] += 1
                    continue
            unit_name = _spread_unit(unit_specs, writing_total, task_index)
            task_values = {
                "grade_id": grade_id,
                "subject_code": "english",
                "genre": task_spec.get("genre") or "英语写作",
                "title_or_prompt": title,
                "requirements": requirements,
                "suggested_length": "不少于5句话" if grade <= 2 else ("不少于6句话" if grade <= 4 else "不少于8句话"),
                "writing_lines": task_spec.get("writing_lines") or 8,
                "outline_tips": task_spec.get("outline_tips"),
                "rubric": None,
                "picture_prompt": task_spec.get("picture_prompt"),
                "semester": semester,
                "unit_name": unit_name,
                "source_file_id": None,
                "source_note": ENGLISH_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": writing_hash,
            }
            if task is None:
                task = WritingTask(**task_values)
                db.add(task)
                stats["english_writing_created"] += 1
            else:
                for field, value in task_values.items():
                    setattr(task, field, value)
                stats["english_writing_updated"] += 1
            db.flush()
            _mirror(
                db, subject="english", content_type="写作任务", grade_id=grade_id,
                semester=semester, unit_name=unit_name, legacy_table="writing_tasks",
                legacy_id=task.id,
                payload={"title": title, "genre": task.genre, "requirements": requirements, "semester": semester, "unit_name": unit_name},
                content_hash=writing_hash, source_note=ENGLISH_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )

        # Supplemental original English writing tasks top each grade/semester up to >= 10.
        for slot in range(8):
            extra_spec = supplemental.english_writing_supplement(slot, grade, semester)
            title = extra_spec["title"]
            requirements = extra_spec["requirements"]
            writing_hash = _hash("english_writing", grade_id, semester, title, requirements)
            task = db.query(WritingTask).filter_by(content_hash=writing_hash).first()
            if task is None:
                task = (
                    db.query(WritingTask)
                    .filter_by(grade_id=grade_id, subject_code="english", semester=semester, title_or_prompt=title)
                    .first()
                )
                if task is not None and task.rights_basis == PROVENANCE_USER:
                    stats["skipped_real"] += 1
                    continue
            unit_name = _spread_unit(unit_specs, 10, slot + 2)
            task_values = {
                "grade_id": grade_id,
                "subject_code": "english",
                "genre": extra_spec.get("genre") or "英语写作",
                "title_or_prompt": title,
                "requirements": requirements,
                "suggested_length": "不少于5句话" if grade <= 2 else ("不少于6句话" if grade <= 4 else "不少于8句话"),
                "writing_lines": extra_spec.get("writing_lines") or 8,
                "outline_tips": extra_spec.get("outline_tips"),
                "rubric": None,
                "picture_prompt": extra_spec.get("picture_prompt"),
                "semester": semester,
                "unit_name": unit_name,
                "source_file_id": None,
                "source_note": ENGLISH_SOURCE_NOTE,
                "rights_basis": PROVENANCE_ORIGINAL,
                "status": status,
                "content_hash": writing_hash,
            }
            if task is None:
                task = WritingTask(**task_values)
                db.add(task)
                stats["english_writing_created"] += 1
            else:
                for field, value in task_values.items():
                    setattr(task, field, value)
                stats["english_writing_updated"] += 1
            db.flush()
            _mirror(
                db, subject="english", content_type="写作任务", grade_id=grade_id,
                semester=semester, unit_name=unit_name, legacy_table="writing_tasks",
                legacy_id=task.id,
                payload={"title": title, "genre": task.genre, "requirements": requirements, "semester": semester, "unit_name": unit_name},
                content_hash=writing_hash, source_note=ENGLISH_SOURCE_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, status=status,
            )


# ---------------------------------------------------------------------------
# Math
# ---------------------------------------------------------------------------

def _seed_math(db: Session, grade_map: dict[int, Grade], status: str, stats: Counter, source_dir: Path | None) -> None:
    items = db.query(MathWordProblem).all()
    by_hash = {item.content_hash: item for item in items if item.content_hash}
    by_stem: dict[tuple, MathWordProblem] = {}
    for item in items:
        if item.status == "published":
            by_stem.setdefault((item.grade_id, item.question_type, item.stem or ""), item)

    def upsert_problem(
        *,
        grade: int,
        semester: str,
        item: dict,
        source_note: str,
        rights_basis: str,
        sort_order: int,
        source_file_id: int | None = None,
        hash_tag: str = "math",
    ) -> None:
        grade_id = grade_map[grade].id
        tags = list(item.get("knowledge_tags") or [])
        question_type = item.get("question_type") or "应用题"
        content_hash = _hash(hash_tag, grade_id, semester, question_type, item["stem"])
        row = by_hash.get(content_hash)
        if row is None:
            row = by_stem.get((grade_id, question_type, item["stem"]))
            if row is not None and row.rights_basis == PROVENANCE_USER and rights_basis != PROVENANCE_USER:
                stats["skipped_real"] += 1
                return
        values = {
            "grade_id": grade_id,
            "semester": semester,
            "textbook_version_id": None,
            "unit_name": item.get("unit_name"),
            "knowledge_point": tags[0] if tags else None,
            "knowledge_tags": tags,
            "sort_order": sort_order,
            "options_json": item.get("options_json"),
            "question_type": question_type,
            "difficulty": item.get("difficulty") or "basic",
            "stem": item["stem"],
            "answer": item.get("answer"),
            "explanation": item.get("explanation"),
            "source_file_id": source_file_id,
            "source_note": source_note,
            "rights_basis": rights_basis,
            "status": status,
            "content_hash": content_hash,
        }
        if row is None:
            row = MathWordProblem(**values)
            db.add(row)
            stats["math_created"] += 1
        else:
            for field, value in values.items():
                setattr(row, field, value)
            stats["math_updated"] += 1
        db.flush()
        by_hash[content_hash] = row
        by_stem[(grade_id, question_type, item["stem"])] = row
        _mirror(
            db, subject="math", content_type=question_type, grade_id=grade_id,
            semester=semester, unit_name=item.get("unit_name") or "",
            legacy_table="math_word_problems", legacy_id=row.id,
            payload={
                "question_text": item["stem"], "answer_text": item.get("answer"),
                "explanation": item.get("explanation"), "question_type": question_type,
                "difficulty": row.difficulty, "knowledge_points": tags,
                "semester": semester, "unit_name": item.get("unit_name"),
            },
            content_hash=content_hash, source_note=source_note,
            rights_basis=rights_basis, status=status,
        )

    # 1) Real word problems with hand-verified answers (1A)
    if source_dir is not None:
        word_path = Path(source_dir) / math_data.REAL_WORD_PROBLEM_SOURCE
        if word_path.exists():
            word_source = _ensure_source_file(
                db, word_path, "用户提供的数学思维拓展练习（含应用题与思维题）"
            )
            for index, item in enumerate(math_data.REAL_WORD_PROBLEMS["1A"], start=1):
                upsert_problem(
                    grade=1, semester="上册", item=item,
                    source_note=f"提取自《{word_path.name}》（用户提供），答案经人工核验。",
                    rights_basis=PROVENANCE_USER, sort_order=10 + index,
                    source_file_id=word_source.id, hash_tag="math_real_wp",
                )
        else:
            stats["missing_math_pdf"] += 1

    # 2) Original word problems (all 12 semesters)
    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        for index, item in enumerate(math_data.ORIGINAL_WORD_PROBLEMS[key], start=1):
            upsert_problem(
                grade=grade, semester=semester, item=item,
                source_note=MATH_ORIGINAL_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, sort_order=1000 + index,
                hash_tag="math_orig_wp",
            )

    # 2b) Top up each grade/semester/difficulty to at least 10 original word
    # problems, cycling units so every knowledge unit has coverage.
    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        unit_names = [unit["unit_name"] for unit in MATH_UNITS[key]]
        for difficulty in ("basic", "intermediate", "advanced"):
            existing = (
                db.query(MathWordProblem)
                .filter(
                    MathWordProblem.grade_id == grade_id,
                    MathWordProblem.semester == semester,
                    MathWordProblem.difficulty == difficulty,
                    MathWordProblem.question_type != "计算练习",
                    MathWordProblem.status == "published",
                )
                .all()
            )
            have = len(existing)
            needed = max(0, 10 - have)
            if needed == 0:
                continue
            stems = {row.stem for row in existing}
            # Avoid colliding with any row of the same grade (including rows in
            # the other semester), otherwise upsert would move that row here.
            extra_stems = {
                row[0]
                for row in db.query(MathWordProblem.stem)
                .filter_by(grade_id=grade_id)
                .all()
            }
            stems |= extra_stems
            seq = 0
            added = 0
            while added < needed and seq < 600:
                item = _generate_word_problem_item(grade, key, difficulty, seq)
                seq += 1
                if item["stem"] in stems:
                    continue
                slot = have + added
                item["question_type"] = "思维综合题" if difficulty == "advanced" else "应用题"
                item["unit_name"] = unit_names[slot % len(unit_names)]
                item["difficulty"] = difficulty
                upsert_problem(
                    grade=grade, semester=semester, item=item,
                    source_note=MATH_ORIGINAL_NOTE,
                    rights_basis=PROVENANCE_ORIGINAL,
                    sort_order=1500 + slot * 10 + seq,
                    hash_tag="math_gap_wp",
                )
                stems.add(item["stem"])
                added += 1

    # 2c) Guarantee each grade/semester/unit/difficulty has at least 10
    # same-type word problems.  Existing extra questions are left untouched.
    difficulty_order = ("basic", "intermediate", "advanced")
    for key in ALL_KEYS:
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        grade_id = grade_map[grade].id
        unit_names = [unit["unit_name"] for unit in MATH_UNITS[key]]
        grade_stems = {
            row[0]
            for row in db.query(MathWordProblem.stem).filter_by(grade_id=grade_id).all()
        }
        for depth_index, difficulty in enumerate(difficulty_order):
            existing_rows = (
                db.query(MathWordProblem)
                .filter(
                    MathWordProblem.grade_id == grade_id,
                    MathWordProblem.semester == semester,
                    MathWordProblem.difficulty == difficulty,
                    MathWordProblem.question_type != "计算练习",
                    MathWordProblem.status == "published",
                )
                .all()
            )
            by_unit: dict[str, list[MathWordProblem]] = {}
            for row in existing_rows:
                by_unit.setdefault((row.unit_name or "").strip(), []).append(row)
            for unit_index, unit_name in enumerate(unit_names):
                unit_rows = by_unit.get(unit_name, [])
                type_counts = Counter(
                    (row.question_type or "应用题") for row in unit_rows
                )
                if type_counts:
                    primary_type = sorted(
                        type_counts.items(), key=lambda pair: (-pair[1], pair[0])
                    )[0][0]
                else:
                    primary_type = "思维综合题" if difficulty == "advanced" else "应用题"
                have = type_counts.get(primary_type, 0)
                needed = max(0, 10 - have)
                if needed == 0:
                    continue
                seq = 100000 * (depth_index + 1) + unit_index * 2000
                added = 0
                while added < needed and seq < 100000 * (depth_index + 2):
                    item = _generate_word_problem_item(grade, key, difficulty, seq)
                    seq += 1
                    if item["stem"] in grade_stems:
                        continue
                    item["question_type"] = primary_type
                    item["unit_name"] = unit_name
                    item["difficulty"] = difficulty
                    upsert_problem(
                        grade=grade, semester=semester, item=item,
                        source_note=MATH_ORIGINAL_NOTE,
                        rights_basis=PROVENANCE_ORIGINAL,
                        sort_order=1600 + unit_index * 100 + added,
                        hash_tag="math_unit_wp",
                    )
                    grade_stems.add(item["stem"])
                    added += 1

    # 3) Real calculations extracted from user PDFs
    if source_dir is not None:
        real_calcs = math_data.extract_real_calculations(Path(source_dir))
        source_cache: dict[Path, int] = {}
        counters: Counter = Counter()
        for record in real_calcs:
            key = f"{record['grade']}{SEMESTER_CODES[record['semester']]}"
            path: Path = record["source_path"]
            if path not in source_cache:
                source_cache[path] = _ensure_source_file(
                    db, path, "用户提供的数学计算练习 PDF（口算/脱式/混合运算）"
                ).id
            bucket = (record["grade"], record["semester"])
            counters[bucket] += 1
            if counters[bucket] > 100:
                continue
            item = {
                "stem": f"{record['expression']} =",
                "answer": record["answer"],
                "explanation": f"{record['expression']} = {record['answer']}（程序计算校验）",
                "question_type": "计算练习",
                "unit_name": record["unit_name"],
                "knowledge_tags": ["计算练习"],
                "difficulty": "basic",
            }
            upsert_problem(
                grade=record["grade"], semester=record["semester"], item=item,
                source_note=f"提取自《{path.name}》（用户提供），算式答案由程序计算校验。",
                rights_basis=PROVENANCE_USER, sort_order=2000 + counters[bucket],
                source_file_id=source_cache[path], hash_tag="math_real_calc",
            )
    else:
        stats["missing_math_dir"] += 1

    # 4) Original calculations for semesters with no text-layer worksheet
    for key, spec in math_data.ORIGINAL_CALCULATION_SPECS.items():
        grade = int(key[0])
        semester = "上册" if key.endswith("A") else "下册"
        unit_name = _unit_name("math", key, "calculation")
        for index, record in enumerate(math_data.generate_original_calculations(key), start=1):
            item = {
                "stem": f"{record['expression']} =",
                "answer": record["answer"],
                "explanation": f"{record['expression']} = {record['answer']}（程序计算校验）",
                "question_type": "计算练习",
                "unit_name": unit_name,
                "knowledge_tags": ["计算练习"],
                "difficulty": "basic",
            }
            upsert_problem(
                grade=grade, semester=semester, item=item,
                source_note=MATH_ORIGINAL_NOTE,
                rights_basis=PROVENANCE_ORIGINAL, sort_order=3000 + index,
                hash_tag="math_orig_calc",
            )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def seed_curriculum(
    db: Session,
    *,
    source_dir: Path | None = None,
    publish: bool = True,
) -> dict:
    """Seed curriculum units and three-subject content; safe to run repeatedly."""
    grades = db.query(Grade).order_by(Grade.grade_number).all()
    grade_map = {grade.grade_number: grade for grade in grades}
    missing = [number for number in range(1, 7) if number not in grade_map]
    if missing:
        raise ValueError(f"缺少年级字典：{missing}")

    status = _status(publish)
    stats: Counter = Counter()
    stats["units"] = 0
    units_before = db.query(CurriculumUnit).count()
    units = _seed_units(db, grade_map, status)
    stats["units"] = sum(len(rows) for rows in units.values())
    stats["units_before"] = units_before

    _seed_chinese(db, grade_map, status, stats)
    _seed_english(db, grade_map, status, stats)
    _seed_math(db, grade_map, status, stats, source_dir)
    _backfill_existing_units(db, grade_map)

    db.commit()
    stats["units_created"] = max(0, db.query(CurriculumUnit).count() - units_before)
    return dict(stats)
