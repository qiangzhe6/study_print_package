"""Curriculum outline for primary school (grades 1-6), three subjects.

The outline defines the shared vocabulary used by the data package, the import
service and the mini-program APIs:

* ``GRADES`` / ``SEMESTERS``
* ``MATH_UNITS`` - standard knowledge-unit sequence for grades 1-6
* ``CHINESE_UNITS`` - reading/writing/literacy units per grade band
* ``PROVENANCE_*`` - the three allowed provenance statements
"""

from __future__ import annotations

GRADES = [
    {"grade": 1, "label": "一年级"},
    {"grade": 2, "label": "二年级"},
    {"grade": 3, "label": "三年级"},
    {"grade": 4, "label": "四年级"},
    {"grade": 5, "label": "五年级"},
    {"grade": 6, "label": "六年级"},
]
GRADE_LABELS = {item["grade"]: item["label"] for item in GRADES}
SEMESTERS = ["上册", "下册"]
SEMESTER_CODES = {"上册": "A", "下册": "B"}
SUBJECTS = [
    {"code": "math", "label": "数学"},
    {"code": "chinese", "label": "语文"},
    {"code": "english", "label": "英语"},
]

PROVENANCE_USER = "用户提供"
PROVENANCE_ORIGINAL = "原创生成"
PROVENANCE_WEB = "网上搜索"

# Display labels for legacy/item content types.  ``catalog`` combines these with
# actual published rows so the mini-program always sees real counts.
CONTENT_TYPE_LABELS = {
    "math": [
        ("word_problem", "应用题与思维题"),
        ("calculation", "计算练习"),
    ],
    "chinese": [
        ("character", "生字"),
        ("word", "词语"),
        ("dictation", "听写"),
        ("poem", "古诗文"),
        ("article", "课文与积累"),
        ("reading", "阅读理解"),
        ("writing", "习作任务"),
    ],
    "english": [
        ("word", "单词"),
        ("phrase", "短语"),
        ("sentence", "句子"),
        ("exercise", "语法与句型练习"),
        ("reading", "阅读理解"),
        ("writing", "写作任务"),
    ],
}


def semester_key(grade: int, semester: str) -> str:
    """Return short key like ``1A`` for grade 1 上册, ``2B`` for 二年级下册."""
    return f"{grade}{SEMESTER_CODES[semester]}"


def code_prefix(subject: str, grade: int, semester: str) -> str:
    letter = {"math": "M", "chinese": "C", "english": "E"}[subject]
    return f"{letter}{semester_key(grade, semester)}"


