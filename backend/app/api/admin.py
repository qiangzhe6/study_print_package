import hashlib
import json
from datetime import datetime, timezone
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
)
from app.schemas.common import AdminLoginRequest, AdminLoginResponse
from app.schemas.import_ import ImportRecordUpdate
from app.services.import_service import (
    MAX_FILE_BYTES,
    parse_supported_file,
    save_private_upload,
    validate_upload,
)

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
    admin.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return AdminLoginResponse(
        access_token=create_admin_token(admin.id, role.role_code),
        admin_id=admin.id,
        username=admin.username,
        display_name=admin.display_name,
        role_code=role.role_code,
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
def download_v12_unified_template():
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
    field_limits = {
        "semester": 20,
        "unit_name": 120,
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
    for raw in raw_rows:
        row_no = int(raw.get("row_no", len(records) + 1))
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
        return {
            **common,
            "item_type": str(payload["item_type"]).strip(),
            "lesson_name": payload.get("lesson_name") or None,
            "title": payload.get("title") or None,
            "content": str(payload["content"]).strip(),
            "pinyin": payload.get("pinyin") or None,
            "annotation": payload.get("annotation") or payload.get("meaning") or None,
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
    }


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
                "title": str(payload["title"]).strip(),
                "body": str(payload["body"]).strip(),
                "genre": payload.get("genre") or None,
                "difficulty": payload.get("difficulty") or None,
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
                "genre": str(payload["genre"]).strip(),
                "title_or_prompt": str(payload["title_or_prompt"]).strip(),
                "requirements": payload.get("requirements") or None,
                "suggested_length": payload.get("suggested_length") or None,
                "writing_lines": int(payload["writing_lines"]) if payload.get("writing_lines") not in (None, "") else None,
                "outline_tips": payload.get("outline_tips") or None,
                "rubric": payload.get("rubric") or None,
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
