from datetime import datetime
from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Index, Integer, JSON, Numeric, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    openid_hash: Mapped[str | None] = mapped_column(String(128), unique=True)
    unionid_hash: Mapped[str | None] = mapped_column(String(128))
    client_id_hash: Mapped[str | None] = mapped_column(String(128), unique=True)
    nickname: Mapped[str | None] = mapped_column(String(80))
    gender: Mapped[str | None] = mapped_column(String(10))
    age: Mapped[int | None] = mapped_column(Integer)
    region: Mapped[str | None] = mapped_column(String(120))
    device_model: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    last_active_at: Mapped[datetime | None]
    __table_args__ = (
        CheckConstraint("status IN ('active','disabled','deleted')", name="ck_users_status"),
        CheckConstraint("gender IS NULL OR gender IN ('男','女','保密')", name="ck_users_gender"),
        CheckConstraint("age IS NULL OR (age BETWEEN 1 AND 120)", name="ck_users_age"),
    )


class MiniUserVisit(Base):
    __tablename__ = "mini_user_visits"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    visited_at: Mapped[datetime] = mapped_column(default=func.now())
    device_model: Mapped[str | None] = mapped_column(String(120))
    __table_args__ = (
        Index("idx_mini_user_visits_user_time", "user_id", "visited_at"),
        Index("idx_mini_user_visits_visited_at", "visited_at"),
    )


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role_code: Mapped[str] = mapped_column(String(40), unique=True)
    role_name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(default=func.now())


class Permission(Base):
    __tablename__ = "permissions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    permission_code: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str | None] = mapped_column(String(200))


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)


class Admin(Base):
    __tablename__ = "admins"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str | None] = mapped_column(String(80))
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id"))
    status: Mapped[str] = mapped_column(String(20), default="active")
    last_login_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    __table_args__ = (CheckConstraint("status IN ('active','disabled')", name="ck_admins_status"),)


class Subject(Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(40))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (CheckConstraint("code IN ('math','chinese','english')", name="ck_subjects_code"),)


class Grade(Base):
    __tablename__ = "grades"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    grade_number: Mapped[int] = mapped_column(SmallInteger, unique=True)
    display_name: Mapped[str] = mapped_column(String(20))
    __table_args__ = (CheckConstraint("grade_number BETWEEN 1 AND 6", name="ck_grades_number"),)


class TextbookVersion(Base):
    __tablename__ = "textbook_versions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    publisher: Mapped[str | None] = mapped_column(String(100))
    region: Mapped[str | None] = mapped_column(String(100))
    edition: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(default=func.now())


class ContentCategory(Base):
    __tablename__ = "content_categories"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("content_categories.id"))
    category_type: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class SourceFile(Base):
    __tablename__ = "source_files"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(Text)
    file_hash: Mapped[str] = mapped_column(String(64), unique=True)
    mime_type: Mapped[str | None] = mapped_column(String(120))
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    source_description: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    uploader_admin_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    uploaded_at: Mapped[datetime] = mapped_column(default=func.now())


class ImportJob(Base):
    __tablename__ = "import_jobs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_file_id: Mapped[int] = mapped_column(ForeignKey("source_files.id"))
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    content_type: Mapped[str] = mapped_column(String(40))
    template_code: Mapped[str | None] = mapped_column(String(60))
    replace_existing: Mapped[bool] = mapped_column(Boolean, default=False)
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    textbook_version_id: Mapped[int | None] = mapped_column(ForeignKey("textbook_versions.id"))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(30), default="uploaded")
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, default=0)
    error_summary: Mapped[list] = mapped_column(JSONB, default=list)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    completed_at: Mapped[datetime | None]
    __table_args__ = (CheckConstraint("status IN ('created','uploaded','parsing','parsed','review_required','approved','published','rejected','failed','cancelled')", name="ck_import_status"),)


class StagingRecord(Base):
    __tablename__ = "staging_records"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    import_job_id: Mapped[int] = mapped_column(ForeignKey("import_jobs.id", ondelete="CASCADE"))
    row_no: Mapped[int] = mapped_column(Integer)
    raw_payload: Mapped[dict] = mapped_column(JSONB)
    normalized_payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    validation_errors: Mapped[list] = mapped_column(JSONB, default=list)
    review_status: Mapped[str] = mapped_column(String(20), default="pending")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    reviewed_at: Mapped[datetime | None]
    __table_args__ = (UniqueConstraint("import_job_id", "row_no", name="uq_staging_job_row"), CheckConstraint("review_status IN ('pending','approved','rejected','published')", name="ck_staging_status"))


