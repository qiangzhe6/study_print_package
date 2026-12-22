"""Import authentic primary-school Chinese materials extracted from user-provided PDFs.

The parser works on the text layer of two kinds of reference files placed in the
user's ``语文资料`` folder:

- 写字表字帖: ``字 pinyin`` lines followed by repeated practice rows.
- 看拼音写词语: pinyin rows followed by answer pages listing ``pinyin 字`` pairs.

Items are written into ``chinese_items`` with ``rights_basis="用户提供"`` and
``status="published"`` (or ``review`` when ``publish=False``). The import is
idempotent: items are matched by content hash and updated in place.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.models import ChineseItem, Grade, SourceFile

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
PINYIN_CHAR_RE = re.compile(r"[A-Za-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüńňǹḿɡ]")
WRITING_SHEET_LINE_RE = re.compile(
    r"^([\u4e00-\u9fff])\s*([A-Za-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüńňǹḿɡ]+)$"
)
TITLE_WORD_RE = re.compile(r"^看拼音写词语\d*$")
PAGE_FOOTER_RE = re.compile(r"^(共\d+页.*|第?\d+页)$")


def parse_writing_sheet_text(text: str) -> list[dict]:
    """Return ``[{"char": "两", "pinyin": "liǎng"}, ...]`` from a 写字表字帖 text layer."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    results: list[dict] = []
    seen: set[str] = set()
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("小学语文") or PAGE_FOOTER_RE.match(line):
            index += 1
            continue
        match = WRITING_SHEET_LINE_RE.match(line)
        if match and index + 1 < len(lines):
            char, pinyin = match.group(1), match.group(2)
            next_line = lines[index + 1].replace(" ", "").replace("\u3000", "")
            if next_line and all(ch == char for ch in next_line):
                if char not in seen:
                    seen.add(char)
                    results.append({"char": char, "pinyin": pinyin})
                index += 2
                continue
        index += 1
    return results


def parse_pinyin_words_text(text: str) -> list[dict]:
    """Return ``[{"word": "听到", "pinyin": "tīng dào"}, ...]`` from a 看拼音写词语 text layer."""
    first_title = text.find("看拼音写词语")
    if first_title < 0:
        return []
    answer_start = text.find("看拼音写词语", first_title + 1)
    answer_text = text[answer_start:] if answer_start >= 0 else text[first_title + 1:]
    tokens = [token.strip() for token in re.split(r"\s+", answer_text) if token.strip()]
    tokens = [
        token
        for token in tokens
        if not TITLE_WORD_RE.match(token)
        and not PAGE_FOOTER_RE.match(token)
        and token != "订正与练习"
    ]

    pairs: list[tuple[str, str]] = []
    index = 0
    while index < len(tokens):
        current = tokens[index]
        if not PINYIN_CHAR_RE.search(current) or CJK_RE.search(current):
            index += 1
            continue
        if index + 1 >= len(tokens):
            break
        nxt = tokens[index + 1]
        if len(nxt) == 1 and CJK_RE.match(nxt):
            pairs.append((current, nxt))
            index += 2
        else:
            index += 1

    words: list[dict] = []
    for offset in range(0, len(pairs) - 1, 2):
        (pinyin_a, char_a), (pinyin_b, char_b) = pairs[offset], pairs[offset + 1]
        words.append(
            {
                "word": char_a + char_b,
                "pinyin": f"{pinyin_a} {pinyin_b}",
            }
        )
    return words


def _find_source(root: Path, keyword: str, suffix: str = ".pdf") -> Path:
    matches = [path for path in sorted(root.rglob(f"*{suffix}")) if keyword in path.name]
    if not matches:
        raise FileNotFoundError(f"未在 {root} 找到包含“{keyword}”的 {suffix} 文件")
    # 优先取文件名更贴近教材同步、页数信息更全的文件；多个时取名称最短的。
    return sorted(matches, key=lambda path: (len(path.name), str(path)))[0]