# ---------------------------------------------------------------------------
# Math: knowledge units (standard primary mathematics sequence)
# ---------------------------------------------------------------------------
MATH_UNITS: dict[str, list[dict]] = {
    "1A": [
        {"unit_name": "数一数与比多少", "knowledge_points": ["10以内数数", "同样多、多些、少些"]},
        {"unit_name": "位置", "knowledge_points": ["上下前后", "左右"]},
        {"unit_name": "1~5的认识和加减法", "knowledge_points": ["数的认识", "5以内加减法", "0的认识"]},
        {"unit_name": "认识图形（一）", "knowledge_points": ["长方体、正方体、圆柱、球"]},
        {"unit_name": "6~10的认识和加减法", "knowledge_points": ["10以内数的组成", "连加连减", "加减混合"]},
        {"unit_name": "11~20各数的认识", "knowledge_points": ["数位", "10加几及相应减法"]},
        {"unit_name": "认识钟表", "knowledge_points": ["整时", "半时"]},
        {"unit_name": "20以内的进位加法", "knowledge_points": ["凑十法", "9加几、8加几"]},
        {"unit_name": "总复习", "knowledge_points": ["数与代数", "图形与几何"]},
    ],
    "1B": [
        {"unit_name": "认识图形（二）", "knowledge_points": ["平面图形", "图形拼组"]},
        {"unit_name": "20以内的退位减法", "knowledge_points": ["破十法", "十几减9、8、7、6"]},
        {"unit_name": "分类与整理", "knowledge_points": ["按单一标准分类", "简单统计表"]},
        {"unit_name": "100以内数的认识", "knowledge_points": ["数数、读数、写数", "数的顺序与大小比较", "整十数加一位数"]},
        {"unit_name": "认识人民币", "knowledge_points": ["元角分", "简单换算与购物"]},
        {"unit_name": "100以内的加法和减法（一）", "knowledge_points": ["整十数加减", "两位数加减一位数和整十数"]},
        {"unit_name": "找规律", "knowledge_points": ["图形与数字规律"]},
        {"unit_name": "总复习", "knowledge_points": ["数与代数", "综合应用"]},
    ],
    "2A": [
        {"unit_name": "长度单位", "knowledge_points": ["厘米和米", "线段", "测量"]},
        {"unit_name": "100以内的加法和减法（二）", "knowledge_points": ["两位数加两位数", "两位数减两位数", "连加连减与加减混合"]},
        {"unit_name": "角的初步认识", "knowledge_points": ["角、直角、锐角、钝角"]},
        {"unit_name": "表内乘法（一）", "knowledge_points": ["乘法的初步认识", "2~6的乘法口诀"]},
        {"unit_name": "观察物体（一）", "knowledge_points": ["从不同位置观察物体"]},
        {"unit_name": "表内乘法（二）", "knowledge_points": ["7、8、9的乘法口诀", "解决问题"]},
        {"unit_name": "认识时间", "knowledge_points": ["时和分", "几时几分"]},
        {"unit_name": "数学广角——搭配（一）", "knowledge_points": ["简单排列与组合"]},
        {"unit_name": "总复习", "knowledge_points": ["表内乘法", "解决问题"]},
    ],
    "2B": [
        {"unit_name": "数据收集整理", "knowledge_points": ["调查与记录", "简单统计表"]},
        {"unit_name": "表内除法（一）", "knowledge_points": ["平均分", "除法的初步认识", "用2~6的乘法口诀求商"]},
        {"unit_name": "图形的运动（一）", "knowledge_points": ["轴对称图形", "平移与旋转"]},
        {"unit_name": "表内除法（二）", "knowledge_points": ["用7、8、9的乘法口诀求商", "解决问题"]},
        {"unit_name": "混合运算", "knowledge_points": ["同级运算顺序", "两级运算顺序", "带括号的运算"]},
        {"unit_name": "有余数的除法", "knowledge_points": ["余数的意义", "竖式计算", "周期问题"]},
        {"unit_name": "万以内数的认识", "knowledge_points": ["千以内数", "万以内数", "近似数"]},
        {"unit_name": "克和千克", "knowledge_points": ["克和千克的认识", "质量单位换算"]},
        {"unit_name": "数学广角——推理", "knowledge_points": ["简单逻辑推理"]},
        {"unit_name": "总复习", "knowledge_points": ["表内除法", "混合运算与解决问题"]},
    ],
    "3A": [
        {"unit_name": "时、分、秒", "knowledge_points": ["秒的认识", "时间计算"]},
        {"unit_name": "万以内的加法和减法（一）", "knowledge_points": ["两位数加减两位数口算", "几百几十加减几百几十"]},
        {"unit_name": "测量", "knowledge_points": ["毫米、分米、千米", "吨的认识"]},
        {"unit_name": "万以内的加法和减法（二）", "knowledge_points": ["三位数加减三位数", "验算与估算"]},
        {"unit_name": "倍的认识", "knowledge_points": ["倍的含义", "求一个数是另一个数的几倍"]},
        {"unit_name": "多位数乘一位数", "knowledge_points": ["口算乘法", "笔算乘法", "估算与解决问题"]},
        {"unit_name": "长方形和正方形", "knowledge_points": ["四边形特征", "周长计算"]},
        {"unit_name": "分数的初步认识", "knowledge_points": ["几分之一", "几分之几", "同分母分数简单加减"]},
        {"unit_name": "数学广角——集合", "knowledge_points": ["容斥原理初步"]},
        {"unit_name": "总复习", "knowledge_points": ["数与代数", "图形与几何"]},
    ],
    "3B": [
        {"unit_name": "位置与方向（一）", "knowledge_points": ["东南西北", "简单路线图"]},
        {"unit_name": "除数是一位数的除法", "knowledge_points": ["口算除法", "笔算除法", "商中间或末尾有0"]},
        {"unit_name": "复式统计表", "knowledge_points": ["复式统计表", "简单数据分析"]},
        {"unit_name": "两位数乘两位数", "knowledge_points": ["口算乘法", "笔算乘法", "连乘与估算"]},
        {"unit_name": "面积", "knowledge_points": ["面积和面积单位", "长方形、正方形面积", "面积单位换算"]},
        {"unit_name": "年、月、日", "knowledge_points": ["平年和闰年", "24时计时法"]},
        {"unit_name": "小数的初步认识", "knowledge_points": ["认识小数", "简单小数加减法"]},
        {"unit_name": "数学广角——搭配（二）", "knowledge_points": ["排列组合", "简单推理"]},
        {"unit_name": "总复习", "knowledge_points": ["两位数乘两位数", "面积与解决问题"]},
    ],
    "4A": [
        {"unit_name": "大数的认识", "knowledge_points": ["亿以内数的认识", "数的产生与十进制", "计算工具"]},
        {"unit_name": "公顷和平方千米", "knowledge_points": ["面积单位换算"]},
        {"unit_name": "角的度量", "knowledge_points": ["线段、射线、直线", "角的分类", "量角与画角"]},
        {"unit_name": "三位数乘两位数", "knowledge_points": ["笔算乘法", "积的变化规律", "单价、数量、总价"]},
        {"unit_name": "平行四边形和梯形", "knowledge_points": ["平行与垂直", "平行四边形和梯形特征"]},
        {"unit_name": "除数是两位数的除法", "knowledge_points": ["口算除法", "笔算除法", "商的变化规律"]},
        {"unit_name": "条形统计图", "knowledge_points": ["条形统计图", "数据分析"]},
        {"unit_name": "数学广角——优化", "knowledge_points": ["沏茶问题", "烙饼问题", "田忌赛马"]},
        {"unit_name": "总复习", "knowledge_points": ["数与代数", "综合与实践"]},
    ],
    "4B": [
        {"unit_name": "四则运算", "knowledge_points": ["加减乘除的意义", "括号与运算顺序", "租船问题"]},
        {"unit_name": "观察物体（二）", "knowledge_points": ["从不同方向观察立体图形"]},
        {"unit_name": "运算定律", "knowledge_points": ["加法运算定律", "乘法运算定律", "简便计算"]},
        {"unit_name": "小数的意义和性质", "knowledge_points": ["小数的意义和读写法", "小数的性质与大小比较", "小数点移动"]},
        {"unit_name": "三角形", "knowledge_points": ["三角形特性", "三角形分类", "内角和"]},
        {"unit_name": "小数的加法和减法", "knowledge_points": ["小数加减法", "小数加减混合运算"]},
        {"unit_name": "图形的运动（二）", "knowledge_points": ["轴对称", "平移"]},
        {"unit_name": "平均数与条形统计图", "knowledge_points": ["平均数", "复式条形统计图"]},
        {"unit_name": "数学广角——鸡兔同笼", "knowledge_points": ["假设法解决问题"]},
        {"unit_name": "总复习", "knowledge_points": ["运算定律", "小数与几何"]},
    ],
    "5A": [
        {"unit_name": "小数乘法", "knowledge_points": ["小数乘整数", "小数乘小数", "积的近似数", "分段计费"]},
        {"unit_name": "位置", "knowledge_points": ["用数对确定位置"]},
        {"unit_name": "小数除法", "knowledge_points": ["除数是整数的小数除法", "一个数除以小数", "循环小数", "解决问题"]},
        {"unit_name": "可能性", "knowledge_points": ["事件发生的可能性", "可能性大小"]},
        {"unit_name": "简易方程", "knowledge_points": ["用字母表示数", "方程的意义", "解方程", "实际问题与方程"]},
        {"unit_name": "多边形的面积", "knowledge_points": ["平行四边形面积", "三角形面积", "梯形面积", "组合图形面积"]},
        {"unit_name": "数学广角——植树问题", "knowledge_points": ["两端都栽", "两端不栽", "封闭图形植树"]},
        {"unit_name": "总复习", "knowledge_points": ["小数乘除法", "方程与几何"]},
    ],
    "5B": [
        {"unit_name": "观察物体（三）", "knowledge_points": ["根据视图还原立体图形"]},
        {"unit_name": "因数与倍数", "knowledge_points": ["因数与倍数", "2、5、3的倍数特征", "质数与合数"]},
        {"unit_name": "长方体和正方体", "knowledge_points": ["特征与表面积", "体积与体积单位", "容积"]},
        {"unit_name": "分数的意义和性质", "knowledge_points": ["分数的意义", "真分数与假分数", "约分与通分", "分数和小数互化"]},
        {"unit_name": "图形的运动（三）", "knowledge_points": ["旋转", "图形变换"]},
        {"unit_name": "分数的加法和减法", "knowledge_points": ["同分母分数加减法", "异分母分数加减法", "分数加减混合运算"]},
        {"unit_name": "折线统计图", "knowledge_points": ["单式折线统计图", "复式折线统计图"]},
        {"unit_name": "数学广角——找次品", "knowledge_points": ["优化策略"]},
        {"unit_name": "总复习", "knowledge_points": ["因数与倍数", "分数与几何"]},
    ],
    "6A": [
        {"unit_name": "分数乘法", "knowledge_points": ["分数乘整数", "分数乘分数", "问题解决"]},
        {"unit_name": "位置与方向（二）", "knowledge_points": ["用方向和距离确定位置", "描述路线图"]},
        {"unit_name": "分数除法", "knowledge_points": ["倒数的认识", "分数除法", "问题解决"]},
        {"unit_name": "比", "knowledge_points": ["比的意义", "比的基本性质", "按比分配"]},
        {"unit_name": "圆", "knowledge_points": ["圆的认识", "圆的周长", "圆的面积", "扇形"]},
        {"unit_name": "百分数（一）", "knowledge_points": ["百分数的意义", "百分数与小数、分数互化", "百分数应用"]},
        {"unit_name": "扇形统计图", "knowledge_points": ["扇形统计图", "统计图选择"]},
        {"unit_name": "数学广角——数与形", "knowledge_points": ["数与形的规律"]},
        {"unit_name": "总复习", "knowledge_points": ["分数与百分数", "圆与统计"]},
    ],
    "6B": [
        {"unit_name": "负数", "knowledge_points": ["负数的意义", "数轴上的正负数"]},
        {"unit_name": "百分数（二）", "knowledge_points": ["折扣", "成数", "税率与利率"]},
        {"unit_name": "圆柱与圆锥", "knowledge_points": ["圆柱表面积", "圆柱体积", "圆锥体积"]},
        {"unit_name": "比例", "knowledge_points": ["比例的意义和基本性质", "正比例和反比例", "比例尺", "图形的放大与缩小"]},
        {"unit_name": "数学广角——鸽巢问题", "knowledge_points": ["抽屉原理"]},
        {"unit_name": "整理和复习", "knowledge_points": ["数与代数", "图形与几何", "统计与概率", "综合与实践"]},
    ],
}