class MathWordProblem(Base):
    __tablename__ = "math_word_problems"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    grade_id: Mapped[int] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    textbook_version_id: Mapped[int | None] = mapped_column(ForeignKey("textbook_versions.id"))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    knowledge_point: Mapped[str | None] = mapped_column(String(120))
    knowledge_tags: Mapped[list] = mapped_column(JSONB, default=list)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    options_json: Mapped[list | dict | None] = mapped_column(JSONB)
    question_type: Mapped[str] = mapped_column(String(60))
    difficulty: Mapped[str | None] = mapped_column(String(20))
    stem: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    updated_at: Mapped[datetime] = mapped_column(default=func.now(), onupdate=func.now())
    __table_args__ = (CheckConstraint("status IN ('draft','review','published','disabled')", name="ck_math_status"), Index("idx_math_problem_filters", "grade_id", "semester", "question_type", "difficulty", "status"), Index("idx_math_problem_hash", "content_hash"))


class ChineseItem(Base):
    __tablename__ = "chinese_items"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    item_type: Mapped[str] = mapped_column(String(40))
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    textbook_version_id: Mapped[int | None] = mapped_column(ForeignKey("textbook_versions.id"))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    lesson_name: Mapped[str | None] = mapped_column(String(160))
    title: Mapped[str | None] = mapped_column(String(255))
    content: Mapped[str] = mapped_column(Text)
    pinyin: Mapped[str | None] = mapped_column(Text)
    annotation: Mapped[str | None] = mapped_column(Text)
    character_category: Mapped[str | None] = mapped_column(String(20))
    radical: Mapped[str | None] = mapped_column(String(40))
    stroke_count: Mapped[int | None] = mapped_column(Integer)
    structure: Mapped[str | None] = mapped_column(String(40))
    stroke_order: Mapped[str | None] = mapped_column(Text)
    words_json: Mapped[list | None] = mapped_column(JSONB)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    dictation_prompt: Mapped[str | None] = mapped_column(Text)
    memorize_scope: Mapped[str | None] = mapped_column(Text)
    prompt_mode: Mapped[str | None] = mapped_column(String(30))
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    updated_at: Mapped[datetime] = mapped_column(default=func.now(), onupdate=func.now())
    __table_args__ = (CheckConstraint("item_type IN ('character','word','poem','article','dictation')", name="ck_chinese_type"), CheckConstraint("status IN ('draft','review','published','disabled')", name="ck_chinese_status"), Index("idx_chinese_items_filters", "item_type", "grade_id", "semester", "status"))


class ReadingPassage(Base):
    __tablename__ = "reading_passages"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    passage_code: Mapped[str] = mapped_column(String(80), unique=True)
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    subject_code: Mapped[str] = mapped_column(String(20), default="chinese")
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    genre: Mapped[str | None] = mapped_column(String(40))
    difficulty: Mapped[str | None] = mapped_column(String(20))
    semester: Mapped[str | None] = mapped_column(String(20))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))


class ReadingQuestion(Base):
    __tablename__ = "reading_questions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    passage_id: Mapped[int] = mapped_column(ForeignKey("reading_passages.id", ondelete="CASCADE"))
    question_no: Mapped[int] = mapped_column(Integer)
    question_type: Mapped[str] = mapped_column(String(40))
    question_text: Mapped[str] = mapped_column(Text)
    options_json: Mapped[list | dict | None] = mapped_column(JSONB)
    answer: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    points: Mapped[int | None] = mapped_column(Integer)


class WritingTask(Base):
    __tablename__ = "writing_tasks"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    subject_code: Mapped[str] = mapped_column(String(20), default="chinese")
    genre: Mapped[str] = mapped_column(String(40))
    title_or_prompt: Mapped[str] = mapped_column(String(255))
    requirements: Mapped[str | None] = mapped_column(Text)
    suggested_length: Mapped[str | None] = mapped_column(String(40))
    writing_lines: Mapped[int | None] = mapped_column(Integer)
    outline_tips: Mapped[str | None] = mapped_column(Text)
    rubric: Mapped[str | None] = mapped_column(Text)
    picture_prompt: Mapped[str | None] = mapped_column(Text)
    semester: Mapped[str | None] = mapped_column(String(20))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))


class EnglishItem(Base):
    __tablename__ = "english_items"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    item_type: Mapped[str] = mapped_column(String(40))
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    textbook_version_id: Mapped[int | None] = mapped_column(ForeignKey("textbook_versions.id"))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    english_text: Mapped[str] = mapped_column(Text)
    chinese_meaning: Mapped[str | None] = mapped_column(Text)
    phonetic: Mapped[str | None] = mapped_column(String(255))
    part_of_speech: Mapped[str | None] = mapped_column(String(80))
    example_sentence: Mapped[str | None] = mapped_column(Text)
    plural_form: Mapped[str | None] = mapped_column(String(120))
    past_form: Mapped[str | None] = mapped_column(String(120))
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    updated_at: Mapped[datetime] = mapped_column(default=func.now(), onupdate=func.now())
    __table_args__ = (CheckConstraint("item_type IN ('word','phrase','sentence')", name="ck_english_type"), CheckConstraint("status IN ('draft','review','published','disabled')", name="ck_english_status"), Index("idx_english_items_filters", "item_type", "grade_id", "semester", "status"))


