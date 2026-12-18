-- 小学学习打印助手 V1.0 PostgreSQL 参考结构
-- 生产使用前：在测试库执行迁移、审查索引/权限/备份策略；不要直接覆盖已有生产库。
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  openid_hash VARCHAR(128) UNIQUE,
  unionid_hash VARCHAR(128),
  nickname VARCHAR(80),
  status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled','deleted')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  last_active_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS roles (
  id BIGSERIAL PRIMARY KEY,
  role_code VARCHAR(40) NOT NULL UNIQUE,
  role_name VARCHAR(80) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS permissions (
  id BIGSERIAL PRIMARY KEY,
  permission_code VARCHAR(80) NOT NULL UNIQUE,
  description VARCHAR(200)
);

CREATE TABLE IF NOT EXISTS role_permissions (
  role_id BIGINT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  permission_id BIGINT NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
  PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE IF NOT EXISTS admins (
  id BIGSERIAL PRIMARY KEY,
  username VARCHAR(80) NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  display_name VARCHAR(80),
  role_id BIGINT REFERENCES roles(id),
  status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled')),
  last_login_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS subjects (
  id BIGSERIAL PRIMARY KEY,
  code VARCHAR(20) NOT NULL UNIQUE CHECK (code IN ('math','chinese','english')),
  name VARCHAR(40) NOT NULL,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  sort_order INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS grades (
  id BIGSERIAL PRIMARY KEY,
  grade_number SMALLINT NOT NULL UNIQUE CHECK (grade_number BETWEEN 1 AND 6),
  display_name VARCHAR(20) NOT NULL
);

CREATE TABLE IF NOT EXISTS textbook_versions (
  id BIGSERIAL PRIMARY KEY,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  publisher VARCHAR(100),
  region VARCHAR(100),
  edition VARCHAR(100),
  status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS content_categories (
  id BIGSERIAL PRIMARY KEY,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  parent_id BIGINT REFERENCES content_categories(id),
  category_type VARCHAR(40) NOT NULL,
  name VARCHAR(120) NOT NULL,
  sort_order INT NOT NULL DEFAULT 0,
  enabled BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS source_files (
  id BIGSERIAL PRIMARY KEY,
  original_filename VARCHAR(255) NOT NULL,
  storage_key TEXT NOT NULL,
  file_hash CHAR(64) NOT NULL,
  mime_type VARCHAR(120),
  file_size_bytes BIGINT,
  source_description TEXT NOT NULL,
  source_url TEXT,
  rights_basis TEXT NOT NULL,
  uploader_admin_id BIGINT REFERENCES admins(id),
  uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(file_hash)
);

CREATE TABLE IF NOT EXISTS import_jobs (
  id BIGSERIAL PRIMARY KEY,
  source_file_id BIGINT NOT NULL REFERENCES source_files(id),
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  content_type VARCHAR(40) NOT NULL,
  grade_id BIGINT REFERENCES grades(id),
  semester VARCHAR(20),
  textbook_version_id BIGINT REFERENCES textbook_versions(id),
  unit_name VARCHAR(120),
  status VARCHAR(30) NOT NULL DEFAULT 'uploaded' CHECK (status IN ('created','uploaded','parsing','parsed','review_required','approved','published','rejected','failed','cancelled')),
  total_rows INT NOT NULL DEFAULT 0,
  valid_rows INT NOT NULL DEFAULT 0,
  error_rows INT NOT NULL DEFAULT 0,
  error_summary JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_by BIGINT REFERENCES admins(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS staging_records (
  id BIGSERIAL PRIMARY KEY,
  import_job_id BIGINT NOT NULL REFERENCES import_jobs(id) ON DELETE CASCADE,
  row_no INT NOT NULL,
  raw_payload JSONB NOT NULL,
  normalized_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  validation_errors JSONB NOT NULL DEFAULT '[]'::jsonb,
  review_status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','approved','rejected','published')),
  reviewed_by BIGINT REFERENCES admins(id),
  reviewed_at TIMESTAMPTZ,
  UNIQUE(import_job_id, row_no)
);

CREATE TABLE IF NOT EXISTS math_word_problems (
  id BIGSERIAL PRIMARY KEY,
  grade_id BIGINT NOT NULL REFERENCES grades(id),
  semester VARCHAR(20),
  textbook_version_id BIGINT REFERENCES textbook_versions(id),
  unit_name VARCHAR(120),
  knowledge_point VARCHAR(120),
  question_type VARCHAR(60) NOT NULL,
  difficulty VARCHAR(20) CHECK (difficulty IN ('basic','intermediate','advanced')),
  stem TEXT NOT NULL,
  answer TEXT,
  explanation TEXT,
  source_file_id BIGINT REFERENCES source_files(id),
  source_note TEXT,
  rights_basis TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','review','published','disabled')),
  content_hash CHAR(64),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_math_problem_filters ON math_word_problems(grade_id, semester, question_type, difficulty, status);
CREATE INDEX IF NOT EXISTS idx_math_problem_hash ON math_word_problems(content_hash);

CREATE TABLE IF NOT EXISTS chinese_items (
  id BIGSERIAL PRIMARY KEY,
  item_type VARCHAR(40) NOT NULL CHECK (item_type IN ('character','word','poem','article','dictation')),
  grade_id BIGINT REFERENCES grades(id),
  semester VARCHAR(20),
  textbook_version_id BIGINT REFERENCES textbook_versions(id),
  unit_name VARCHAR(120),
  lesson_name VARCHAR(160),
  title VARCHAR(255),
  content TEXT NOT NULL,
  pinyin TEXT,
  annotation TEXT,
  source_file_id BIGINT REFERENCES source_files(id),
  source_note TEXT,
  rights_basis TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','review','published','disabled')),
  content_hash CHAR(64),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chinese_items_filters ON chinese_items(item_type, grade_id, semester, status);

CREATE TABLE IF NOT EXISTS english_items (
  id BIGSERIAL PRIMARY KEY,
  item_type VARCHAR(40) NOT NULL CHECK (item_type IN ('word','phrase','sentence')),
  grade_id BIGINT REFERENCES grades(id),
  semester VARCHAR(20),
  textbook_version_id BIGINT REFERENCES textbook_versions(id),
  unit_name VARCHAR(120),
  english_text TEXT NOT NULL,
  chinese_meaning TEXT,
  phonetic VARCHAR(255),
  part_of_speech VARCHAR(80),
  source_file_id BIGINT REFERENCES source_files(id),
  source_note TEXT,
  rights_basis TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','review','published','disabled')),
  content_hash CHAR(64),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_english_items_filters ON english_items(item_type, grade_id, semester, status);

CREATE TABLE IF NOT EXISTS math_generation_records (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT REFERENCES users(id),
  config_json JSONB NOT NULL,
  questions_json JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_math_generation_user_date ON math_generation_records(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS print_jobs (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT REFERENCES users(id),
  content_type VARCHAR(40) NOT NULL,
  record_snapshot JSONB NOT NULL,
  pdf_storage_key TEXT,
  status VARCHAR(20) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','processing','completed','failed','expired')),
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  expires_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS feedback (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT REFERENCES users(id),
  category VARCHAR(40) NOT NULL,
  content TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','processing','resolved','closed')),
  admin_reply TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  handled_by BIGINT REFERENCES admins(id),
  handled_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS admin_audit_logs (
  id BIGSERIAL PRIMARY KEY,
  admin_id BIGINT REFERENCES admins(id),
  action VARCHAR(80) NOT NULL,
  target_type VARCHAR(80),
  target_id VARCHAR(120),
  ip_address INET,
  user_agent TEXT,
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_admin_audit_date ON admin_audit_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS content_audit_logs (
  id BIGSERIAL PRIMARY KEY,
  entity_type VARCHAR(60) NOT NULL,
  entity_id BIGINT NOT NULL,
  action VARCHAR(40) NOT NULL,
  before_json JSONB,
  after_json JSONB,
  operator_admin_id BIGINT REFERENCES admins(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_content_audit_entity ON content_audit_logs(entity_type, entity_id, created_at DESC);

CREATE TABLE IF NOT EXISTS system_configs (
  config_key VARCHAR(120) PRIMARY KEY,
  config_value_json JSONB NOT NULL,
  updated_by BIGINT REFERENCES admins(id),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 初始化基础字典（可重复执行）
INSERT INTO roles(role_code, role_name) VALUES
 ('super_admin','系统管理员'), ('content_admin','内容管理员'), ('readonly_ops','只读运营')
ON CONFLICT (role_code) DO NOTHING;
INSERT INTO permissions(permission_code, description) VALUES
 ('dashboard.read','查看数据概览'),('content.read','查看资料'),('content.write','新增和编辑资料'),('content.review','审核资料'),('content.publish','发布和下架资料'),('imports.manage','管理导入任务'),('users.read','查看最小化用户信息'),('settings.manage','管理系统配置'),('admins.manage','管理后台账号和角色'),('audit.read','查看操作日志')
ON CONFLICT (permission_code) DO NOTHING;
INSERT INTO subjects(code, name, sort_order) VALUES
 ('math','数学',1), ('chinese','语文',2), ('english','英语',3)
ON CONFLICT (code) DO NOTHING;
INSERT INTO grades(grade_number, display_name) VALUES
 (1,'一年级'),(2,'二年级'),(3,'三年级'),(4,'四年级'),(5,'五年级'),(6,'六年级')
ON CONFLICT (grade_number) DO NOTHING;