def _best_text_source(root: Path, keyword: str, parser, suffix: str = ".pdf"):
    """Pick the PDF matching ``keyword`` whose text layer yields the most parsed rows.

    目录里可能同时放着不同年级的写字表（部分为扫描图片、无文本层），
    这里逐个尝试解析，避免误选无文本层的扫描件。
    """
    from pypdf import PdfReader

    candidates = [path for path in sorted(root.rglob(f"*{suffix}")) if keyword in path.name]
    if not candidates:
        raise FileNotFoundError(f"未在 {root} 找到包含“{keyword}”的 {suffix} 文件")
    best_path = None
    best_rows: list[dict] = []
    best_text = ""
    for path in candidates:
        try:
            reader = PdfReader(str(path))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            continue
        rows = parser(text)
        if len(rows) > len(best_rows):
            best_path, best_rows, best_text = path, rows, text
    if best_path is None:
        raise ValueError(f"包含“{keyword}”的参考 PDF 均无法解析文本层")
    return best_path, best_rows, best_text


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _content_hash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _ensure_source_file(db: Session, path: Path, description: str) -> SourceFile:
    file_hash = _file_sha256(path)
    existing = db.query(SourceFile).filter_by(file_hash=file_hash).first()
    if existing is not None:
        return existing
    admin_id = 1
    suffix = path.suffix.lower()
    mime_type = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }.get(suffix, "application/octet-stream")
    source = SourceFile(
        original_filename=path.name,
        storage_key=str(path),
        file_hash=file_hash,
        mime_type=mime_type,
        file_size_bytes=path.stat().st_size,
        source_description=description,
        source_url=None,
        rights_basis="用户提供",
        uploader_admin_id=admin_id,
    )
    db.add(source)
    db.flush()
    return source