class EnglishExercise(Base):
    __tablename__ = "english_exercises"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    unit_name: Mapped[str | None] = mapped_column(String(120))
    exercise_type: Mapped[str] = mapped_column(String(40))
    prompt: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[str | None] = mapped_column(String(20))
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))


class MathGenerationRecord(Base):
    __tablename__ = "math_generation_records"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    config_json: Mapped[dict] = mapped_column(JSONB)
    questions_json: Mapped[list] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    __table_args__ = (Index("idx_math_generation_user_date", "user_id", "created_at"),)


class PrintJob(Base):
    __tablename__ = "print_jobs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    content_type: Mapped[str] = mapped_column(String(40))
    template_code: Mapped[str | None] = mapped_column(String(60))
    settings_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    record_snapshot: Mapped[dict] = mapped_column(JSONB)
    pdf_storage_key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    expires_at: Mapped[datetime | None]
    __table_args__ = (CheckConstraint("status IN ('queued','processing','completed','failed','expired')", name="ck_print_status"),)


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(40))
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    admin_reply: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    handled_by: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    handled_at: Mapped[datetime | None]
    __table_args__ = (CheckConstraint("status IN ('pending','processing','resolved','closed')", name="ck_feedback_status"),)


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str | None] = mapped_column(String(80))
    target_id: Mapped[str | None] = mapped_column(String(120))
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    __table_args__ = (Index("idx_admin_audit_date", "created_at"),)


class ContentAuditLog(Base):
    __tablename__ = "content_audit_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(40))
    before_json: Mapped[dict | None] = mapped_column(JSONB)
    after_json: Mapped[dict | None] = mapped_column(JSONB)
    operator_admin_id: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    __table_args__ = (Index("idx_content_audit_entity", "entity_type", "entity_id", "created_at"),)


class SystemConfig(Base):
    __tablename__ = "system_configs"
    config_key: Mapped[str] = mapped_column(String(120), primary_key=True)
    config_value_json: Mapped[dict] = mapped_column(JSONB)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("admins.id"))
    updated_at: Mapped[datetime] = mapped_column(default=func.now(), onupdate=func.now())


class CurriculumUnit(Base):
    __tablename__ = "curriculum_units"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    unit_code: Mapped[str] = mapped_column(String(80), unique=True)
    subject_code: Mapped[str] = mapped_column(String(20))
    grade_id: Mapped[int] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str] = mapped_column(String(20))
    unit_no: Mapped[int] = mapped_column(Integer)
    unit_name: Mapped[str] = mapped_column(String(120))
    theme: Mapped[str | None] = mapped_column(String(160))
    knowledge_points: Mapped[list] = mapped_column(JSONB, default=list)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    updated_at: Mapped[datetime] = mapped_column(default=func.now(), onupdate=func.now())
    __table_args__ = (
        CheckConstraint("subject_code IN ('math','chinese','english')", name="ck_curriculum_units_subject"),
        CheckConstraint("semester IN ('上册','下册')", name="ck_curriculum_units_semester"),
        CheckConstraint("status IN ('draft','review','published','disabled')", name="ck_curriculum_units_status"),
        UniqueConstraint("subject_code", "grade_id", "semester", "unit_name", name="uq_curriculum_unit_name"),
        Index("idx_curriculum_units_filters", "subject_code", "grade_id", "semester", "status"),
    )