# ---------------------------------------------------------------------------
# Chinese: band-based units (content files assign concrete unit names)
# ---------------------------------------------------------------------------
CHINESE_UNITS_BY_BAND: dict[str, list[dict]] = {
    "lower": [
        {"unit_name": "识字与写字", "theme": "认字识字、笔画笔顺与规范书写", "knowledge_points": ["汉语拼音", "一类字与二类字", "笔顺规则"]},
        {"unit_name": "词语与朗读", "theme": "词语积累与正确流利朗读", "knowledge_points": ["组词", "看拼音写词语", "朗读停顿"]},
        {"unit_name": "阅读与古诗", "theme": "短文阅读与古诗诵读", "knowledge_points": ["提取信息", "朗读背诵", "古诗积累"]},
        {"unit_name": "写话与表达", "theme": "看图写话与生活表达", "knowledge_points": ["观察图画", "写完整句子", "标点符号"]},
    ],
    "middle": [
        {"unit_name": "字词积累", "theme": "字词理解、辨析与运用", "knowledge_points": ["形近字", "词语搭配", "日积月累"]},
        {"unit_name": "古诗文诵读", "theme": "古诗文积累与理解", "knowledge_points": ["古诗背诵", "诗意理解", "传统文化"]},
        {"unit_name": "阅读理解", "theme": "课内与课外阅读", "knowledge_points": ["概括主要内容", "抓住关键词句", "体会思想感情"]},
        {"unit_name": "习作与表达", "theme": "记叙与想象表达", "knowledge_points": ["写清楚一件事", "细节描写", "修改习作"]},
    ],
    "upper": [
        {"unit_name": "字词与积累", "theme": "字词句段积累与运用", "knowledge_points": ["词语理解", "病句修改", "日积月累"]},
        {"unit_name": "古诗文诵读", "theme": "古诗词与文言经典", "knowledge_points": ["诗词赏析", "文言常识", "背诵默写"]},
        {"unit_name": "阅读理解", "theme": "整本书阅读与思辨阅读", "knowledge_points": ["把握文章主旨", "体会表达方法", "评价与质疑"]},
        {"unit_name": "习作与表达", "theme": "写人记事、想象与实用表达", "knowledge_points": ["围绕中心选材", "详略得当", "表达真情实感"]},
    ],
}


