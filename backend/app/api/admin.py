import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from jose import JWTError

from app.core.password import verify_password
from app.core.security import create_admin_token, decode_admin_token
from app.db import get_db
from app.models.models import (
    Admin,
    AdminAuditLog,
    ContentAuditLog,
    ChineseItem,
    EnglishItem,
    EnglishExercise,
    Grade,
    ImportJob,
    MathWordProblem,
    Permission,
    ReadingPassage,
    ReadingQuestion,
    Role,
    RolePermission,
    SourceFile,
    StagingRecord,
    Subject,
    WritingTask,
    V12Content,
    V12ContentGrade,
    V12MathGenerationRule,
    V12Paper,
    V12PaperItem,
)
from app.schemas.common import AdminLoginRequest, AdminLoginResponse
from app.schemas.import_ import ImportBatchReviewRequest, ImportRecordUpdate
from app.services.import_service import (
    MAX_FILE_BYTES,
    parse_supported_file,
    save_private_upload,
    validate_upload,
)
from app.services.v12_legacy_sync import sync_v12_legacy_content

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(request: AdminLoginRequest, db: Session = Depends(get_db)):
    admin = db.query(Admin).filter_by(username=request.username).first()
    if admin is None or admin.status != "active":
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    try:
        verified = verify_password(request.password, admin.password_hash)
    except Exception:
        verified = False
    if not verified:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    role = db.query(Role).filter_by(id=admin.role_id).first()
    if role is None:
        raise HTTPException(status_code=403, detail="管理员角色未配置")
    permission_codes = [
        row[0]
        for row in (
            db.query(Permission.permission_code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .filter(RolePermission.role_id == role.id)
            .order_by(Permission.permission_code)
            .all()
        )
    ]
    admin.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return AdminLoginResponse(
        access_token=create_admin_token(admin.id, role.role_code),
        admin_id=admin.id,
        username=admin.username,
        display_name=admin.display_name,
        role_code=role.role_code,
        permissions=permission_codes,
    )


def require_permission(permission_code: str):
    def dependency(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
        db: Session = Depends(get_db),
    ) -> Admin:
        if credentials is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="需要管理员登录",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            claims = decode_admin_token(credentials.credentials)
            admin_id = int(claims["sub"])
        except (JWTError, ValueError, KeyError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="管理员令牌无效或已过期",
                headers={"WWW-Authenticate": "Bearer"},
            )
        admin = db.query(Admin).filter_by(id=admin_id, status="active").first()
        if admin is None or admin.role_id is None:
            raise HTTPException(status_code=401, detail="管理员账号不可用")
        permission = (
            db.query(RolePermission)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .filter(
                RolePermission.role_id == admin.role_id,
                Permission.permission_code == permission_code,
            )
            .first()
        )
        if permission is None:
            raise HTTPException(status_code=403, detail="没有执行此操作的权限")
        return admin

    return dependency


@router.get("/templates/v12-unified")
def download_v12_unified_template(admin: Admin = Depends(require_permission("imports.manage"))):
    template = Path(__file__).resolve().parents[3] / "templates" / "v12" / "小学学习打印助手_V1.2_数学语文英语三科统一导入模板.xlsx"
    if not template.exists():
        raise HTTPException(status_code=404, detail="V1.2统一模板文件未找到")
    return FileResponse(template, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename="小学学习打印助手_V1.2_数学语文英语三科统一导入模板.xlsx")


@router.get("/templates/math-word-problem-v11")
def download_math_word_problem_template(
    admin: Admin = Depends(require_permission("imports.manage")),
):
    template = Path(__file__).resolve().parents[3] / "templates" / "v11" / "小学学习打印助手_V1.1_标准资料导入模板.xlsx"
    if not template.exists():
        raise HTTPException(status_code=404, detail="V1.1 标准模板未找到，请确认资料包已放置在项目同级目录")
    return FileResponse(template, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename="小学学习打印助手_V1.1_标准资料导入模板.xlsx")


_V12_REQUIRED_FIELDS = {
    "数学_应用题": ("content_code", "grade_scope", "question_type", "question_text", "answer_text"),
    "数学_思维综合题": ("content_code", "grade_scope", "question_type", "question_text", "answer_text"),
    "数学_生成规则": ("rule_code", "grade_scope", "calculation_type"),
    "数学_试卷元数据": ("paper_code", "paper_title", "grade_scope"),
    "数学_试卷题目": ("paper_code", "item_no", "question_text"),
    "语文_生字": ("content_code", "character"),
    "语文_生字读音释义": ("character_code", "sense_no", "pinyin", "meaning"),
    "语文_词语": ("content_code", "word"),
    "语文_成语": ("content_code", "idiom"),
    "语文_古诗": ("content_code", "title", "body"),
    "语文_课文重点": ("content_code", "lesson_title", "key_points"),
    "语文_阅读文章": ("passage_code", "title", "body"),
    "语文_阅读问题": ("question_code", "passage_code", "question_no", "question_text"),
    "语文_语言运用题": ("content_code", "question_type", "question_text"),
    "语文_作文任务": ("content_code", "writing_type", "topic"),
    "语文_试卷元数据": ("paper_code", "grade", "paper_title"),
    "语文_试卷题目": ("paper_code", "question_no", "question_text"),
    "语文_试卷阅读材料": ("passage_code", "paper_code", "title", "body"),
    "语文_答案与评分": ("paper_code", "question_no", "answer_reference"),
    "英语_单词": ("content_code", "word"),
    "英语_短语": ("content_code", "phrase"),
    "英语_句型": ("content_code", "pattern_name", "pattern_template"),
    "英语_语法": ("content_code", "grammar_point"),
    "英语_阅读文章": ("passage_code", "title", "body_en"),
    "英语_阅读问题": ("question_code", "passage_code", "question_no", "question_text"),
    "英语_写作任务": ("content_code", "writing_type", "topic"),
    "英语_试卷元数据": ("paper_code", "paper_title", "grade_scope"),
    "英语_试卷题目": ("paper_code", "item_no", "question_text"),
}


def _normalize_v12_record(subject: str, raw: dict, grade: int | None, source_description: str, rights_basis: str):
    payload = {str(key).strip(): value for key, value in raw.items() if key != "row_no"}
    sheet = str(payload.get("_v12_sheet") or "")
    expected_prefix = {"math": "数学_", "chinese": "语文_", "english": "英语_"}.get(subject)
    errors = []
    if not expected_prefix or not sheet.startswith(expected_prefix):
        errors.append({"field": "_v12_sheet", "message": "工作表与所选学科不匹配"})
    for key in _V12_REQUIRED_FIELDS.get(sheet, ()):
        value = payload.get(key)
        if value is None or not str(value).strip():
            errors.append({"field": key, "message": "V1.2必填字段不能为空"})
    if grade is not None and not payload.get("grade_scope") and not payload.get("applicable_grades"):
        payload["grade_scope"] = f"{grade}年级"
    payload["source_note"] = str(payload.get("source_name") or source_description).strip()
    payload["rights_basis"] = rights_basis
    return payload, errors


def _normalize_record(subject: str, raw: dict, grade: int | None, source_description: str, rights_basis: str):
    payload = {str(key).strip(): value for key, value in raw.items() if key != "row_no"}
    aliases = {
        "unit": "unit_name",
        "lesson": "lesson_name",
        "source_title": "source_note",
    }
    for old, new in aliases.items():
        if old in payload and new not in payload:
            payload[new] = payload.pop(old)
    if grade is not None and not payload.get("grade"):
        payload["grade"] = grade
    errors = []
    if subject == "math":
        required = ("question_type", "stem")
    elif subject == "chinese":
        required = ("item_type", "content")
    else:
        required = ("item_type", "english_text")
    for key in required:
        if payload.get(key) is None or not str(payload[key]).strip():
            errors.append({"field": key, "message": "必填字段不能为空"})
    if subject == "chinese" and payload.get("item_type") not in {
        "character", "word", "idiom", "poem", "article", "dictation"
    }:
        errors.append({"field": "item_type", "message": "语文资料类型无效"})
    if subject == "english" and payload.get("exercise_type"):
        if payload.get("exercise_type") not in {"translation", "fill", "sentence_order", "sentence_transform", "翻译", "填空", "语序", "句型转换"}:
            errors.append({"field": "exercise_type", "message": "英语练习类型无效"})
        if not str(payload.get("prompt") or "").strip():
            errors.append({"field": "prompt", "message": "英语练习题干不能为空"})
        if not str(payload.get("answer") or "").strip():
            errors.append({"field": "answer", "message": "英语练习答案不能为空"})
    if subject == "english" and payload.get("item_type") not in {"word", "phrase", "sentence"}:
        errors.append({"field": "item_type", "message": "英语资料类型无效"})
    if subject == "chinese" and payload.get("content_title"):
        payload["title"] = payload.get("content_title")
        payload["content"] = payload.get("body")
        payload["item_type"] = "poem" if payload.get("content_type") in {"古诗", "poem"} else "article"
        if not str(payload.get("body") or "").strip():
            errors.append({"field": "body", "message": "古诗/课文正文不能为空"})
        if payload.get("prompt_mode") not in (None, "", "全文", "挖空", "段落默写", "full", "cloze", "paragraph"):
            errors.append({"field": "prompt_mode", "message": "挖空提示模式无效"})
    if subject == "chinese" and payload.get("passage_code"):
        if not str(payload.get("title") or payload.get("passage_code") or "").strip():
            errors.append({"field": "title", "message": "阅读文章标题不能为空"})
        if not str(payload.get("body") or "").strip():
            errors.append({"field": "body", "message": "阅读文章正文不能为空"})
    if subject == "chinese" and payload.get("question_text"):
        if not str(payload.get("passage_code") or "").strip():
            errors.append({"field": "passage_code", "message": "阅读题目必须关联文章编号"})
        if payload.get("question_no") in (None, ""):
            errors.append({"field": "question_no", "message": "阅读题目序号不能为空"})
    if subject == "chinese" and payload.get("title_or_prompt"):
        if not str(payload.get("genre") or "").strip():
            errors.append({"field": "genre", "message": "作文题材不能为空"})
        if payload.get("writing_lines") not in (None, ""):
            try:
                int(payload["writing_lines"])
            except (TypeError, ValueError):
                errors.append({"field": "writing_lines", "message": "作文行数必须为整数"})
    if subject == "chinese" and payload.get("term"):
        payload["item_type"] = payload.get("item_type")
        payload["title"] = payload.get("term")
        payload["content"] = payload.get("term")
        payload["pinyin"] = payload.get("pinyin")
        payload["annotation"] = payload.get("meaning")
        if not str(payload.get("term") or "").strip():
            errors.append({"field": "term", "message": "词条不能为空"})
        if payload.get("item_type") not in {"character", "word", "idiom", "词语", "成语"}:
            errors.append({"field": "item_type", "message": "语文词条类型无效"})
    if subject == "math":
        stem = str(payload.get("stem") or "").strip()
        answer = str(payload.get("answer") or "").strip()
        if stem and answer:
            payload["answer"] = answer
        elif stem:
            errors.append({"field": "answer", "message": "应用题必须填写答案"})
    if subject == "math" and payload.get("difficulty") not in (None, "", "basic", "intermediate", "advanced", "基础", "中等", "提高"):
        errors.append({"field": "difficulty", "message": "难度值无效"})
    if subject == "math" and str(payload.get("question_type") or "") == "选择题" and payload.get("answer"):
        options = payload.get("options_json")
        if isinstance(options, str):
            try:
                import json
                options = json.loads(options)
            except json.JSONDecodeError:
                errors.append({"field": "options_json", "message": "options_json 必须是合法 JSON 数组"})
        if isinstance(options, list):
            answer = str(payload.get("answer") or "").strip()
            if answer and answer not in [str(option).strip() for option in options]:
                errors.append({"field": "answer", "message": "选择题答案必须对应其中一个选项"})
    if subject == "chinese":
        if payload.get("character_category") not in (None, "", "一类字", "二类字", "一类", "二类", "category_1", "category_2"):
            errors.append({"field": "character_category", "message": "生字类别仅支持一类字或二类字"})
        if payload.get("stroke_count") not in (None, ""):
            try:
                stroke_count = int(payload["stroke_count"])
            except (TypeError, ValueError):
                errors.append({"field": "stroke_count", "message": "笔画数必须为整数"})
            else:
                if stroke_count < 1 or stroke_count > 64:
                    errors.append({"field": "stroke_count", "message": "笔画数必须为 1 至 64"})
        words_json = payload.get("words_json")
        if isinstance(words_json, str) and words_json.strip().startswith("["):
            try:
                parsed_words = json.loads(words_json)
            except json.JSONDecodeError:
                errors.append({"field": "words_json", "message": "words_json 必须是合法 JSON 数组"})
            else:
                if not isinstance(parsed_words, list):
                    errors.append({"field": "words_json", "message": "words_json 必须是 JSON 数组"})
    field_limits = {
        "semester": 20,
        "unit_name": 120,
        "radical": 40,
        "structure": 40,
        "stroke_order": 500,
        "plural_form": 120,
        "past_form": 120,
        "example_sentence": 500,
        "knowledge_point": 120,
        "question_type": 60,
        "difficulty": 20,
        "lesson_name": 160,
        "title": 255,
        "part_of_speech": 80,
        "phonetic": 255,
    }
    for key, limit in field_limits.items():
        value = payload.get(key)
        if value is not None and len(str(value)) > limit:
            errors.append({"field": key, "message": f"字段长度不能超过 {limit} 个字符"})
    row_grade = payload.get("grade")
    if row_grade not in (None, ""):
        try:
            row_grade = int(row_grade)
        except (TypeError, ValueError):
            errors.append({"field": "grade", "message": "年级必须为 1 至 6 的整数"})
        else:
            if row_grade < 1 or row_grade > 6:
                errors.append({"field": "grade", "message": "年级必须为 1 至 6 的整数"})
            payload["grade"] = row_grade
    payload["source_note"] = source_description
    payload["rights_basis"] = rights_basis
    return payload, errors


def _record_response(record: StagingRecord):
    return {
        "id": record.id,
        "row_no": record.row_no,
        "raw_payload": record.raw_payload,
        "normalized_payload": record.normalized_payload,
        "validation_errors": record.validation_errors,
        "review_status": record.review_status,
    }


@router.post("/imports", status_code=201)
def create_import(
    file: UploadFile = File(...),
    subject: str = Form(..., pattern="^(math|chinese|english)$"),
    content_type: str = Form(..., min_length=1, max_length=40),
    source_description: str = Form(..., min_length=1, max_length=2000),
    rights_basis: str = Form(..., min_length=1, max_length=2000),
    grade: int | None = Form(default=None, ge=1, le=6),
    template_code: str | None = Form(default=None, max_length=60),
    replace_existing: bool = Form(default=False),
    source_url: str | None = Form(default=None, max_length=2000),
    admin: Admin = Depends(require_permission("imports.manage")),
    db: Session = Depends(get_db),
):
    filename = Path((file.filename or "").replace("\\", "/")).name
    if not filename or len(filename) > 255:
        raise HTTPException(status_code=422, detail="文件名无效")
    if not source_description.strip() or not rights_basis.strip() or not content_type.strip():
        raise HTTPException(status_code=422, detail="内容类型、来源说明和授权依据不能为空")
    content = file.file.read(MAX_FILE_BYTES + 1)
    try:
        file_hash = validate_upload(filename, file.content_type or "", content)
        raw_rows = parse_supported_file(filename, content, template_code)
    except ValueError as exc:
        code = str(exc)
        status_code = 413 if code == "FILE_TOO_LARGE" else 415 if code == "FILE_TYPE_NOT_SUPPORTED" else 422
        raise HTTPException(status_code=status_code, detail=code) from exc
    if not raw_rows:
        raise HTTPException(status_code=422, detail="文件中没有可导入的数据行")
    if db.query(SourceFile).filter_by(file_hash=file_hash).first():
        raise HTTPException(status_code=409, detail="该文件已导入")
    subject_row = db.query(Subject).filter_by(code=subject, enabled=True).first()
    if subject_row is None:
        raise HTTPException(status_code=422, detail="学科不存在或已停用")
    grade_row = None
    if grade is not None:
        grade_row = db.query(Grade).filter_by(grade_number=grade).first()
        if grade_row is None:
            raise HTTPException(status_code=422, detail="年级字典尚未初始化")

    records = []
    valid_rows = 0
    is_v12_template = bool(template_code and template_code.startswith("v12_"))
    for raw in raw_rows:
        row_no = int(raw.get("row_no", len(records) + 1))
        if is_v12_template:
            normalized, errors = _normalize_v12_record(subject, raw, grade, source_description, rights_basis)
        else:
            normalized, errors = _normalize_record(subject, raw, grade, source_description, rights_basis)
        valid_rows += not bool(errors)
        records.append(
            StagingRecord(
                row_no=row_no,
                raw_payload={key: value for key, value in raw.items() if key != "row_no"},
                normalized_payload=normalized,
                validation_errors=errors,
                review_status="pending",
            )
        )

    try:
        storage_path = save_private_upload(filename, content, file_hash)
        source = SourceFile(
            original_filename=filename,
            storage_key=str(storage_path),
            file_hash=file_hash,
            mime_type=file.content_type,
            file_size_bytes=len(content),
            source_description=source_description.strip(),
            source_url=source_url.strip() if source_url else None,
            rights_basis=rights_basis.strip(),
            uploader_admin_id=admin.id,
        )
        db.add(source)
        db.flush()
        job = ImportJob(
            source_file_id=source.id,
            subject_id=subject_row.id,
            content_type=content_type.strip(),
            template_code=template_code.strip() if template_code else None,
            replace_existing=replace_existing,
            grade_id=grade_row.id if grade_row else None,
            status="review_required",
            total_rows=len(records),
            valid_rows=valid_rows,
            error_rows=len(records) - valid_rows,
            error_summary=[],
            created_by=admin.id,
            completed_at=datetime.now(timezone.utc),
        )
        db.add(job)
        db.flush()
        for record in records:
            record.import_job_id = job.id
            db.add(record)
        db.add(
            AdminAuditLog(
                admin_id=admin.id,
                action="import.created",
                target_type="import_job",
                target_id=str(job.id),
                details={"file_hash": file_hash, "rows": len(records)},
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "id": job.id,
        "status": job.status,
        "total_rows": job.total_rows,
        "valid_rows": job.valid_rows,
        "error_rows": job.error_rows,
        "records": [_record_response(record) for record in records],
    }


@router.get("/imports")
def list_imports(
    limit: int = Query(default=100, ge=1, le=500),
    admin: Admin = Depends(require_permission("imports.manage")),
    db: Session = Depends(get_db),
):
    jobs = db.query(ImportJob).order_by(ImportJob.created_at.desc()).limit(limit).all()
    results = []
    for job in jobs:
        source = db.query(SourceFile).filter_by(id=job.source_file_id).first()
        subject = db.query(Subject).filter_by(id=job.subject_id).first()
        grade = db.query(Grade).filter_by(id=job.grade_id).first() if job.grade_id else None
        results.append({
            "id": job.id,
            "status": job.status,
            "total_rows": job.total_rows,
            "valid_rows": job.valid_rows,
            "error_rows": job.error_rows,
            "content_type": job.content_type,
            "subject": subject.code if subject else None,
            "grade": grade.grade_number if grade else None,
            "filename": source.original_filename if source else None,
            "created_at": job.created_at,
        })
    return results


@router.get("/imports/{job_id}")
def get_import(
    job_id: int,
    admin: Admin = Depends(require_permission("imports.manage")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter_by(id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="导入任务不存在")
    records = db.query(StagingRecord).filter_by(import_job_id=job_id).order_by(StagingRecord.row_no).all()
    return {
        "id": job.id,
        "status": job.status,
        "total_rows": job.total_rows,
        "valid_rows": job.valid_rows,
        "error_rows": job.error_rows,
        "records": [_record_response(record) for record in records],
    }


@router.delete("/imports/{job_id}")
def delete_import(
    job_id: int,
    admin: Admin = Depends(require_permission("imports.manage")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter_by(id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="导入任务不存在")
    if job.status in {"parsing", "uploaded"}:
        raise HTTPException(status_code=409, detail="导入任务仍在处理中，暂不能删除")

    source_jobs = db.query(ImportJob).filter_by(source_file_id=job.source_file_id).all()
    if job.status == "published" and len(source_jobs) > 1:
        raise HTTPException(
            status_code=409,
            detail="该来源文件被多个导入批次共用。为避免误删其他批次资料，请先处理其他批次。",
        )

    disabled_count = 0
    removed_question_count = 0
    if job.status == "published":
        source_bound_models = (
            MathWordProblem, ChineseItem, ReadingPassage, WritingTask,
            EnglishItem, EnglishExercise, V12Content,
        )
        for model in source_bound_models:
            items = db.query(model).filter_by(source_file_id=job.source_file_id).all()
            for item in items:
                if getattr(item, "status", None) != "disabled":
                    item.status = "disabled"
                    disabled_count += 1

        if job.template_code == "reading_question_v11":
            records = db.query(StagingRecord).filter_by(import_job_id=job_id).all()
            for record in records:
                payload = record.normalized_payload or {}
                passage_code = str(payload.get("passage_code") or "").strip()
                try:
                    question_no = int(payload.get("question_no"))
                except (TypeError, ValueError):
                    continue
                passage = db.query(ReadingPassage).filter_by(passage_code=passage_code).first()
                if passage is None:
                    continue
                question = db.query(ReadingQuestion).filter_by(passage_id=passage.id, question_no=question_no).first()
                if question is not None:
                    db.delete(question)
                    removed_question_count += 1

    records = db.query(StagingRecord).filter_by(import_job_id=job_id).all()
    for record in records:
        db.delete(record)

    db.add(AdminAuditLog(
        admin_id=admin.id,
        action="import.deleted",
        target_type="import_job",
        target_id=str(job_id),
        details={
            "previous_status": job.status,
            "disabled_published_content": disabled_count,
            "removed_reading_questions": removed_question_count,
        },
    ))
    db.delete(job)
    db.commit()
    return {
        "id": job_id,
        "deleted": True,
        "disabled_published_content": disabled_count,
        "removed_reading_questions": removed_question_count,
        "message": "导入批次已删除；已发布资料已停用并保留记录用于审计。",
    }


@router.patch("/imports/{job_id}/records/{record_id}")
def update_import_record(
    job_id: int,
    record_id: int,
    request: ImportRecordUpdate,
    admin: Admin = Depends(require_permission("imports.manage")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter_by(id=job_id).first()
    record = db.query(StagingRecord).filter_by(id=record_id, import_job_id=job_id).first()
    if job is None or record is None:
        raise HTTPException(status_code=404, detail="导入记录不存在")
    if job.status in {"published", "cancelled"} or (
        record.review_status != "rejected" and not record.validation_errors
    ):
        raise HTTPException(status_code=409, detail="只有退回或校验失败的记录可以修改")
    source = db.query(SourceFile).filter_by(id=job.source_file_id).first()
    subject = db.query(Subject).filter_by(id=job.subject_id).first()
    if source is None or subject is None:
        raise HTTPException(status_code=422, detail="导入任务配置无效")
    grade = db.query(Grade).filter_by(id=job.grade_id).first() if job.grade_id else None
    normalized, errors = _normalize_record(
        subject.code,
        request.normalized_payload,
        grade.grade_number if grade else None,
        source.source_description,
        source.rights_basis,
    )
    record.normalized_payload = normalized
    record.validation_errors = errors
    record.review_status = "pending" if not errors else "rejected"
    record.reviewed_by = None
    record.reviewed_at = None
    job.status = "review_required"
    db.add(
        AdminAuditLog(
            admin_id=admin.id,
            action="import.record.updated",
            target_type="staging_record",
            target_id=str(record.id),
            details={"job_id": job_id, "row_no": record.row_no, "has_errors": bool(errors)},
        )
    )
    db.commit()
    return _record_response(record)


@router.patch("/imports/{job_id}/records/{record_id}/review")
def review_import_record(
    job_id: int,
    record_id: int,
    decision: str = Form(..., pattern="^(approved|rejected)$"),
    admin: Admin = Depends(require_permission("content.review")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter_by(id=job_id).first()
    record = db.query(StagingRecord).filter_by(id=record_id, import_job_id=job_id).first()
    if job is None or record is None:
        raise HTTPException(status_code=404, detail="导入记录不存在")
    if job.status in {"published", "cancelled"}:
        raise HTTPException(status_code=409, detail="当前任务状态不允许审核")
    if decision == "approved" and record.validation_errors:
        raise HTTPException(status_code=422, detail="存在校验错误的记录不能通过审核")
    record.review_status = decision
    record.reviewed_by = admin.id
    record.reviewed_at = datetime.now(timezone.utc)
    all_records = db.query(StagingRecord).filter_by(import_job_id=job_id).all()
    if all(row.review_status == "approved" for row in all_records):
        job.status = "approved"
    else:
        job.status = "review_required"
    db.add(
        AdminAuditLog(
            admin_id=admin.id,
            action=f"import.record.{decision}",
            target_type="staging_record",
            target_id=str(record.id),
            details={"job_id": job_id, "row_no": record.row_no},
        )
    )
    db.commit()
    return {"id": record.id, "review_status": record.review_status, "job_status": job.status}


@router.post("/imports/{job_id}/records/batch-review")
def batch_review_import_records(
    job_id: int,
    request: ImportBatchReviewRequest,
    admin: Admin = Depends(require_permission("content.review")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter_by(id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="导入任务不存在")
    if job.status in {"published", "cancelled"}:
        raise HTTPException(status_code=409, detail="当前批次状态不允许审核")

    record_ids = list(dict.fromkeys(request.record_ids))
    records = [
        db.query(StagingRecord).filter_by(id=record_id, import_job_id=job_id).first()
        for record_id in record_ids
    ]
    if any(record is None for record in records):
        raise HTTPException(status_code=404, detail="部分审核记录不存在或不属于当前批次")
    if any(record.review_status == "published" for record in records):
        raise HTTPException(status_code=409, detail="已发布记录不能再次审核")
    if request.decision == "approved" and any(record.validation_errors for record in records):
        raise HTTPException(status_code=422, detail="所选记录包含校验失败项，请先修正或取消勾选后再批量通过")

    reviewed_at = datetime.now(timezone.utc)
    for record in records:
        record.review_status = request.decision
        record.reviewed_by = admin.id
        record.reviewed_at = reviewed_at

    all_records = db.query(StagingRecord).filter_by(import_job_id=job_id).all()
    job.status = "approved" if all_records and all(record.review_status == "approved" for record in all_records) else "review_required"
    db.add(AdminAuditLog(
        admin_id=admin.id,
        action=f"import.records.batch_{request.decision}",
        target_type="import_job",
        target_id=str(job_id),
        details={"record_ids": record_ids, "count": len(records)},
    ))
    db.commit()
    return {
        "job_id": job_id,
        "decision": request.decision,
        "reviewed_count": len(records),
        "job_status": job.status,
        "message": "批量审核完成",
    }


_CONTENT_MODELS = {
    "math": MathWordProblem,
    "chinese": ChineseItem,
    "english": EnglishItem,
}


def _content_values(subject: str, payload: dict, source_file_id: int, grade_id: int | None):
    common = {
        "grade_id": grade_id,
        "semester": payload.get("semester") or None,
        "unit_name": payload.get("unit_name") or None,
        "source_file_id": source_file_id,
        "source_note": payload["source_note"],
        "rights_basis": payload["rights_basis"],
        "status": "published",
    }
    if subject == "math":
        knowledge_tags = payload.get("knowledge_tags")
        if isinstance(knowledge_tags, str):
            knowledge_tags = [tag.strip() for tag in knowledge_tags.split(";") if tag.strip()] if knowledge_tags.strip() else []
        options_json = payload.get("options_json")
        if isinstance(options_json, str) and options_json.strip():
            import json
            options_json = json.loads(options_json)
        return {
            **common,
            "sort_order": int(payload.get("sort_order") or 0),
            "knowledge_tags": knowledge_tags if isinstance(knowledge_tags, list) else [],
            "options_json": options_json,
            "knowledge_point": payload.get("knowledge_point") or payload.get("knowledge_tags") or None,
            "question_type": str(payload["question_type"]).strip(),
            "difficulty": payload.get("difficulty") or None,
            "stem": str(payload["stem"]).strip(),
            "answer": str(payload["answer"]).strip() if payload.get("answer") is not None else None,
            "explanation": str(payload["explanation"]).strip() if payload.get("explanation") is not None else None,
        }
    if subject == "chinese":
        words = payload.get("words_json")
        if words is None:
            words = payload.get("words") or payload.get("word_group")
        if isinstance(words, str):
            text = words.strip()
            try:
                parsed = json.loads(text) if text.startswith("[") else None
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, list):
                words = [str(item).strip() for item in parsed if str(item).strip()]
            else:
                words = [part.strip() for part in re.split(r"[,，、;；/]+", text) if part.strip()] if text else []
        elif isinstance(words, list):
            words = [str(item).strip() for item in words if str(item).strip()]
        else:
            words = None
        category = payload.get("character_category")
        category_labels = {
            "一类字": "category_1",
            "二类字": "category_2",
            "一类": "category_1",
            "二类": "category_2",
            "category_1": "category_1",
            "category_2": "category_2",
            "1": "category_1",
            "2": "category_2",
        }
        if isinstance(category, str):
            category = category_labels.get(category.strip(), category.strip() or None)
        stroke_count = payload.get("stroke_count")
        try:
            stroke_count = int(stroke_count) if stroke_count not in (None, "") else None
        except (TypeError, ValueError):
            stroke_count = None
        return {
            **common,
            "item_type": str(payload["item_type"]).strip(),
            "lesson_name": payload.get("lesson_name") or None,
            "title": payload.get("title") or None,
            "content": str(payload["content"]).strip(),
            "pinyin": payload.get("pinyin") or None,
            "annotation": payload.get("annotation") or payload.get("meaning") or None,
            "character_category": category or None,
            "radical": payload.get("radical") or None,
            "stroke_count": stroke_count,
            "structure": payload.get("structure") or None,
            "stroke_order": payload.get("stroke_order") or None,
            "words_json": words if words else None,
            "sort_order": int(payload.get("sort_order") or 0),
            "dictation_prompt": payload.get("dictation_prompt") or None,
            "memorize_scope": payload.get("memorize_scope") or None,
            "prompt_mode": payload.get("prompt_mode") or None,
        }
    return {
        **common,
        "item_type": str(payload["item_type"]).strip(),
        "english_text": str(payload["english_text"]).strip(),
        "chinese_meaning": payload.get("chinese_meaning") or None,
        "phonetic": payload.get("phonetic") or None,
        "part_of_speech": payload.get("part_of_speech") or None,
        "example_sentence": payload.get("example_sentence") or None,
        "plural_form": payload.get("plural_form") or None,
        "past_form": payload.get("past_form") or None,
    }


def _v12_grade_numbers(payload: dict, fallback_grade: int | None = None) -> list[int]:
    value = str(payload.get("applicable_grades") or payload.get("grade_scope") or "").strip()
    chinese_digits = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6"}
    for chinese, digit in chinese_digits.items():
        value = value.replace(chinese, digit)
    range_match = re.search(r"([1-6])\s*[-至到~～]\s*([1-6])", value)
    if range_match:
        start, end = int(range_match.group(1)), int(range_match.group(2))
        return list(range(min(start, end), max(start, end) + 1))
    numbers = sorted({int(item) for item in re.findall(r"[1-6]", value)})
    if not numbers and fallback_grade in range(1, 7):
        numbers = [fallback_grade]
    return numbers


def _v12_json_payload(payload: dict) -> dict:
    result = {}
    for key, value in payload.items():
        if key in {"row_no", "_v12_sheet", "_v12_sheet_row"}:
            continue
        if isinstance(value, (date, datetime)):
            value = value.isoformat()
        result[key] = value
    return result


def _v12_bool(value, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "是", "允许", "保留"}


def _v12_content_code(payload: dict, sheet: str) -> str:
    code = payload.get("content_code") or payload.get("question_code") or payload.get("passage_code")
    if not code and sheet == "语文_生字读音释义":
        code = f"{payload.get('character_code')}-sense-{payload.get('sense_no')}"
    if not code and sheet == "语文_答案与评分":
        code = f"{payload.get('paper_code')}-answer-{payload.get('question_no')}"
    return str(code or "").strip()


@router.post("/imports/{job_id}/publish")
def publish_import(
    job_id: int,
    admin: Admin = Depends(require_permission("content.publish")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter_by(id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="导入任务不存在")
    if job.status != "approved":
        raise HTTPException(status_code=409, detail="所有记录通过审核后才能发布")
    source = db.query(SourceFile).filter_by(id=job.source_file_id).first()
    if source is None or not source.source_description.strip() or not source.rights_basis.strip():
        raise HTTPException(status_code=422, detail="来源说明和授权依据为必填项")
    subject = db.query(Subject).filter_by(id=job.subject_id).first()
    if subject is None or subject.code not in _CONTENT_MODELS:
        raise HTTPException(status_code=422, detail="学科配置无效")
    records = db.query(StagingRecord).filter_by(import_job_id=job_id).order_by(StagingRecord.row_no).all()
    grade_numbers = {
        grade.grade_number: grade.id for grade in db.query(Grade).all()
    }
    content_model = _CONTENT_MODELS[subject.code]
    published_ids = []

    if job.template_code and job.template_code.startswith("v12_"):
        legacy_sync_entries = []
        for record in records:
            payload = record.normalized_payload or {}
            if record.review_status != "approved" or record.validation_errors:
                raise HTTPException(status_code=409, detail="任务中包含未通过审核或校验失败的记录")
            sheet = str(payload.get("_v12_sheet") or "")
            if not sheet.startswith({"math": "数学_", "chinese": "语文_", "english": "英语_"}[subject.code]):
                raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行工作表与学科不匹配")

            if sheet.endswith("生成规则"):
                rule_code = str(payload["rule_code"]).strip()
                operators = payload.get("operators")
                if isinstance(operators, str):
                    operators = [item.strip() for item in re.split(r"[,，、;；\s]+", operators) if item.strip()]
                rule_values = {
                    "rule_code": rule_code,
                    "grade_scope": str(payload["grade_scope"]),
                    "calculation_type": str(payload["calculation_type"]),
                    "operators": operators if isinstance(operators, list) else [],
                    "number_min": int(payload["number_min"]) if payload.get("number_min") not in (None, "") else None,
                    "number_max": int(payload["number_max"]) if payload.get("number_max") not in (None, "") else None,
                    "digit_scope": str(payload.get("digit_scope") or "") or None,
                    "denominator_scope": str(payload.get("denominator_scope") or "") or None,
                    "step_count": int(payload["step_count"]) if payload.get("step_count") not in (None, "") else None,
                    "difficulty": str(payload.get("difficulty") or "") or None,
                    "allow_parentheses": _v12_bool(payload.get("allow_parentheses")),
                    "question_count_default": int(payload.get("question_count_default") or 10),
                    "answer_rule": str(payload.get("answer_rule") or "") or None,
                    "dedup_rule": str(payload.get("dedup_rule") or "") or None,
                    "status": "published",
                }
                existing_rule = db.query(V12MathGenerationRule).filter_by(rule_code=rule_code).first()
                if existing_rule and not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行生成规则编号重复")
                if existing_rule:
                    for key, value in rule_values.items():
                        setattr(existing_rule, key, value)
                    published_ids.append(existing_rule.id)
                else:
                    rule = V12MathGenerationRule(**rule_values)
                    db.add(rule)
                    db.flush()
                    published_ids.append(rule.id)

            elif sheet.endswith("试卷元数据"):
                paper_code = str(payload["paper_code"]).strip()
                paper_values = {
                    "paper_code": paper_code,
                    "subject_code": subject.code,
                    "paper_title": str(payload["paper_title"]).strip(),
                    "grade_scope": str(payload.get("grade_scope") or (f"{payload['grade']}年级" if payload.get("grade") not in (None, "") else "")) or None,
                    "semester": str(payload.get("semester") or "") or None,
                    "paper_type": str(payload.get("paper_type") or "") or None,
                    "total_score": float(payload["total_score"]) if payload.get("total_score") not in (None, "") else None,
                    "duration_minutes": int(payload["duration_minutes"]) if payload.get("duration_minutes") not in (None, "") else None,
                    "source_file_name": str(payload.get("source_file_name") or source.original_filename),
                    "source_url": payload.get("source_url") or source.source_url,
                    "license_type": payload.get("license_type") or None,
                    "preserve_original_layout": _v12_bool(payload.get("preserve_original_layout"), True),
                    "original_file_key": source.storage_key,
                    "status": "published",
                }
                existing_paper = db.query(V12Paper).filter_by(paper_code=paper_code).first()
                if existing_paper and not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行试卷编号重复")
                if existing_paper:
                    for key, value in paper_values.items():
                        setattr(existing_paper, key, value)
                    published_ids.append(existing_paper.id)
                else:
                    paper = V12Paper(**paper_values)
                    db.add(paper)
                    db.flush()
                    published_ids.append(paper.id)

            elif sheet.endswith("试卷题目"):
                paper_code = str(payload["paper_code"]).strip()
                paper = db.query(V12Paper).filter_by(paper_code=paper_code).first()
                if paper is None:
                    raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行找不到试卷元数据：{paper_code}")
                item_no = int(payload.get("item_no") or payload.get("question_no"))
                content_code = str(payload.get("content_code") or "").strip()
                linked_content = db.query(V12Content).filter_by(content_code=content_code).first() if content_code else None
                item_values = {
                    "paper_id": paper.id,
                    "item_no": item_no,
                    "content_id": linked_content.id if linked_content else None,
                    "section_name": str(payload.get("section_name") or payload.get("section") or "") or None,
                    "question_type": str(payload.get("question_type") or "") or None,
                    "score": float(payload["score"]) if payload.get("score") not in (None, "") else None,
                    "question_text": str(payload["question_text"]).strip(),
                    "answer_text": str(payload.get("answer_text") or payload.get("answer") or "") or None,
                    "explanation": str(payload.get("explanation") or "") or None,
                    "extract_to_bank": _v12_bool(payload.get("extract_to_bank")),
                }
                existing_item = db.query(V12PaperItem).filter_by(paper_id=paper.id, item_no=item_no).first()
                if existing_item and not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行试卷题号重复")
                if existing_item:
                    for key, value in item_values.items():
                        setattr(existing_item, key, value)
                    published_ids.append(existing_item.id)
                else:
                    paper_item = V12PaperItem(**item_values)
                    db.add(paper_item)
                    db.flush()
                    published_ids.append(paper_item.id)

            else:
                content_code = _v12_content_code(payload, sheet)
                if not content_code:
                    raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行缺少V1.2内容编号")
                grade_ids = [grade_numbers[number] for number in _v12_grade_numbers(payload, job.grade_id and next((g.grade_number for g in db.query(Grade).filter_by(id=job.grade_id).all()), None)) if number in grade_numbers]
                grade_id = grade_ids[0] if grade_ids else job.grade_id
                content_values = {
                    "content_code": content_code,
                    "subject_code": subject.code,
                    "content_type": sheet.split("_", 1)[1][:40],
                    "grade_id": grade_id,
                    "semester": str(payload.get("semester") or "") or None,
                    "payload": _v12_json_payload(payload),
                    "source_file_id": source.id,
                    "source_note": str(payload.get("source_note") or source.source_description),
                    "rights_basis": str(payload.get("rights_basis") or source.rights_basis),
                    "status": "published",
                }
                existing_content = db.query(V12Content).filter_by(content_code=content_code).first()
                if existing_content and not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行内容编号重复：{content_code}")
                if existing_content:
                    for key, value in content_values.items():
                        setattr(existing_content, key, value)
                    content = existing_content
                else:
                    content = V12Content(**content_values)
                    db.add(content)
                    db.flush()
                for linked_grade_id in grade_ids:
                    relation = db.query(V12ContentGrade).filter_by(content_id=content.id, grade_id=linked_grade_id).first()
                    if relation is None:
                        db.add(V12ContentGrade(content_id=content.id, grade_id=linked_grade_id, relation_type="applicable"))
                published_ids.append(content.id)
                legacy_sync_entries.append({
                    "sheet": sheet,
                    "payload": payload,
                    "content": content,
                    "row_no": record.row_no,
                })

            record.review_status = "published"

        if legacy_sync_entries:
            sync_v12_legacy_content(db, subject.code, source, legacy_sync_entries)
        job.status = "published"
        db.add(AdminAuditLog(
            admin_id=admin.id,
            action="import.published",
            target_type="import_job",
            target_id=str(job.id),
            details={"template_code": job.template_code, "published_count": len(published_ids)},
        ))
        db.commit()
        return {"id": job.id, "status": job.status, "published_count": len(published_ids)}

    if job.template_code == "reading_passage_v11":
        for record in records:
            payload = record.normalized_payload
            if record.review_status != "approved" or record.validation_errors:
                raise HTTPException(status_code=409, detail="任务中包含未通过审核或校验失败的记录")
            grade_number = payload.get("grade")
            grade_id = grade_numbers.get(grade_number) if grade_number is not None else job.grade_id
            if not payload.get("passage_code") or not payload.get("title") or not payload.get("body"):
                raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行阅读文章字段不完整")
            values = {
                "passage_code": str(payload["passage_code"]).strip(),
                "grade_id": grade_id,
                "subject_code": payload.get("subject") or "chinese",
                "title": str(payload["title"]).strip(),
                "body": str(payload["body"]).strip(),
                "genre": payload.get("genre") or None,
                "difficulty": payload.get("difficulty") or None,
                "semester": payload.get("semester") or None,
                "unit_name": payload.get("unit_name") or payload.get("unit") or None,
                "source_file_id": source.id,
                "source_note": payload["source_note"],
                "rights_basis": payload["rights_basis"],
                "status": "published",
            }
            content_hash = hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()
            existing = db.query(ReadingPassage).filter_by(passage_code=values["passage_code"]).first()
            if existing:
                if not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行阅读文章编号重复")
                existing.status = "published"
                existing.title = values["title"]
                existing.body = values["body"]
                existing.subject_code = values["subject_code"]
                existing.genre = values["genre"]
                existing.difficulty = values["difficulty"]
                existing.semester = values["semester"]
                existing.unit_name = values["unit_name"]
                existing.content_hash = content_hash
                record.review_status = "published"
                published_ids.append(existing.id)
                continue
            content = ReadingPassage(**values, content_hash=content_hash)
            db.add(content)
            db.flush()
            record.review_status = "published"
            published_ids.append(content.id)
        job.status = "published"
        db.add(AdminAuditLog(admin_id=admin.id, action="import.published", target_type="import_job", target_id=str(job.id), details={"template_code": job.template_code, "published_count": len(published_ids)}))
        db.commit()
        return {"id": job.id, "status": job.status, "published_count": len(published_ids)}

    if job.template_code == "reading_question_v11":
        for record in records:
            payload = record.normalized_payload
            if record.review_status != "approved" or record.validation_errors:
                raise HTTPException(status_code=409, detail="任务中包含未通过审核或校验失败的记录")
            passage_code = str(payload.get("passage_code") or "").strip()
            passage = db.query(ReadingPassage).filter_by(passage_code=passage_code, status="published").first()
            if passage is None:
                raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行关联阅读文章未发布：{passage_code}")
            try:
                question_no = int(payload["question_no"])
                points = int(payload["points"]) if payload.get("points") not in (None, "") else None
            except (KeyError, TypeError, ValueError):
                raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行题号或分值格式无效")
            options = payload.get("options_json")
            if isinstance(options, str) and options.strip():
                import json as json_module
                try:
                    options = json_module.loads(options)
                except json_module.JSONDecodeError:
                    raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行 options_json 无效")
            existing = db.query(ReadingQuestion).filter_by(passage_id=passage.id, question_no=question_no).first()
            if existing:
                if not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行阅读题目重复")
                existing.question_type = str(payload.get("question_type") or "").strip()
                existing.question_text = str(payload["question_text"]).strip()
                existing.options_json = options
                existing.answer = payload.get("answer") or None
                existing.explanation = payload.get("explanation") or None
                existing.points = points
            else:
                new_question = ReadingQuestion(
                    passage_id=passage.id,
                    question_no=question_no,
                    question_type=str(payload.get("question_type") or "").strip(),
                    question_text=str(payload["question_text"]).strip(),
                    options_json=options,
                    answer=payload.get("answer") or None,
                    explanation=payload.get("explanation") or None,
                    points=points,
                )
                db.add(new_question)
                db.flush()
            record.review_status = "published"
            published_ids.append(existing.id if existing else new_question.id)
        job.status = "published"
        db.add(AdminAuditLog(admin_id=admin.id, action="import.published", target_type="import_job", target_id=str(job.id), details={"template_code": job.template_code, "published_count": len(published_ids)}))
        db.commit()
        return {"id": job.id, "status": job.status, "published_count": len(published_ids)}

    if job.template_code == "writing_task_v11":
        for record in records:
            payload = record.normalized_payload
            if record.review_status != "approved" or record.validation_errors:
                raise HTTPException(status_code=409, detail="任务中包含未通过审核或校验失败的记录")
            grade_number = payload.get("grade")
            grade_id = grade_numbers.get(grade_number) if grade_number is not None else job.grade_id
            values = {
                "grade_id": grade_id,
                "subject_code": payload.get("subject") or "chinese",
                "genre": str(payload["genre"]).strip(),
                "title_or_prompt": str(payload["title_or_prompt"]).strip(),
                "requirements": payload.get("requirements") or None,
                "suggested_length": payload.get("suggested_length") or None,
                "writing_lines": int(payload["writing_lines"]) if payload.get("writing_lines") not in (None, "") else None,
                "outline_tips": payload.get("outline_tips") or None,
                "rubric": payload.get("rubric") or None,
                "picture_prompt": payload.get("picture_prompt") or None,
                "semester": payload.get("semester") or None,
                "unit_name": payload.get("unit_name") or payload.get("unit") or None,
                "source_file_id": source.id,
                "source_note": payload["source_note"],
                "rights_basis": payload["rights_basis"],
                "status": "published",
            }
            content_hash = hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()
            existing = db.query(WritingTask).filter_by(content_hash=content_hash).first()
            if existing:
                if not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行作文任务重复")
            else:
                content = WritingTask(**values, content_hash=content_hash)
                db.add(content)
                db.flush()
                existing = content
            record.review_status = "published"
            published_ids.append(existing.id)
        job.status = "published"
        db.add(AdminAuditLog(admin_id=admin.id, action="import.published", target_type="import_job", target_id=str(job.id), details={"template_code": job.template_code, "published_count": len(published_ids)}))
        db.commit()
        return {"id": job.id, "status": job.status, "published_count": len(published_ids)}

    if job.template_code == "english_exercise_v11":
        for record in records:
            payload = record.normalized_payload
            if record.review_status != "approved" or record.validation_errors:
                raise HTTPException(status_code=409, detail="任务中包含未通过审核或校验失败的记录")
            grade_number = payload.get("grade")
            grade_id = grade_numbers.get(grade_number) if grade_number is not None else job.grade_id
            values = {
                "grade_id": grade_id,
                "unit_name": payload.get("unit") or None,
                "exercise_type": str(payload["exercise_type"]).strip(),
                "prompt": str(payload["prompt"]).strip(),
                "answer": str(payload["answer"]).strip(),
                "explanation": payload.get("explanation") or None,
                "difficulty": payload.get("difficulty") or None,
                "source_file_id": source.id,
                "source_note": payload["source_note"],
                "rights_basis": payload["rights_basis"],
                "status": "published",
            }
            content_hash = hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()
            existing = db.query(EnglishExercise).filter_by(content_hash=content_hash).first()
            if existing:
                if not job.replace_existing:
                    raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行英语练习重复")
            else:
                content = EnglishExercise(**values, content_hash=content_hash)
                db.add(content)
                db.flush()
                existing = content
            record.review_status = "published"
            published_ids.append(existing.id)
        job.status = "published"
        db.add(AdminAuditLog(admin_id=admin.id, action="import.published", target_type="import_job", target_id=str(job.id), details={"template_code": job.template_code, "published_count": len(published_ids)}))
        db.commit()
        return {"id": job.id, "status": job.status, "published_count": len(published_ids)}

    for record in records:
        payload = record.normalized_payload
        if record.review_status != "approved" or record.validation_errors:
            raise HTTPException(status_code=409, detail="任务中包含未通过审核或校验失败的记录")
        if not payload.get("source_note", "").strip() or not payload.get("rights_basis", "").strip():
            raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行缺少来源或授权依据")
        grade_number = payload.get("grade")
        grade_id = grade_numbers.get(grade_number) if grade_number is not None else job.grade_id
        if grade_number is not None and grade_id is None:
            raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行年级字典尚未配置")
        if subject.code == "math" and grade_id is None:
            raise HTTPException(status_code=422, detail=f"第 {record.row_no} 行缺少年级")
        values = _content_values(subject.code, payload, source.id, grade_id)
        content_hash = hashlib.sha256(
            json.dumps(values, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        existing = db.query(content_model).filter_by(content_hash=content_hash).first()
        if existing:
            if job.replace_existing:
                record.review_status = "published"
                published_ids.append(existing.id)
                continue
            raise HTTPException(status_code=409, detail=f"第 {record.row_no} 行内容重复")
        content = content_model(**values, content_hash=content_hash)
        db.add(content)
        db.flush()
        record.review_status = "published"
        published_ids.append(content.id)
        db.add(
            ContentAuditLog(
                entity_type=subject.code,
                entity_id=content.id,
                action="published",
                before_json=None,
                after_json=values,
                operator_admin_id=admin.id,
            )
        )
    job.status = "published"
    db.add(
        AdminAuditLog(
            admin_id=admin.id,
            action="import.published",
            target_type="import_job",
            target_id=str(job.id),
            details={"published_count": len(published_ids)},
        )
    )
    db.commit()
    return {"id": job.id, "status": job.status, "published_count": len(published_ids)}
