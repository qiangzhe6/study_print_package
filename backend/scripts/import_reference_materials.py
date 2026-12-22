"""CLI: import user-provided textbook-synced Chinese materials into the database.

Example:
    .venv\\Scripts\\python.exe scripts\\import_reference_materials.py --source-dir "E:\\自己整理资料\\语文资料"

说明：参考目录里的《二年级语文上册一字三描红写字表字帖》提供二年级上册一类字，
《看拼音写词语2答案与题目》与一年级下册字词同步，因此生字与词语/听写分别入库。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import SessionLocal  # noqa: E402
from app.services.reference_import import import_reference_chinese  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="导入用户提供的真实语文同步资料")
    parser.add_argument(
        "--source-dir",
        default=r"E:\自己整理资料\语文资料",
        help="包含写字表字帖与看拼音写词语 PDF 的目录",
    )
    parser.add_argument("--char-grade", type=int, default=2, help="写字表所属年级（默认 2）")
    parser.add_argument("--char-semester", default="上册", help="写字表所属册次（默认 上册）")
    parser.add_argument("--word-grade", type=int, default=1, help="看拼音写词语所属年级（默认 1）")
    parser.add_argument("--word-semester", default="下册", help="看拼音写词语所属册次（默认 下册）")
    parser.add_argument("--review-only", action="store_true", help="只写入待审核状态，不直接发布")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        result = import_reference_chinese(
            db,
            Path(args.source_dir),
            char_grade_number=args.char_grade,
            char_semester=args.char_semester,
            word_grade_number=args.word_grade,
            word_semester=args.word_semester,
            publish=not args.review_only,
        )
    finally:
        db.close()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