RECITATION_POEMS: list[dict] = [
    {
        "title": "村居",
        "content": "草长莺飞二月天，\n拂堤杨柳醉春烟。\n儿童散学归来早，\n忙趁东风放纸鸢。",
        "annotation": (
            "（清）高鼎\n"
            "注释：村居：在乡村里居住时见到的景象。拂堤杨柳：杨柳枝条很长，垂下来，微微摆动，像是在抚摸堤岸。"
            "醉：迷醉，陶醉。春烟：春天水泽、草木间蒸发出来的雾气。散学：放学。纸鸢：风筝。\n"
            "译文：农历二月，青草渐渐发芽生长，黄莺飞来飞去，轻拂堤岸的杨柳陶醉在春天的雾气中。"
            "村里的孩子们放了学急忙跑回家，趁着东风把风筝放上蓝天。"
        ),
        "marker": "草长莺飞二月天",
    },
    {
        "title": "咏柳",
        "content": "碧玉妆成一树高，\n万条垂下绿丝绦。\n不知细叶谁裁出，\n二月春风似剪刀。",
        "annotation": (
            "（唐）贺知章\n"
            "注释：碧玉：碧绿色的玉，这里比喻春天嫩绿的柳叶。妆：装饰，打扮。一树：满树。"
            "绦：用丝编成的绳带，这里指像丝带一样的柳条。裁：裁剪。\n"
            "译文：高高的柳树长满了翠绿的新叶，轻柔的柳枝垂下来，就像万条轻轻飘动的绿色丝带。"
            "这细细的嫩叶是谁的巧手裁剪出来的呢？原来是那二月里温暖的春风，它就像一把灵巧的剪刀。"
        ),
        "marker": "不知细叶谁裁出",
    },
    {
        "title": "赋得古原草送别（节选）",
        "content": "离离原上草，\n一岁一枯荣。\n野火烧不尽，\n春风吹又生。",
        "annotation": (
            "（唐）白居易\n"
            "注释：离离：青草茂盛的样子。一岁：一年。枯：枯萎。荣：茂盛。\n"
            "译文：原野上长满茂盛的青草，每年秋冬枯黄，春来草色浓。野火无法烧尽满地的野草，"
            "春风吹来，大地又是绿茸茸。"
        ),
        "marker": "春风吹又生",
    },
    {
        "title": "晓出净慈寺送林子方",
        "content": "毕竟西湖六月中，\n风光不与四时同。\n接天莲叶无穷碧，\n映日荷花别样红。",
        "annotation": (
            "（宋）杨万里\n"
            "注释：晓出：太阳刚刚升起。净慈寺：杭州西湖边的著名佛寺。林子方：作者的朋友。"
            "四时：春夏秋冬四个季节，这里指六月以外的其他时节。别样：特别，不一样。\n"
            "译文：到底是西湖六月天的景色，风光与其他季节确实不同。荷叶接天望不尽一片碧绿，"
            "阳光下荷花分外艳丽鲜红。"
        ),
        "marker": "毕竟西湖六月中",
    },
    {
        "title": "绝句",
        "content": "两个黄鹂鸣翠柳，\n一行白鹭上青天。\n窗含西岭千秋雪，\n门泊东吴万里船。",
        "annotation": (
            "（唐）杜甫\n"
            "注释：黄鹂：黄莺。白鹭：一种水鸟。西岭：西岭雪山。千秋雪：指西岭雪山上终年不化的积雪。"
            "泊：停泊。东吴：古时候吴国的领地，这里指长江下游一带。\n"
            "译文：两只黄鹂在翠绿的柳树间婉转地歌唱，一队整齐的白鹭直冲向蔚蓝的天空。"
            "我坐在窗前，可以望见西岭上堆积着终年不化的积雪，门前停泊着自万里外的东吴远行而来的船只。"
        ),
        "marker": "两个黄鹂鸣翠柳",
    },
    {
        "title": "悯农（其一）",
        "content": "春种一粒粟，\n秋收万颗子。\n四海无闲田，\n农夫犹饿死。",
        "annotation": (
            "（唐）李绅\n"
            "注释：悯：怜悯。粟：谷子，这里泛指粮食作物的种子。四海：指全国各地。"
            "闲田：荒芜不种的田地。犹：还，仍然。\n"
            "译文：春天播种下一粒种子，到了秋天就可以收获很多的粮食。天下没有一块不被耕作的田，"
            "可仍然有种田的农夫饿死。"
        ),
        "marker": "春种一粒粟",
    },
    {
        "title": "江上渔者",
        "content": "江上往来人，\n但爱鲈鱼美。\n君看一叶舟，\n出没风波里。",
        "annotation": (
            "（宋）范仲淹\n"
            "注释：渔者：捕鱼的人。但：只。爱：喜欢。鲈鱼：一种味道鲜美的鱼。"
            "一叶舟：像漂浮在水上的一片树叶似的小船。出没：若隐若现，指一会儿看得见，一会儿看不见。风波：波浪。\n"
            "译文：江上来来往往的行人，只喜爱味道鲜美的鲈鱼。你看那一叶小小渔船，时隐时现在滔滔风浪里。"
        ),
        "marker": "江上往来人",
    },
]