def chinese_band(grade: int) -> str:
    if grade <= 2:
        return "lower"
    if grade <= 4:
        return "middle"
    return "upper"


def chinese_unit_count(grade: int, semester: str | None = "上册") -> int:
    """Number of textbook units per semester (人教/统编版 primary Chinese)."""
    return 6 if grade == 6 and semester == "下册" else 8


def english_unit_count(grade: int, semester: str | None = "上册") -> int:
    """Number of textbook units per semester (人教PEP primary English)."""
    return 4 if grade == 6 and semester == "下册" else 6


_CN_UNIT_NUMERALS = {
    1: "一", 2: "二", 3: "三", 4: "四", 5: "五",
    6: "六", 7: "七", 8: "八", 9: "九", 10: "十",
}


def chinese_unit_label(unit_no: int) -> str:
    return f"第{_CN_UNIT_NUMERALS.get(unit_no, unit_no)}单元"


def chinese_units(grade: int, semester: str | None = "上册") -> list[dict]:
    """Numbered 人教版 semester units with band-level original theme hints.

    Unit numbers follow the textbook structure; themes and knowledge points are
    original curriculum summaries (never claimed to be textbook excerpts).
    """
    band_units = CHINESE_UNITS_BY_BAND[chinese_band(grade)]
    count = chinese_unit_count(grade, semester)
    units: list[dict] = []
    for index in range(1, count + 1):
        base = band_units[(index - 1) % len(band_units)]
        units.append(
            {
                "unit_no": index,
                "unit_name": chinese_unit_label(index),
                "theme": base["theme"],
                "knowledge_points": base["knowledge_points"],
            }
        )
    return units


def provenance_type(rights_basis: str | None) -> str:
    """Classify legacy/new rights values into the three canonical source types."""
    text = (rights_basis or "").strip()
    if not text:
        return ""
    if "用户提供" in text or text.startswith("用户"):
        return PROVENANCE_USER
    if "网上" in text or "搜索" in text or "网络" in text:
        return PROVENANCE_WEB
    if "原创" in text or "生成" in text or "自编" in text:
        return PROVENANCE_ORIGINAL
    return "授权资料"


def is_allowed_provenance(value: str | None) -> bool:
    return (value or "").strip() in {PROVENANCE_USER, PROVENANCE_ORIGINAL, PROVENANCE_WEB}


_ENGLISH_WRITING_GENRES = {
    "单词书写",
    "句子仿写",
    "字母与单词书写",
    "情景对话写作",
    "看图写句子",
    "英语写作",
}


def is_english_writing(subject_code: str | None, genre: str | None) -> bool:
    """Classify a writing task as English, including legacy rows without subject_code."""
    code = (subject_code or "").strip().lower()
    if code == "english":
        return True
    if code == "chinese":
        return False
    text = (genre or "").strip()
    return text in _ENGLISH_WRITING_GENRES or "英语" in text or "字母" in text
