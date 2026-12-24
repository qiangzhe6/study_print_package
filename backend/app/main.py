from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.models.models import PrintJob
from app.services.user_tracking import resolve_user
from app.schemas.math import MathGenerateRequest, MathQuestionResponse, GenerationFailureResponse
from app.services.math_engine import GenerationFailure, MathConfig, generate_math
from app.services.pdf_service import render_math_pdf, save_temporary_pdf
from app.schemas.print import PrintRequest, PrintCreateResponse
from app.api.admin import router as admin_router
from app.api.chinese import router as chinese_router
from app.api.english import router as english_router
from app.api.catalog import router as catalog_router
from app.api.print_jobs import router as print_jobs_router
from app.api.reading_writing import router as reading_writing_router
from app.api.english_exercises import router as english_exercises_router
from app.api.assembly import router as assembly_router
from app.api.print_job_status import router as print_job_status_router
from app.api.admin_ops import router as admin_ops_router
from app.api.mini_users import router as mini_users_router
from fastapi import UploadFile, File, Depends
from app.core.dependencies import require_admin, require_permission
from app.core.password import verify_password
from app.core.security import create_admin_token
from app.schemas.common import AdminLoginRequest, AdminLoginResponse
from app.schemas.import_ import ImportCreateRequest
from app.services.import_service import validate_upload, save_private_upload, parse_supported_file
from fastapi.responses import FileResponse

app = FastAPI(title=settings.app_name, version="1.0.0")
_print_jobs: dict[str, tuple[object, object]] = {}
app.state.print_jobs = _print_jobs

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(admin_router)
app.include_router(chinese_router)
app.include_router(english_router)
app.include_router(catalog_router)
app.include_router(print_jobs_router)
app.include_router(reading_writing_router)
app.include_router(english_exercises_router)
app.include_router(assembly_router)
app.include_router(print_job_status_router)
app.include_router(admin_ops_router)
app.include_router(mini_users_router)


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.environment}


@app.post("/api/v1/math/generate", response_model=list[MathQuestionResponse] | GenerationFailureResponse)
def math_generate(request: MathGenerateRequest):
    result = generate_math(MathConfig(
        grade=request.grade,
        operations=tuple(request.operations),
        count=request.count,
        operand_digits=tuple(request.operand_digits) if request.operand_digits else None,
        left_digits=request.left_digits,
        right_digits=request.right_digits,
        difficulty=request.difficulty,
        carry_borrow=request.carry_borrow,
        add_carry=request.add_carry,
        subtract_borrow=request.subtract_borrow,
        division_mode=request.division_mode,
        result_range=request.result_range,
        deduplicate=request.deduplicate,
        seed=request.seed,
    ))
    if isinstance(result, GenerationFailure):
        return GenerationFailureResponse(code=result.code, message=result.message)
    return [
        MathQuestionResponse(
            number=q.number,
            operation=q.operation,
            left=q.left,
            right=q.right,
            answer=q.answer,
            remainder=q.remainder,
            expression=q.expression(),
            answer_text=q.answer_text(),
        )
        for q in result
    ]


@app.post("/api/v1/prints", response_model=PrintCreateResponse)
def create_print(request: PrintRequest, http_request: Request, db: Session = Depends(get_db)):
    questions = [question.model_dump() for question in request.questions]
    pdf_bytes = render_math_pdf(
        questions,
        title=request.title,
        grade=request.grade,
        include_name_date=request.include_name_date,
        include_answer_sheet=request.include_answer_sheet,
        margin_mm=request.margin_mm,
        layout=request.layout,
    )
    job_id, path = save_temporary_pdf(pdf_bytes)
    _print_jobs[job_id] = (path, pdf_bytes)
    try:
        user = resolve_user(db, http_request, request.model_dump())
        db.add(
            PrintJob(
                user_id=user.id if user else None,
                content_type="math_oral",
                template_code="math_oral_v1",
                settings_json={
                    "subject": "math",
                    "grade": request.grade,
                    "layout": request.layout,
                    "include_answer_sheet": request.include_answer_sheet,
                    "margin_mm": request.margin_mm,
                },
                record_snapshot={"title": request.title, "questions": questions},
                pdf_storage_key=job_id,
                status="completed",
            )
        )
        db.commit()
    except SQLAlchemyError:
        # Printing must not fail just because usage tracking is unavailable.
        db.rollback()
    return PrintCreateResponse(
        id=job_id,
        status="completed",
        download_url=f"/api/v1/prints/{job_id}",
        expires_minutes=settings.pdf_expire_minutes,
    )