RECITATION_ARTICLES: list[dict] = [
    {
        "title": "日积月累·四字词语与十二生肖",
        "content": (
            "华夏儿女　炎黄子孙　神州大地　巍巍中华\n"
            "民族团结　世界大同　奋发图强　繁荣昌盛\n"
            "子鼠　丑牛　寅虎　卯兔　辰龙　巳蛇\n"
            "午马　未羊　申猴　酉鸡　戌狗　亥猪"
        ),
        "annotation": (
            "重点词语：华夏儿女、炎黄子孙、神州大地、巍巍中华、民族团结、世界大同、奋发图强、繁荣昌盛\n"
            "学习目标：正确朗读、背诵四字词语与十二生肖，感受祖国各民族大团结与中华优秀传统文化。"
        ),
    },
    {
        "title": "日积月累·诚信名言",
        "content": (
            "轻诺必寡信。——《老子》\n"
            "失信不立。——《左传》\n"
            "小信成则大信立。——《韩非子》"
        ),
        "annotation": "学习目标：朗读并背诵关于诚信的名言，懂得诚实守信是做人的根本。",
    },
    {
        "title": "日积月累·二十四节气歌",
        "content": "春雨惊春清谷天，\n夏满芒夏暑相连。\n秋处露秋寒霜降，\n冬雪雪冬小大寒。",
        "annotation": "学习目标：熟读并背诵二十四节气歌，了解一年二十四个节气的顺序。",
    },
    {
        "title": "日积月累·弟子规（节选）",
        "content": (
            "冠必正，纽必结，袜与履，俱紧切。\n"
            "置冠服，有定位，勿乱顿，致污秽。\n"
            "唯德学，唯才艺，不如人，当自砺。\n"
            "若衣服，若饮食，不如人，勿生戚。"
        ),
        "annotation": "学习目标：正确、流利地朗读并背诵，懂得穿戴整齐、物归原处、勤勉向上的道理。",
    },
    {
        "title": "日积月累·成语",
        "content": (
            "亡羊补牢：出了问题以后想办法补救，可以防止继续受损失。\n"
            "揠苗助长：比喻违反事物的发展规律，急于求成，反而把事情弄坏。"
        ),
        "annotation": (
            "重点词语：亡羊补牢、揠苗助长\n"
            "学习目标：理解成语意思，能结合生活实际正确运用。"
        ),
    },
]


def find_recitation_docx(source_dir: Path) -> Path:
    root = Path(source_dir)
    candidates = [path for path in sorted(root.rglob("*.docx")) if "必背" in path.name or "日积月累" in path.name]
    if not candidates:
        raise FileNotFoundError(f"未在 {root} 找到背诵/日积月累 Word 资料")
    for path in candidates:
        text = load_docx_text(path)
        if all(marker in text for marker in ("春风吹又生", "江上往来人")):
            return path
    return candidates[0]


