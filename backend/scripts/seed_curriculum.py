"""CLI: seed the three-subject curriculum (grades 1-6, 12 semesters).

Example:
    .venv\\Scripts\\python.exe scripts\\seed_curriculum.py --source-dir "E:\\自己整理资料\\数学资料"

The seed is idempotent.  It adds curriculum units, original Chinese/English
learning content and verified math practice; existing real user-provided
material (rights_basis="用户提供") is preserved and never overwritten.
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
from app.services.curriculum_seed import seed_curriculum  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="初始化三科 1-6 年级全学段课程目录与资料")
    parser.add_argument(
        "--source-dir",
        default=r"E:\自己整理资料\数学资料",
        help="用户提供的数学 PDF 资料目录（用于抽取真实计算练习）",
    )
    parser.add_argument("--review-only", action="store_true", help="只写入待审核状态，不直接发布")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        result = seed_curriculum(
            db,
            source_dir=Path(args.source_dir) if args.source_dir else None,
            publish=not args.review_only,
        )
    finally:
        db.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
