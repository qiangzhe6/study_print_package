from app.services.reference_import import parse_pinyin_words_text, parse_writing_sheet_text


def test_parse_writing_sheet_text_extracts_characters_and_pinyin():
    text = """
小学语文二年级上册写字表练字帖
两 liǎng
两 两 两 两
哪 nǎ
哪 哪 哪 哪
第 1 页
小学语文二年级上册写字表练字帖
傍bàng
傍 傍 傍 傍
"""
    assert parse_writing_sheet_text(text) == [
        {"char": "两", "pinyin": "liǎng"},
        {"char": "哪", "pinyin": "nǎ"},
        {"char": "傍", "pinyin": "bàng"},
    ]


def test_parse_recitation_docx_validates_source_and_returns_poems_and_articles(tmp_path):
    import docx

    from app.services.reference_import import RECITATION_POEMS, parse_recitation_docx

    document = docx.Document()
    for marker in [poem["marker"] for poem in RECITATION_POEMS] + ["十二生肖"]:
        document.add_paragraph(f"……{marker}……")
    path = tmp_path / "二下必背课文＋日积月累.docx"
    document.save(str(path))

    parsed = parse_recitation_docx(tmp_path)
    assert parsed["path"] == path
    assert [poem["title"] for poem in parsed["poems"]] == [
        "村居",
        "咏柳",
        "赋得古原草送别（节选）",
        "晓出净慈寺送林子方",
        "绝句",
        "悯农（其一）",
        "江上渔者",
    ]
    assert len(parsed["articles"]) == 5

    broken = tmp_path / "二下必背（缺漏）.docx"
    other = docx.Document()
    other.add_paragraph("没有背诵内容")
    other.save(str(broken))
    path.unlink()
    try:
        parse_recitation_docx(tmp_path)
    except ValueError as exc:
        assert "缺少预期的古诗文内容" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("缺少古诗文原文时应拒绝导入")


def test_parse_pinyin_words_text_groups_answer_pairs_into_words():
    text = """
看拼音写词语2
tīng dào kàn dào
共5页，第1页
看拼音写词语2
tīng
听
dào
到
kàn
看
dào
到
共5页，第4页
"""
    assert parse_pinyin_words_text(text) == [
        {"word": "听到", "pinyin": "tīng dào"},
        {"word": "看到", "pinyin": "kàn dào"},
    ]