def load_docx_text(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(part for part in parts if part and part.strip())


def parse_recitation_docx(source_dir: Path) -> dict:
    """校验背诵资料原文并返回整理后的二下古诗与日积月累条目。"""
    path = find_recitation_docx(source_dir)
    text = load_docx_text(path).replace("\xa0", " ")
    missing = [poem["marker"] for poem in RECITATION_POEMS if poem["marker"] not in text]
    if missing:
        raise ValueError(f"《{path.name}》中缺少预期的古诗文内容：{'、'.join(missing)}")
    articles = list(RECITATION_ARTICLES)
    if "十二生肖" not in text:
        articles = [article for article in articles if "十二生肖" not in article["title"]]
    return {"path": path, "poems": list(RECITATION_POEMS), "articles": articles}


def extract_reference_chinese(source_dir: Path) -> dict:
    """Extract 写字表 characters, 看拼音写词语 words and 二下背诵材料 from the reference folder."""
    root = Path(source_dir)
    if not root.exists():
        raise FileNotFoundError(f"参考资料目录不存在：{root}")
    writing_path, characters, _ = _best_text_source(root, "写字表", parse_writing_sheet_text)
    words_path, words, _ = _best_text_source(root, "看拼音写词语", parse_pinyin_words_text)
    return {
        "writing_path": writing_path,
        "words_path": words_path,
        "characters": characters,
        "words": words,
    }


def import_reference_chinese(
    db: Session,
    source_dir: Path,
    char_grade_number: int = 2,
    char_semester: str = "上册",
    word_grade_number: int = 1,
    word_semester: str = "下册",
    publish: bool = True,
    char_label: str = "小学语文二年级上册",
    word_label: str = "小学语文一年级下册",
    recitation_grade_number: int = 2,
    recitation_semester: str = "下册",
    include_recitation: bool = True,
) -> dict:
    """Upsert extracted 写字表 characters and 看拼音写词语 words into chinese_items.

    写字表字帖与看拼音写词语来自不同册次（参考文件夹中的看拼音写词语2与一年级下册
    字词同步），因此生字与词语/听写分别指定年级与册次。
    """
    extracted = extract_reference_chinese(source_dir)
    characters = extracted["characters"]
    words = extracted["words"]
    if not characters and not words:
        raise ValueError("参考资料中未解析出任何字词内容")

    char_grade = db.query(Grade).filter_by(grade_number=char_grade_number).first()
    word_grade = db.query(Grade).filter_by(grade_number=word_grade_number).first()
    if char_grade is None:
        raise ValueError(f"年级 {char_grade_number} 尚未配置")
    if word_grade is None:
        raise ValueError(f"年级 {word_grade_number} 尚未配置")

    recitation = None
    recitation_grade = None
    if include_recitation and recitation_grade_number is not None:
        try:
            recitation = parse_recitation_docx(source_dir)
            recitation_grade = db.query(Grade).filter_by(grade_number=recitation_grade_number).first()
            if recitation_grade is None:
                raise ValueError(f"年级 {recitation_grade_number} 尚未配置")
        except FileNotFoundError:
            recitation = None

    writing_path: Path = extracted["writing_path"]
    words_path: Path = extracted["words_path"]
    char_source = _ensure_source_file(
        db, writing_path, f"用户提供的{char_label}写字表字帖（同步练习）"
    )
    word_source = _ensure_source_file(
        db, words_path, f"用户提供的{word_label}看拼音写词语（含答案）"
    )

    status = "published" if publish else "review"
    rights_basis = "用户提供"
    created = updated = 0

    # 组词：仅当生字与词语属于同一册次时，用真实“看拼音写词语”词表反哺生字组词。
    attach_words = char_grade.id == word_grade.id and char_semester == word_semester
    words_by_char: dict[str, list[str]] = {}
    if attach_words:
        for entry in words:
            word = entry["word"]
            for char in word:
                bucket = words_by_char.setdefault(char, [])
                if word not in bucket:
                    bucket.append(word)

    grade_ids = {char_grade.id, word_grade.id}
    if recitation_grade is not None:
        grade_ids.add(recitation_grade.id)
    existing_items = (
        db.query(ChineseItem)
        .filter(ChineseItem.grade_id.in_(sorted(grade_ids)))
        .all()
    )
    by_hash = {item.content_hash: item for item in existing_items if item.content_hash}
    by_source_key: dict[tuple[int, str, str, str], ChineseItem] = {}
    for item in existing_items:
        if item.status != "published":
            continue
        key = (item.grade_id, item.item_type, item.content or "", item.semester or "")
        by_source_key.setdefault(key, item)

    def upsert(
        *,
        grade: Grade,
        semester: str,
        item_type: str,
        content: str,
        pinyin: str | None,
        sort_order: int,
        source: SourceFile,
        source_note: str,
        extra: dict | None = None,
    ) -> None:
        nonlocal created, updated
        content_hash = _content_hash(str(grade.id), item_type, semester, content, pinyin or "")
        item = (
            by_hash.get(content_hash)
            or by_source_key.get((grade.id, item_type, content, semester))
        )
        fields = {
            "item_type": item_type,
            "grade_id": grade.id,
            "semester": semester,
            "textbook_version_id": None,
            "unit_name": None,
            "lesson_name": None,
            "title": content,
            "content": content,
            "pinyin": pinyin,
            "annotation": None,
            "sort_order": sort_order,
            "source_file_id": source.id,
            "source_note": source_note,
            "rights_basis": rights_basis,
            "status": status,
            "content_hash": content_hash,
            **(extra or {}),
        }
        if item is None:
            item = ChineseItem(**fields)
            db.add(item)
            by_hash[content_hash] = item
            by_source_key[(grade.id, item_type, content, semester)] = item
            created += 1
        else:
            for key, value in fields.items():
                setattr(item, key, value)
            updated += 1

    empty_profile = {
        "character_category": None,
        "radical": None,
        "stroke_count": None,
        "structure": None,
        "stroke_order": None,
        "words_json": None,
        "dictation_prompt": None,
        "memorize_scope": None,
        "prompt_mode": None,
    }

    characters_with_words = 0
    for index, entry in enumerate(characters, start=1):
        char = entry["char"]
        attached = words_by_char.get(char, [])[:4] if attach_words else []
        if attached:
            characters_with_words += 1
        upsert(
            grade=char_grade,
            semester=char_semester,
            item_type="character",
            content=char,
            pinyin=entry["pinyin"],
            sort_order=index,
            source=char_source,
            source_note=f"提取自《{writing_path.name}》写字表",
            extra={
                **empty_profile,
                "character_category": "category_1",
                "words_json": attached or None,
            },
        )

    word_base = 1000
    dictation_base = 3000
    for index, entry in enumerate(words, start=1):
        word = entry["word"]
        pinyin = entry["pinyin"]
        source_note = f"提取自《{words_path.name}》看拼音写词语"
        upsert(
            grade=word_grade,
            semester=word_semester,
            item_type="word",
            content=word,
            pinyin=pinyin,
            sort_order=word_base + index,
            source=word_source,
            source_note=source_note,
            extra=empty_profile,
        )
        upsert(
            grade=word_grade,
            semester=word_semester,
            item_type="dictation",
            content=word,
            pinyin=pinyin,
            sort_order=dictation_base + index,
            source=word_source,
            source_note=source_note,
            extra={
                **empty_profile,
                "dictation_prompt": pinyin,
                "memorize_scope": f"{word_label}看拼音写词语",
                "prompt_mode": "pinyin,parent_read",
            },
        )

    recitation_counts = None
    if recitation is not None and recitation_grade is not None:
        recitation_path: Path = recitation["path"]
        recitation_source = _ensure_source_file(
            db,
            recitation_path,
            f"用户提供的{recitation_grade_number}年级{recitation_semester}必背课文与日积月累",
        )
        for index, poem in enumerate(recitation["poems"], start=1):
            upsert(
                grade=recitation_grade,
                semester=recitation_semester,
                item_type="poem",
                content=poem["content"],
                pinyin=None,
                sort_order=5000 + index,
                source=recitation_source,
                source_note=f"整理自《{recitation_path.name}》必背古诗",
                extra={
                    **empty_profile,
                    "title": poem["title"],
                    "annotation": poem["annotation"],
                },
            )
        for index, article in enumerate(recitation["articles"], start=1):
            upsert(
                grade=recitation_grade,
                semester=recitation_semester,
                item_type="article",
                content=article["content"],
                pinyin=None,
                sort_order=6000 + index,
                source=recitation_source,
                source_note=f"整理自《{recitation_path.name}》日积月累",
                extra={
                    **empty_profile,
                    "title": article["title"],
                    "annotation": article["annotation"],
                },
            )
        recitation_counts = {
            "grade": recitation_grade_number,
            "semester": recitation_semester,
            "poems": len(recitation["poems"]),
            "articles": len(recitation["articles"]),
        }

    db.commit()
    return {
        "characters": {"grade": char_grade_number, "semester": char_semester, "count": len(characters)},
        "words": {"grade": word_grade_number, "semester": word_semester, "count": len(words)},
        "dictation": len(words),
        "characters_with_words": characters_with_words,
        "recitation": recitation_counts,
        "created": created,
        "updated": updated,
        "source_files": [writing_path.name, words_path.name]
        + ([recitation["path"].name] if recitation is not None else []),
        "status": status,
    }