@app.get("/api/v1/prints/{print_id}")
def download_print(print_id: str):
    job = _print_jobs.get(print_id)
    if job is None:
        raise HTTPException(status_code=404, detail="打印文件不存在或已过期")
    path, _ = job
    if not path.exists():
        raise HTTPException(status_code=404, detail="打印文件不存在或已过期")
    return FileResponse(path, media_type="application/pdf", filename=f"{print_id}.pdf")


_import_jobs: dict[int, dict] = {}
_staging_records: dict[int, dict] = {}
_next_import_id = 1


@app.post("/api/v1/admin/auth/login", response_model=AdminLoginResponse)
def admin_login(request: AdminLoginRequest):
    if not settings.admin_username or not settings.admin_password_hash:
        raise HTTPException(status_code=503, detail="管理员账号未通过安全环境变量配置")
    if request.username != settings.admin_username:
        raise HTTPException(status_code=401, detail="账号或密码错误")
    if not verify_password(request.password, settings.admin_password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    token = create_admin_token(admin_id=1, role_code="super_admin")
    return AdminLoginResponse(access_token=token)


@app.post("/api/v1/admin/import-jobs")
def create_import_job(request: ImportCreateRequest, admin: dict = require_permission("imports.manage")):
    global _next_import_id
    job_id = _next_import_id
    _next_import_id += 1
    _import_jobs[job_id] = {
        "id": job_id,
        "subject": request.subject,
        "content_type": request.content_type,
        "source_description": request.source_description,
        "rights_basis": request.rights_basis,
        "grade": request.grade,
        "status": "created",
        "staging": [],
    }
    return _import_jobs[job_id]


@app.post("/api/v1/admin/import-jobs/{job_id}/file")
def upload_import_file(job_id: int, file: UploadFile = File(...), admin: dict = require_permission("imports.manage")):
    if job_id not in _import_jobs:
        raise HTTPException(status_code=404, detail="导入任务不存在")
    content = file.file.read()
    try:
        file_hash = validate_upload(file.filename or "", file.content_type or "", content)
        path = save_private_upload(file.filename or "upload", content, file_hash)
        records = parse_supported_file(file.filename or "upload", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    for index, record in enumerate(records, start=1):
        record_id = len(_staging_records) + 1
        errors = []
        normalized = dict(record)
        if not str(normalized.get("content") or normalized.get("stem") or next(iter(normalized.values()), "")).strip():
            errors.append("缺少资料内容")
        _staging_records[record_id] = {
            "id": record_id,
            "import_job_id": job_id,
            "row_no": record.get("row_no", index),
            "raw_payload": record,
            "normalized_payload": normalized,
            "validation_errors": errors,
            "review_status": "pending",
        }
        _import_jobs[job_id]["staging"].append(record_id)
    _import_jobs[job_id]["status"] = "review_required" if records else "failed"
    _import_jobs[job_id]["source_file"] = str(path)
    _import_jobs[job_id]["file_hash"] = file_hash
    _import_jobs[job_id]["total_rows"] = len(records)
    return {"job_id": job_id, "status": _import_jobs[job_id]["status"], "total_rows": len(records), "staging_ids": _import_jobs[job_id]["staging"]}


@app.get("/api/v1/admin/import-jobs/{job_id}")
def get_import_job(job_id: int, admin: dict = require_permission("imports.manage")):
    if job_id not in _import_jobs:
        raise HTTPException(status_code=404, detail="导入任务不存在")
    job = dict(_import_jobs[job_id])
    job["staging"] = [_staging_records[record_id] for record_id in job["staging"]]
    return job


@app.post("/api/v1/admin/staging/{record_id}/approve")
def approve_staging(record_id: int, admin: dict = require_permission("content.review")):
    record = _staging_records.get(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="待审核记录不存在")
    if record["validation_errors"]:
        raise HTTPException(status_code=400, detail="存在校验错误，不能审核通过")
    record["review_status"] = "approved"
    return record


@app.post("/api/v1/admin/staging/{record_id}/reject")
def reject_staging(record_id: int, reason: str = "", admin: dict = require_permission("content.review")):
    record = _staging_records.get(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="待审核记录不存在")
    record["review_status"] = "rejected"
    record["reject_reason"] = reason
    return record