class V12Content(Base):
    __tablename__ = "v12_contents"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    content_code: Mapped[str] = mapped_column(String(80), unique=True)
    subject_code: Mapped[str] = mapped_column(String(20))
    content_type: Mapped[str] = mapped_column(String(40))
    grade_id: Mapped[int | None] = mapped_column(ForeignKey("grades.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    textbook_version_id: Mapped[int | None] = mapped_column(ForeignKey("textbook_versions.id"))
    unit_code: Mapped[str | None] = mapped_column(String(80))
    lesson_code: Mapped[str | None] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    source_file_id: Mapped[int | None] = mapped_column(ForeignKey("source_files.id"))
    source_note: Mapped[str | None] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content_hash: Mapped[str | None] = mapped_column(String(64))
    legacy_table: Mapped[str | None] = mapped_column(String(80))
    legacy_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(default=func.now())
    updated_at: Mapped[datetime] = mapped_column(default=func.now(), onupdate=func.now())
    __table_args__ = (Index("idx_v12_content_filters", "subject_code", "content_type", "grade_id", "status"), Index("idx_v12_content_legacy", "legacy_table", "legacy_id"))


class V12ContentGrade(Base):
    __tablename__ = "v12_content_grades"
    content_id: Mapped[int] = mapped_column(ForeignKey("v12_contents.id", ondelete="CASCADE"), primary_key=True)
    grade_id: Mapped[int] = mapped_column(ForeignKey("grades.id", ondelete="CASCADE"), primary_key=True)
    relation_type: Mapped[str] = mapped_column(String(20), default="applicable")


class V12ContentTextbookRelation(Base):
    __tablename__ = "v12_content_textbook_relations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    relation_code: Mapped[str] = mapped_column(String(80), unique=True)
    content_id: Mapped[int] = mapped_column(ForeignKey("v12_contents.id", ondelete="CASCADE"))
    textbook_version_id: Mapped[int | None] = mapped_column(ForeignKey("textbook_versions.id"))
    semester: Mapped[str | None] = mapped_column(String(20))
    unit_code: Mapped[str | None] = mapped_column(String(80))
    lesson_code: Mapped[str | None] = mapped_column(String(80))
    relation_type: Mapped[str] = mapped_column(String(40), default="textbook")
    relation_note: Mapped[str | None] = mapped_column(Text)


class V12SpecialTag(Base):
    __tablename__ = "v12_special_tags"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tag_code: Mapped[str] = mapped_column(String(80), unique=True)
    tag_type: Mapped[str] = mapped_column(String(40))
    tag_name: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class V12ContentTagRelation(Base):
    __tablename__ = "v12_content_tag_relations"
    content_id: Mapped[int] = mapped_column(ForeignKey("v12_contents.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey("v12_special_tags.id", ondelete="CASCADE"), primary_key=True)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    relation_note: Mapped[str | None] = mapped_column(Text)


class V12ContentSource(Base):
    __tablename__ = "v12_content_sources"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    content_id: Mapped[int] = mapped_column(ForeignKey("v12_contents.id", ondelete="CASCADE"))
    source_name: Mapped[str] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(Text)
    author_org: Mapped[str | None] = mapped_column(String(255))
    license_type: Mapped[str] = mapped_column(String(80))
    license_url: Mapped[str | None] = mapped_column(Text)
    license_evidence: Mapped[str | None] = mapped_column(Text)
    commercial_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=True)
    collected_at: Mapped[datetime | None]


class V12Paper(Base):
    __tablename__ = "v12_papers"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    paper_code: Mapped[str] = mapped_column(String(80), unique=True)
    subject_code: Mapped[str] = mapped_column(String(20))
    paper_title: Mapped[str] = mapped_column(String(255))
    grade_scope: Mapped[str | None] = mapped_column(String(40))
    semester: Mapped[str | None] = mapped_column(String(20))
    paper_type: Mapped[str | None] = mapped_column(String(40))
    total_score: Mapped[float | None] = mapped_column(Numeric(8, 2))
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    source_file_name: Mapped[str | None] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(Text)
    license_type: Mapped[str | None] = mapped_column(String(80))
    preserve_original_layout: Mapped[bool] = mapped_column(Boolean, default=True)
    original_file_key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_at: Mapped[datetime] = mapped_column(default=func.now())


class V12PaperItem(Base):
    __tablename__ = "v12_paper_items"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("v12_papers.id", ondelete="CASCADE"))
    item_no: Mapped[int] = mapped_column(Integer)
    content_id: Mapped[int | None] = mapped_column(ForeignKey("v12_contents.id"))
    section_name: Mapped[str | None] = mapped_column(String(120))
    question_type: Mapped[str | None] = mapped_column(String(40))
    score: Mapped[float | None] = mapped_column(Numeric(8, 2))
    question_text: Mapped[str] = mapped_column(Text)
    answer_text: Mapped[str | None] = mapped_column(Text)
    explanation: Mapped[str | None] = mapped_column(Text)
    extract_to_bank: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("paper_id", "item_no", name="uq_v12_paper_item_no"),)


class V12MathGenerationRule(Base):
    __tablename__ = "v12_math_generation_rules"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    rule_code: Mapped[str] = mapped_column(String(80), unique=True)
    grade_scope: Mapped[str] = mapped_column(String(40))
    calculation_type: Mapped[str] = mapped_column(String(40))
    operators: Mapped[list] = mapped_column(JSONB, default=list)
    number_min: Mapped[int | None] = mapped_column(Integer)
    number_max: Mapped[int | None] = mapped_column(Integer)
    digit_scope: Mapped[str | None] = mapped_column(String(40))
    denominator_scope: Mapped[str | None] = mapped_column(String(40))
    step_count: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[str | None] = mapped_column(String(20))
    allow_parentheses: Mapped[bool] = mapped_column(Boolean, default=False)
    question_count_default: Mapped[int] = mapped_column(Integer, default=10)
    answer_rule: Mapped[str | None] = mapped_column(Text)
    dedup_rule: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="draft")
