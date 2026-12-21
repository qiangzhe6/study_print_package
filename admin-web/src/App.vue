<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  apiRequest,
  clearSession,
  getProfile,
  getToken,
  type AdminProfile,
  type ImportCreated,
  type ImportJob,
  type ImportRecord,
  login,
  ApiError
} from './core/api'

type PageKey = 'dashboard' | 'imports' | 'review'
type StatusTone = 'success' | 'warning' | 'danger' | 'info'

const activePage = ref<PageKey>('dashboard')
const profile = ref<AdminProfile | null>(getProfile())
const hasSession = ref(Boolean(getToken()))
const loginBusy = ref(false)
const jobsBusy = ref(false)
const importBusy = ref(false)
const detailBusy = ref(false)
const apiAvailable = ref(false)
const jobs = ref<ImportJob[]>([])
const activeJob = ref<ImportCreated | null>(null)
const activeJobId = ref<number | null>(null)
const selectedRecordIds = ref<number[]>([])
const loginForm = ref({ username: '', password: '' })
const importForm = ref({
  subject: 'math' as 'math' | 'chinese' | 'english',
  contentType: 'word_problem',
  grade: '3',
  sourceDescription: '',
  rightsBasis: '',
  sourceUrl: '',
  templateVersion: 'v1.2' as 'v1.1' | 'v1.2',
  templateCode: 'v12_unified_math',
  replaceExisting: false
})
const selectedFile = ref<File | null>(null)
const correctionDialog = ref(false)
const correctionRecord = ref<ImportRecord | null>(null)
const correctionJson = ref('')

const pageLabels: Record<PageKey, string> = {
  dashboard: '工作台',
  imports: '资料导入',
  review: '导入审核'
}
const subjectOptions = [
  { value: 'math', label: '数学' },
  { value: 'chinese', label: '语文' },
  { value: 'english', label: '英语' }
]
function syncTemplateCode(): void {
  if (importForm.value.templateVersion === 'v1.2') {
    importForm.value.templateCode = `v12_unified_${importForm.value.subject}`
    return
  }
  if (importForm.value.subject === 'math') importForm.value.templateCode = 'math_word_problem_v11'
  else if (importForm.value.subject === 'chinese' && importForm.value.contentType === 'character') importForm.value.templateCode = 'chinese_vocab_v11'
  else if (importForm.value.subject === 'chinese') importForm.value.templateCode = 'chinese_text_v11'
  else importForm.value.templateCode = 'english_exercise_v11'
}

function setTemplateVersion(version: 'v1.1' | 'v1.2'): void {
  importForm.value.templateVersion = version
  syncTemplateCode()
}

const contentTypeOptions = computed(() => {
  if (importForm.value.subject === 'math') return [{ value: 'word_problem', label: '数学应用题' }]
  if (importForm.value.subject === 'chinese') return [
    { value: 'character', label: '生字' },
    { value: 'vocabulary', label: '词语 / 古诗 / 课文' }
  ]
  return [{ value: 'word', label: '英语词汇 / 短语 / 句子' }]
})
const waitingCount = computed(() => jobs.value.filter((job) => job.status === 'review_required').length)
const pendingReviewCount = computed(() => activeJob.value?.records?.filter((record) => record.review_status === 'pending').length ?? 0)
const publishedCount = computed(() => jobs.value.filter((job) => job.status === 'published').length)
const errorRows = computed(() => jobs.value.reduce((sum, job) => sum + job.error_rows, 0))
const totalRows = computed(() => jobs.value.reduce((sum, job) => sum + job.total_rows, 0))
const pageTitle = computed(() => pageLabels[activePage.value])

function showError(error: unknown): void {
  if (error instanceof ApiError && error.status === 401) {
    logout(false)
  }
  if (error instanceof ApiError && error.status === 0) apiAvailable.value = false
  ElMessage.error(error instanceof Error ? error.message : '操作失败，请稍后重试。')
}

function logout(showNotice = true): void {
  clearSession()
  profile.value = null
  hasSession.value = false
  jobs.value = []
  activeJob.value = null
  activeJobId.value = null
  loginForm.value.password = ''
  activePage.value = 'dashboard'
  if (showNotice) ElMessage.success('已安全退出')
}

async function submitLogin(): Promise<void> {
  if (!loginForm.value.username.trim()) {
    ElMessage.warning('请输入管理员账号')
    return
  }
  if (loginForm.value.password.length < 12) {
    ElMessage.warning('密码至少需要 12 个字符')
    return
  }
  loginBusy.value = true
  try {
    profile.value = await login(loginForm.value.username.trim(), loginForm.value.password)
    hasSession.value = true
    apiAvailable.value = true
    loginForm.value.password = ''
    await loadJobs()
    ElMessage.success('登录成功')
  } catch (error) {
    showError(error)
  } finally {
    loginBusy.value = false
  }
}

async function checkBackend(): Promise<void> {
  try {
    await apiRequest<{ status: string }>('/health')
    apiAvailable.value = true
  } catch {
    apiAvailable.value = false
  }
}

async function loadJobs(): Promise<void> {
  jobsBusy.value = true
  try {
    jobs.value = await apiRequest<ImportJob[]>('/api/v1/admin/imports?limit=100')
  } catch (error) {
    showError(error)
  } finally {
    jobsBusy.value = false
  }
}

async function loadJob(jobId: number): Promise<void> {
  selectedRecordIds.value = []
  activeJobId.value = jobId
  detailBusy.value = true
  try {
    activeJob.value = await apiRequest<ImportCreated>(`/api/v1/admin/imports/${jobId}`)
  } catch (error) {
    activeJob.value = null
    showError(error)
  } finally {
    detailBusy.value = false
  }
}

function navigate(page: PageKey): void {
  activePage.value = page
  if (page === 'dashboard' || page === 'imports') void loadJobs()
  if (page === 'review' && activeJobId.value) void loadJob(activeJobId.value)
}

function handleMenuSelect(index: string): void {
  if (index === 'dashboard' || index === 'imports' || index === 'review') navigate(index)
}

function handleAccountCommand(command: string): void {
  if (command === 'logout') logout()
}

function resetImportForm(): void {
  selectedFile.value = null
  importForm.value.sourceDescription = ''
  importForm.value.rightsBasis = ''
  importForm.value.sourceUrl = ''
  const fileInput = document.querySelector<HTMLInputElement>('#import-file')
  if (fileInput) fileInput.value = ''
}

function backToJobs(): void {
  activeJobId.value = null
  activeJob.value = null
  void loadJobs()
}

function refreshActiveJob(): void {
  if (activeJobId.value) void loadJob(activeJobId.value)
}

function openJob(jobId: number): void {
  activePage.value = 'review'
  void loadJob(jobId)
}

function handleFileChange(event: Event): void {
  const input = event.target
  if (input instanceof HTMLInputElement) selectedFile.value = input.files?.[0] ?? null
}

async function downloadTemplate(): Promise<void> {
  try {
    const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
    const token = getToken()
    const isV12 = importForm.value.templateVersion === 'v1.2'
    const filename = isV12
      ? '小学学习打印助手_V1.2_数学语文英语三科统一导入模板.xlsx'
      : '小学学习打印助手_V1.1_标准资料导入模板.xlsx'
    const endpoint = isV12
      ? '/api/v1/admin/templates/v12-unified'
      : '/api/v1/admin/templates/math-word-problem-v11'
    const response = await fetch(`${base}${endpoint}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {}
    })
    if (!response.ok) throw new Error(`模板下载失败（${response.status}）`)
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success('标准模板已下载')
  } catch (error) {
    showError(error)
  }
}

async function submitImport(): Promise<void> {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择要导入的文件')
    return
  }
  if (!importForm.value.sourceDescription.trim() || !importForm.value.rightsBasis.trim()) {
    ElMessage.warning('来源说明和授权依据为必填项')
    return
  }
  importBusy.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    formData.append('subject', importForm.value.subject)
    formData.append('content_type', importForm.value.contentType)
    formData.append('source_description', importForm.value.sourceDescription.trim())
    formData.append('rights_basis', importForm.value.rightsBasis.trim())
    if (importForm.value.grade) formData.append('grade', importForm.value.grade)
    if (importForm.value.sourceUrl.trim()) formData.append('source_url', importForm.value.sourceUrl.trim())
    formData.append('template_code', importForm.value.templateCode)
    formData.append('replace_existing', String(importForm.value.replaceExisting))

    const result = await apiRequest<ImportCreated>('/api/v1/admin/imports', { method: 'POST', body: formData })
    activeJob.value = result
    activeJobId.value = result.id
    activePage.value = 'review'
    selectedFile.value = null
    const fileInput = document.querySelector<HTMLInputElement>('#import-file')
    if (fileInput) fileInput.value = ''
    await loadJobs()
    ElMessage.success(`导入完成：${result.total_rows} 行，${result.valid_rows} 行通过校验`)
  } catch (error) {
    showError(error)
  } finally {
    importBusy.value = false
  }
}

async function reviewRecord(record: ImportRecord, decision: 'approved' | 'rejected'): Promise<void> {
  if (!activeJob.value) return
  try {
    const formData = new FormData()
    formData.append('decision', decision)
    await apiRequest(`/api/v1/admin/imports/${activeJob.value.id}/records/${record.id}/review`, {
      method: 'PATCH',
      body: formData
    })
    await loadJob(activeJob.value.id)
    await loadJobs()
    ElMessage.success(decision === 'approved' ? '已通过该条记录' : '已退回该条记录')
  } catch (error) {
    showError(error)
  }
}

function openCorrection(record: ImportRecord): void {
  correctionRecord.value = record
  correctionJson.value = JSON.stringify(record.normalized_payload, null, 2)
  correctionDialog.value = true
}

async function saveCorrection(): Promise<void> {
  if (!activeJob.value || !correctionRecord.value) return
  let normalizedPayload: Record<string, unknown>
  try {
    const parsed: unknown = JSON.parse(correctionJson.value)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('必须输入 JSON 对象')
    normalizedPayload = parsed as Record<string, unknown>
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : 'JSON 格式无效')
    return
  }

  try {
    await apiRequest(`/api/v1/admin/imports/${activeJob.value.id}/records/${correctionRecord.value.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ normalized_payload: normalizedPayload })
    })
    correctionDialog.value = false
    await loadJob(activeJob.value.id)
    await loadJobs()
    ElMessage.success('记录已保存并重新校验')
  } catch (error) {
    showError(error)
  }
}

async function deleteImport(job: ImportJob): Promise<void> {
  const warning = job.status === 'published'
    ? '此批次对应的已发布资料会被停用，不再出现在小程序可用资料中；记录保留用于审计。'
    : '此批次的暂存记录和导入任务将被删除。'
  if (!window.confirm(`确定删除导入批次 #${job.id}（${job.filename || '未命名文件'}）？\n\n${warning}\n原始上传文件会保留，不会自动清理。`)) return
  try {
    const result = await apiRequest<{ message: string; disabled_published_content: number }>(`/api/v1/admin/imports/${job.id}`, { method: 'DELETE' })
    if (activeJobId.value === job.id) {
      activeJob.value = null
      activeJobId.value = null
      if (activePage.value === 'review') activePage.value = 'imports'
    }
    await loadJobs()
    ElMessage.success(`${result.message} 停用资料 ${result.disabled_published_content} 条。`)
  } catch (error) {
    showError(error)
  }
}

function canSelectReviewRecord(record: ImportRecord): boolean {
  return activeJob.value?.status !== 'published' && record.review_status !== 'published'
}

function handleReviewSelection(selection: ImportRecord[]): void {
  selectedRecordIds.value = selection
    .filter((record) => record.review_status !== 'published')
    .map((record) => record.id)
}

async function submitBatchReview(decision: 'approved' | 'rejected'): Promise<void> {
  if (!activeJob.value || !selectedRecordIds.value.length) {
    ElMessage.warning('请先勾选要审核的记录')
    return
  }
  if (decision === 'approved') {
    const invalidSelected = (activeJob.value.records ?? []).filter(
      (record) => selectedRecordIds.value.includes(record.id) && record.validation_errors.length > 0
    )
    if (invalidSelected.length) {
      ElMessage.warning(`选中记录中有 ${invalidSelected.length} 条校验失败，请先修正或取消勾选`)
      return
    }
  }
  const jobId = activeJob.value.id
  const recordIds = [...selectedRecordIds.value]
  const decisionLabel = decision === 'approved' ? '通过' : '退回'
  if (!window.confirm(`确定批量${decisionLabel}所选的 ${recordIds.length} 条记录吗？`)) return
  detailBusy.value = true
  try {
    const result = await apiRequest<{ reviewed_count: number; job_status: string }>(
      `/api/v1/admin/imports/${jobId}/records/batch-review`,
      {
        method: 'POST',
        body: JSON.stringify({ record_ids: recordIds, decision })
      }
    )
    selectedRecordIds.value = []
    await loadJob(jobId)
    await loadJobs()
    ElMessage.success(`已批量${decisionLabel} ${result.reviewed_count} 条记录`)
  } catch (error) {
    showError(error)
  } finally {
    detailBusy.value = false
  }
}

async function publishJob(): Promise<void> {
  if (!activeJob.value) return
  try {
    await apiRequest(`/api/v1/admin/imports/${activeJob.value.id}/publish`, { method: 'POST' })
    await loadJob(activeJob.value.id)
    await loadJobs()
    ElMessage.success('资料已发布到题库')
  } catch (error) {
    showError(error)
  }
}

function subjectName(subject: ImportJob['subject'] | null): string {
  return subjectOptions.find((item) => item.value === subject)?.label ?? '未指定学科'
}

function statusName(status: string): string {
  const labels: Record<string, string> = {
    created: '已创建', uploaded: '已上传', parsing: '解析中', parsed: '解析完成',
    review_required: '待审核', approved: '审核通过', published: '已发布',
    rejected: '已退回', failed: '失败', cancelled: '已取消'
  }
  return labels[status] ?? status
}

function statusType(status: string): StatusTone {
  if (status === 'published' || status === 'approved') return 'success'
  if (status === 'review_required' || status === 'parsing') return 'warning'
  if (status === 'failed' || status === 'rejected') return 'danger'
  return 'info'
}

function reviewName(status: ImportRecord['review_status']): string {
  const labels = { pending: '待审核', approved: '已通过', rejected: '已退回', published: '已发布' }
  return labels[status]
}

function reviewTone(record: ImportRecord): StatusTone {
  if (record.review_status === 'approved' || record.review_status === 'published') return 'success'
  if (record.review_status === 'rejected' || record.validation_errors.length > 0) return 'danger'
  return 'warning'
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

function fileExt(filename: string | null): string {
  if (!filename) return 'FILE'
  const parts = filename.split('.')
  if (parts.length < 2) return 'FILE'
  const ext = (parts.pop() || '').trim().toUpperCase()
  return ext ? ext.slice(0, 4) : 'FILE'
}

function recordContent(record: ImportRecord): string {
  const payload = record.normalized_payload
  const content = payload.stem ?? payload.content ?? payload.english_text ?? payload.title
  return content === undefined ? JSON.stringify(payload) : String(content)
}

function validationText(record: ImportRecord): string {
  return record.validation_errors.map((error) => {
    if (typeof error === 'string') return error
    return [error.field, error.message].filter(Boolean).join('：')
  }).join('；')
}

onMounted(() => {
  if (hasSession.value) {
    void checkBackend()
    void loadJobs()
  }
})
</script>

<template>
  <div
    v-if="!hasSession"
    class="auth-shell"
  >
    <div class="auth-panel">
      <section class="auth-story">
        <div class="auth-story-brand">
          <span class="brand-mark">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <path d="M6 9V3h12v6" />
              <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
              <rect
                x="6"
                y="14"
                width="12"
                height="7"
                rx="1"
              />
            </svg>
          </span>
          <div class="brand-copy">
            <strong>小学学习打印助手</strong>
            <small>内容管理工作台</small>
          </div>
        </div>
        <div class="auth-story-body">
          <span class="story-pill"><i />内容治理 · 审核发布</span>
          <h2>让每一份学习资料<br>都可追溯、可审核、可发布。</h2>
          <p>从资料上传、解析校验到逐条审核与批次发布，在统一的工作台中完成内容质量与授权合规管理。</p>
          <ul class="story-points">
            <li>
              <span><svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              ><path d="M20 6 9 17l-5-5" /></svg></span>
              支持 XLSX / CSV / DOCX / PDF 等格式解析
            </li>
            <li>
              <span><svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              ><path d="M20 6 9 17l-5-5" /></svg></span>
              自动校验字段并定位错误行，先修正后入库
            </li>
            <li>
              <span><svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              ><path d="M20 6 9 17l-5-5" /></svg></span>
              审核与发布全程留存审计记录，保障内容安全
            </li>
          </ul>
        </div>
        <div class="auth-story-foot">
          内容来源与授权依据需经管理员确认后方可发布
        </div>
      </section>

      <section class="auth-form-side">
        <div class="auth-form-wrap">
          <div class="auth-mobile-brand">
            <span class="brand-mark">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path d="M6 9V3h12v6" />
                <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
                <rect
                  x="6"
                  y="14"
                  width="12"
                  height="7"
                  rx="1"
                />
              </svg>
            </span>
            <div class="brand-copy">
              <strong>小学学习打印助手</strong>
              <small>内容管理工作台</small>
            </div>
          </div>
          <h1>管理员登录</h1>
          <p class="auth-sub">
            登录后管理学习资料导入、审核与发布
          </p>
          <el-form
            label-position="top"
            @submit.prevent="submitLogin"
          >
            <el-form-item label="管理员账号">
              <el-input
                v-model="loginForm.username"
                autocomplete="username"
                placeholder="请输入管理员账号"
                size="large"
                @keyup.enter="submitLogin"
              />
            </el-form-item>
            <el-form-item label="登录密码">
              <el-input
                v-model="loginForm.password"
                type="password"
                show-password
                autocomplete="current-password"
                placeholder="至少 12 个字符"
                size="large"
                @keyup.enter="submitLogin"
              />
            </el-form-item>
            <el-button
              type="primary"
              size="large"
              class="login-submit"
              :loading="loginBusy"
              @click="submitLogin"
            >
              登录管理工作台
            </el-button>
          </el-form>
          <div class="auth-hint">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <rect
                x="4"
                y="11"
                width="16"
                height="10"
                rx="2"
              />
              <path d="M8 11V7a4 4 0 0 1 8 0v4" />
            </svg>
            <span>需要先启动后端并配置管理员账号。密码仅用于本次登录校验，不会保存在浏览器中。</span>
          </div>
        </div>
        <div class="auth-copyright">
          小学学习打印助手 · 安全内容管理入口
        </div>
      </section>
    </div>
  </div>

  <el-container
    v-else
    class="app-shell"
  >
    <el-aside
      class="sidebar"
      width="248px"
    >
      <div class="sidebar-brand">
        <span class="brand-mark">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M6 9V3h12v6" />
            <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
            <rect
              x="6"
              y="14"
              width="12"
              height="7"
              rx="1"
            />
          </svg>
        </span>
        <div class="brand-copy">
          <strong>学习打印助手</strong>
          <small>内容管理平台</small>
        </div>
      </div>
      <div class="sidebar-caption">
        工作空间
      </div>
      <el-menu
        :default-active="activePage"
        class="side-menu"
        @select="handleMenuSelect"
      >
        <el-menu-item index="dashboard">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <rect
              x="3"
              y="3"
              width="7"
              height="7"
              rx="1.5"
            />
            <rect
              x="14"
              y="3"
              width="7"
              height="7"
              rx="1.5"
            />
            <rect
              x="3"
              y="14"
              width="7"
              height="7"
              rx="1.5"
            />
            <rect
              x="14"
              y="14"
              width="7"
              height="7"
              rx="1.5"
            />
          </svg>
          <span>工作台</span>
        </el-menu-item>
        <el-menu-item index="imports">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M12 16V4" />
            <path d="m7 9 5-5 5 5" />
            <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
          </svg>
          <span>资料导入</span>
        </el-menu-item>
        <el-menu-item index="review">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M9 11l3 3L22 4" />
            <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
          </svg>
          <span>导入审核</span>
          <span
            v-if="waitingCount"
            class="nav-count"
          >{{ waitingCount }}</span>
        </el-menu-item>
      </el-menu>
      <div class="sidebar-foot">
        <div class="sidebar-foot-head">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
            <path d="m9 12 2 2 4-4" />
          </svg>
          合规提示
        </div>
        审核与发布操作会写入审计记录，发布前请确认资料来源与授权依据。
      </div>
    </el-aside>

    <el-container class="main-container">
      <el-header class="topbar">
        <div class="breadcrumb">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <rect
              x="3"
              y="3"
              width="7"
              height="7"
              rx="1.5"
            />
            <rect
              x="14"
              y="3"
              width="7"
              height="7"
              rx="1.5"
            />
            <rect
              x="3"
              y="14"
              width="7"
              height="7"
              rx="1.5"
            />
            <rect
              x="14"
              y="14"
              width="7"
              height="7"
              rx="1.5"
            />
          </svg>
          <span>管理工作台</span>
          <b>/</b>
          <strong>{{ pageTitle }}</strong>
        </div>
        <div class="account-area">
          <span
            class="api-indicator"
            :class="{ disconnected: !apiAvailable }"
          ><i />{{ apiAvailable ? 'API 已连接' : 'API 未连接' }}</span>
          <el-dropdown
            trigger="click"
            @command="handleAccountCommand"
          >
            <button class="account-button">
              <span class="avatar">{{ (profile?.display_name || profile?.username || '管').slice(0, 1) }}</span>
              <span class="account-name">{{ profile?.display_name || profile?.username || '管理员' }}<small>{{ profile?.role_code || 'admin' }}</small></span>
              <svg
                class="account-chevron"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              ><path d="m6 9 6 6 6-6" /></svg>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logout">
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="main-content">
        <template v-if="activePage === 'dashboard'">
          <div class="page-heading">
            <div class="page-title-group">
              <h1>工作台</h1>
              <p>查看导入任务状态，快速处理待审核资料。</p>
            </div>
            <div class="heading-actions">
              <el-button
                type="primary"
                @click="navigate('imports')"
              >
                <svg
                  class="btn-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><path d="M12 5v14M5 12h14" /></svg>
                新建资料导入
              </el-button>
            </div>
          </div>

          <div class="stat-grid">
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">导入任务</span>
                <span class="stat-icon is-blue">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><path d="M14 2v6h6" /><path d="M8 13h8M8 17h6" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ jobs.length }}<small>个</small>
              </div>
              <div class="stat-foot">
                最近 100 条任务记录
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">待审核批次</span>
                <span class="stat-icon is-amber">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><circle
                    cx="12"
                    cy="12"
                    r="9"
                  /><path d="M12 7v5l3 2" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ waitingCount }}<small>个</small>
              </div>
              <div class="stat-foot">
                审核通过后方可发布
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">已发布批次</span>
                <span class="stat-icon is-green">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" /><path d="m9 11 3 3L22 4" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ publishedCount }}<small>个</small>
              </div>
              <div class="stat-foot">
                累计发布 {{ jobs.filter((job) => job.status === 'published').reduce((sum, job) => sum + job.total_rows, 0) }} 条记录
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">待修正记录</span>
                <span class="stat-icon is-red">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" /><path d="M12 9v4M12 17h.01" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ errorRows }}<small>条</small>
              </div>
              <div class="stat-foot">
                所有批次共 {{ totalRows }} 条解析记录
              </div>
            </div>
          </div>

          <el-card
            class="content-card"
            shadow="never"
          >
            <div class="section-heading">
              <div>
                <h2>最近导入任务</h2>
                <p>数据来自后端导入任务，不含演示数据。</p>
              </div>
              <el-button
                text
                type="primary"
                :loading="jobsBusy"
                @click="loadJobs"
              >
                <svg
                  class="btn-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><path d="M21 12a9 9 0 1 1-2.64-6.36" /><path d="M21 3v6h-6" /></svg>
                刷新
              </el-button>
            </div>
            <el-table
              v-loading="jobsBusy"
              :data="jobs.slice(0, 8)"
              empty-text="还没有导入任务，先上传一份资料吧。"
            >
              <el-table-column
                label="文件名称"
                min-width="240"
              >
                <template #default="scope">
                  <div class="file-cell">
                    <span
                      class="file-badge"
                      :class="`is-${fileExt(scope.row.filename).toLowerCase()}`"
                    >{{ fileExt(scope.row.filename) }}</span>
                    <div class="file-copy">
                      <strong>{{ scope.row.filename || `导入批次 #${scope.row.id}` }}</strong>
                      <small>{{ formatDate(scope.row.created_at) }}</small>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                label="学科 / 年级"
                min-width="130"
              >
                <template #default="scope">
                  {{ subjectName(scope.row.subject) }}<span
                    v-if="scope.row.grade"
                    class="muted"
                  > · {{ scope.row.grade }}年级</span>
                </template>
              </el-table-column>
              <el-table-column
                label="解析记录"
                width="140"
              >
                <template #default="scope">
                  <strong>{{ scope.row.valid_rows }}</strong><span class="muted"> / {{ scope.row.total_rows }} 有效</span>
                </template>
              </el-table-column>
              <el-table-column
                label="状态"
                width="120"
              >
                <template #default="scope">
                  <span
                    class="status-badge"
                    :class="`is-${statusType(scope.row.status)}`"
                  ><i />{{ statusName(scope.row.status) }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                width="110"
                align="right"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
                    class="table-link"
                    @click="openJob(scope.row.id)"
                  >
                    查看审核
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
            <div
              v-if="!jobs.length && !jobsBusy"
              class="empty-action"
            >
              <p>导入任务完成后，会显示在这里。</p>
              <el-button
                type="primary"
                plain
                @click="navigate('imports')"
              >
                创建第一条导入
              </el-button>
            </div>
          </el-card>

          <div class="notice-strip">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            ><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" /><path d="M12 8v4M12 16h.01" /></svg>
            <span><strong>内容安全提醒</strong>：发布前请确认资料来源和授权依据。审核通过后，内容才会写入用户可用题库。</span>
          </div>
        </template>

        <template v-else-if="activePage === 'imports'">
          <div class="page-heading">
            <div class="page-title-group">
              <h1>资料导入</h1>
              <p>上传结构化学习资料，系统校验后进入待审核区。</p>
            </div>
            <div class="heading-actions">
              <el-button @click="navigate('dashboard')">
                <svg
                  class="btn-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><path d="M19 12H5M12 19l-7-7 7-7" /></svg>
                返回工作台
              </el-button>
            </div>
          </div>

          <div class="import-layout">
            <el-card
              class="content-card import-form-card"
              shadow="never"
            >
              <div class="section-heading">
                <div>
                  <h2>创建导入任务</h2>
                  <p>支持 CSV、TSV、TXT、XLSX、DOCX 和文本型 PDF。</p>
                </div>
                <span class="required-note">* 为必填项</span>
              </div>
              <el-form
                label-position="top"
                class="import-form"
              >
                <div class="form-row">
                  <el-form-item
                    label="学科"
                    required
                  >
                    <el-select
                      v-model="importForm.subject"
                      class="full-width"
                      @change="importForm.contentType = contentTypeOptions[0].value; syncTemplateCode()"
                    >
                      <el-option
                        v-for="item in subjectOptions"
                        :key="item.value"
                        :label="item.label"
                        :value="item.value"
                      />
                    </el-select>
                  </el-form-item>
                  <el-form-item
                    label="资料类型"
                    required
                  >
                    <el-select
                      v-model="importForm.contentType"
                      class="full-width"
                      @change="syncTemplateCode"
                    >
                      <el-option
                        v-for="item in contentTypeOptions"
                        :key="item.value"
                        :label="item.label"
                        :value="item.value"
                      />
                    </el-select>
                  </el-form-item>
                </div>
                <div class="form-row">
                  <el-form-item label="适用年级">
                    <el-select
                      v-model="importForm.grade"
                      clearable
                      placeholder="可从文件每行读取"
                      class="full-width"
                    >
                      <el-option
                        v-for="grade in 6"
                        :key="grade"
                        :label="`${grade}年级`"
                        :value="String(grade)"
                      />
                    </el-select>
                  </el-form-item>
                  <el-form-item label="来源链接（选填）">
                    <el-input
                      v-model="importForm.sourceUrl"
                      placeholder="https://…"
                    />
                  </el-form-item>
                </div>
                <el-form-item
                  label="资料来源说明"
                  required
                >
                  <el-input
                    v-model="importForm.sourceDescription"
                    type="textarea"
                    :rows="2"
                    maxlength="2000"
                    show-word-limit
                    placeholder="例如：教师原创练习、经授权的校本资料"
                  />
                </el-form-item>
                <el-form-item
                  label="授权依据"
                  required
                >
                  <el-input
                    v-model="importForm.rightsBasis"
                    type="textarea"
                    :rows="2"
                    maxlength="2000"
                    show-word-limit
                    placeholder="填写原创依据、授权范围或可公开使用的依据"
                  />
                </el-form-item>
                <div class="form-row">
                  <el-form-item label="导入模板版本">
                    <div class="template-controls">
                      <el-select
                        :model-value="importForm.templateVersion"
                        class="full-width"
                        @change="setTemplateVersion"
                      >
                        <el-option
                          label="V1.2 三科统一模板（V2.0资料包）"
                          value="v1.2"
                        />
                        <el-option
                          label="V1.1 旧模板（兼容）"
                          value="v1.1"
                        />
                      </el-select>
                      <el-button
                        plain
                        @click="downloadTemplate"
                      >
                        <svg
                          class="btn-icon"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          stroke-width="1.8"
                          stroke-linecap="round"
                          stroke-linejoin="round"
                        ><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><path d="m7 10 5 5 5-5" /><path d="M12 15V3" /></svg>
                        下载模板
                      </el-button>
                    </div>
                  </el-form-item>
                  <el-form-item
                    label="重复内容策略"
                    class="switch-field"
                  >
                    <el-switch
                      v-model="importForm.replaceExisting"
                      active-text="允许幂等替换"
                      inactive-text="拒绝重复"
                    />
                  </el-form-item>
                </div>
                <el-form-item
                  label="选择资料文件"
                  required
                >
                  <label
                    class="upload-box"
                    :class="{ 'has-file': selectedFile }"
                    for="import-file"
                  >
                    <span class="upload-icon">
                      <svg
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="1.8"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                      ><path d="M12 13v8" /><path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242" /><path d="m8 17 4-4 4 4" /></svg>
                    </span>
                    <strong>{{ selectedFile?.name || '点击选择文件' }}</strong>
                    <small>{{ selectedFile ? `${(selectedFile.size / 1024).toFixed(1)} KB · 已准备上传` : '支持 CSV / TSV / TXT / XLSX / DOCX / 文本型 PDF' }}</small>
                    <input
                      id="import-file"
                      type="file"
                      accept=".csv,.tsv,.txt,.xlsx,.docx,.pdf"
                      @change="handleFileChange"
                    >
                  </label>
                </el-form-item>
                <div class="upload-warning">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><circle
                    cx="12"
                    cy="12"
                    r="9"
                  /><path d="M12 8v4M12 16h.01" /></svg>
                  <span>上传文件会发送至后端私有存储。请勿上传无授权的教材、教辅或试卷内容。</span>
                </div>
                <div class="form-actions">
                  <el-button @click="resetImportForm">
                    清空表单
                  </el-button>
                  <el-button
                    type="primary"
                    :loading="importBusy"
                    @click="submitImport"
                  >
                    <svg
                      class="btn-icon"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="1.9"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    ><path d="M12 16V4" /><path d="m7 9 5-5 5 5" /><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></svg>
                    上传并开始解析
                  </el-button>
                </div>
              </el-form>
            </el-card>

            <el-card
              class="content-card guide-card"
              shadow="never"
            >
              <div class="section-heading">
                <div>
                  <h2>导入流程</h2>
                  <p>每条资料都会先校验，再审核发布。</p>
                </div>
              </div>
              <div class="guide-steps">
                <div class="guide-step active">
                  <span>01</span>
                  <div><strong>上传资料</strong><small>选择学科、来源及文件</small></div>
                </div>
                <div class="guide-line" />
                <div class="guide-step">
                  <span>02</span>
                  <div><strong>检查解析</strong><small>查看字段和错误行</small></div>
                </div>
                <div class="guide-line" />
                <div class="guide-step">
                  <span>03</span>
                  <div><strong>逐条审核</strong><small>通过或退回修正</small></div>
                </div>
                <div class="guide-line" />
                <div class="guide-step">
                  <span>04</span>
                  <div><strong>发布入库</strong><small>所有记录通过后发布</small></div>
                </div>
              </div>
              <div class="guide-divider" />
              <h3>文件字段要求</h3>
              <ul class="guide-list">
                <li><strong>数学应用题</strong> Sheet：question_type、stem、answer 必填</li>
                <li><strong>语文词条 / 古诗课文</strong> 使用独立 Sheet 与模板表头</li>
                <li><strong>阅读理解</strong> 使用文章主记录关联 question_no 子题</li>
                <li><strong>作文任务</strong> 使用 genre、title_or_prompt 与稿纸行数</li>
                <li><strong>英语练习</strong> 使用 exercise_type、prompt、answer</li>
              </ul>
              <div class="guide-callout">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><circle
                  cx="12"
                  cy="12"
                  r="9"
                /><path d="M12 16v-4M12 8h.01" /></svg>
                <span><strong>提醒：</strong>每行必须具备对应学科的必填内容。解析错误行需先修正，且批次所有记录审核通过后才能发布。</span>
              </div>
            </el-card>
          </div>

          <el-card
            class="content-card jobs-card"
            shadow="never"
          >
            <div class="section-heading">
              <div>
                <h2>导入任务</h2>
                <p>查看最近提交的资料及处理进度。</p>
              </div>
              <el-button
                text
                type="primary"
                :loading="jobsBusy"
                @click="loadJobs"
              >
                <svg
                  class="btn-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><path d="M21 12a9 9 0 1 1-2.64-6.36" /><path d="M21 3v6h-6" /></svg>
                刷新列表
              </el-button>
            </div>
            <el-table
              v-loading="jobsBusy"
              :data="jobs"
              empty-text="暂无导入任务"
            >
              <el-table-column
                label="任务号"
                width="86"
              >
                <template #default="scope">
                  <span class="muted">#{{ scope.row.id }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="文件名称"
                min-width="220"
              >
                <template #default="scope">
                  <div class="file-cell">
                    <span
                      class="file-badge"
                      :class="`is-${fileExt(scope.row.filename).toLowerCase()}`"
                    >{{ fileExt(scope.row.filename) }}</span>
                    <div class="file-copy">
                      <strong>{{ scope.row.filename || '未命名文件' }}</strong>
                      <small>{{ formatDate(scope.row.created_at) }}</small>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                label="学科"
                width="90"
              >
                <template #default="scope">
                  {{ subjectName(scope.row.subject) }}
                </template>
              </el-table-column>
              <el-table-column
                label="记录进度"
                width="140"
              >
                <template #default="scope">
                  <strong>{{ scope.row.valid_rows }}</strong> <span class="muted">/ {{ scope.row.total_rows }} 有效</span>
                </template>
              </el-table-column>
              <el-table-column
                label="状态"
                width="120"
              >
                <template #default="scope">
                  <span
                    class="status-badge"
                    :class="`is-${statusType(scope.row.status)}`"
                  ><i />{{ statusName(scope.row.status) }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                width="140"
                fixed="right"
                align="right"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
                    class="table-link"
                    @click="openJob(scope.row.id)"
                  >
                    打开
                  </el-button>
                  <el-button
                    link
                    type="danger"
                    class="table-link"
                    @click="deleteImport(scope.row)"
                  >
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-card>
        </template>

        <template v-else>
          <div class="page-heading">
            <div class="page-title-group">
              <h1>导入审核</h1>
              <p>检查解析结果和校验问题，逐条审核后再发布。</p>
            </div>
            <div class="heading-actions">
              <el-button @click="loadJobs">
                任务列表
              </el-button>
              <el-button
                type="primary"
                @click="navigate('imports')"
              >
                <svg
                  class="btn-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><path d="M12 5v14M5 12h14" /></svg>
                新建导入
              </el-button>
            </div>
          </div>

          <el-card
            v-if="!activeJobId"
            class="content-card"
            shadow="never"
          >
            <div class="section-heading">
              <div>
                <h2>选择导入批次</h2>
                <p>从任务列表打开一批资料开始审核。</p>
              </div>
              <el-button
                text
                type="primary"
                @click="loadJobs"
              >
                <svg
                  class="btn-icon"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><path d="M21 12a9 9 0 1 1-2.64-6.36" /><path d="M21 3v6h-6" /></svg>
                刷新
              </el-button>
            </div>
            <el-table
              v-loading="jobsBusy"
              :data="jobs"
              empty-text="没有可审核的导入任务"
            >
              <el-table-column
                label="导入批次"
                min-width="230"
              >
                <template #default="scope">
                  <div class="file-cell">
                    <span
                      class="file-badge"
                      :class="`is-${fileExt(scope.row.filename).toLowerCase()}`"
                    >{{ fileExt(scope.row.filename) }}</span>
                    <div class="file-copy">
                      <strong>#{{ scope.row.id }} · {{ scope.row.filename || '未命名文件' }}</strong>
                      <small>{{ formatDate(scope.row.created_at) }}</small>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                label="学科 / 年级"
                width="140"
              >
                <template #default="scope">
                  {{ subjectName(scope.row.subject) }}<span
                    v-if="scope.row.grade"
                    class="muted"
                  > · {{ scope.row.grade }}年级</span>
                </template>
              </el-table-column>
              <el-table-column
                label="记录数"
                width="150"
              >
                <template #default="scope">
                  {{ scope.row.total_rows }} 条 <span class="muted">（错误 {{ scope.row.error_rows }}）</span>
                </template>
              </el-table-column>
              <el-table-column
                label="状态"
                width="120"
              >
                <template #default="scope">
                  <span
                    class="status-badge"
                    :class="`is-${statusType(scope.row.status)}`"
                  ><i />{{ statusName(scope.row.status) }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                width="110"
                align="right"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
                    class="table-link"
                    @click="openJob(scope.row.id)"
                  >
                    审核批次
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-card>

          <template v-else>
            <el-card
              v-loading="detailBusy"
              class="content-card batch-card"
              shadow="never"
            >
              <div class="batch-header">
                <div>
                  <div class="batch-kicker">
                    导入批次 #{{ activeJob?.id ?? activeJobId }}
                  </div>
                  <div class="batch-title-row">
                    <h2>{{ jobs.find((job) => job.id === activeJobId)?.filename || '导入资料详情' }}</h2>
                    <span
                      v-if="activeJob"
                      class="status-badge"
                      :class="`is-${statusType(activeJob.status)}`"
                    ><i />{{ statusName(activeJob.status) }}</span>
                  </div>
                  <p class="batch-sub">
                    {{ subjectName(jobs.find((job) => job.id === activeJobId)?.subject ?? null) }}　·　{{ formatDate(jobs.find((job) => job.id === activeJobId)?.created_at ?? null) }}
                  </p>
                </div>
                <div class="heading-actions">
                  <el-button
                    v-if="activeJob"
                    type="danger"
                    plain
                    @click="deleteImport(activeJob)"
                  >
                    删除此批次
                  </el-button>
                </div>
              </div>

              <div class="batch-metrics">
                <div><span>总记录</span><strong>{{ activeJob?.total_rows ?? '—' }}</strong></div>
                <div><span>有效记录</span><strong class="text-green">{{ activeJob?.valid_rows ?? '—' }}</strong></div>
                <div><span>错误记录</span><strong class="text-red">{{ activeJob?.error_rows ?? '—' }}</strong></div>
                <div><span>待审核</span><strong>{{ activeJob?.records?.length ? pendingReviewCount : '—' }}</strong></div>
              </div>

              <div class="review-toolbar">
                <div>
                  <h3>解析记录</h3>
                  <p>可勾选多条记录批量审核；校验失败的记录需先修正。</p>
                </div>
                <div class="toolbar-actions">
                  <div
                    v-if="activeJob?.status !== 'published'"
                    class="batch-review-actions"
                  >
                    <el-button
                      type="success"
                      :disabled="!selectedRecordIds.length"
                      :loading="detailBusy"
                      @click="submitBatchReview('approved')"
                    >
                      批量通过（{{ selectedRecordIds.length }}）
                    </el-button>
                    <el-button
                      type="danger"
                      plain
                      :disabled="!selectedRecordIds.length"
                      :loading="detailBusy"
                      @click="submitBatchReview('rejected')"
                    >
                      批量退回
                    </el-button>
                  </div>
                  <el-button
                    v-if="activeJob?.status === 'approved'"
                    type="success"
                    :loading="detailBusy"
                    @click="publishJob"
                  >
                    全部通过，发布到题库
                  </el-button>
                  <el-button
                    v-else-if="activeJob?.status === 'published'"
                    type="success"
                    disabled
                  >
                    该批次已发布
                  </el-button>
                  <el-button
                    v-else
                    text
                    type="primary"
                    :loading="detailBusy"
                    @click="refreshActiveJob"
                  >
                    <svg
                      class="btn-icon"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="1.8"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    ><path d="M21 12a9 9 0 1 1-2.64-6.36" /><path d="M21 3v6h-6" /></svg>
                    刷新记录
                  </el-button>
                </div>
              </div>

              <div
                v-if="activeJob?.status === 'approved'"
                class="batch-alert"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><circle
                  cx="12"
                  cy="12"
                  r="9"
                /><path d="m8.5 12.5 2.5 2.5 4.5-5" /></svg>
                该批次已全部审核通过，可以发布到用户题库。
              </div>
              <div
                v-if="activeJob?.status === 'published'"
                class="batch-alert"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                ><circle
                  cx="12"
                  cy="12"
                  r="9"
                /><path d="m8.5 12.5 2.5 2.5 4.5-5" /></svg>
                批次已发布，内容已进入对应学科资料表。
              </div>

              <el-table
                :data="activeJob?.records ?? []"
                empty-text="该批次没有解析记录"
                class="records-table"
                @selection-change="handleReviewSelection"
              >
                <el-table-column
                  type="selection"
                  width="48"
                  :selectable="canSelectReviewRecord"
                />
                <el-table-column
                  prop="row_no"
                  label="行号"
                  width="70"
                />
                <el-table-column
                  label="资料内容"
                  min-width="240"
                >
                  <template #default="scope">
                    <div class="record-content">
                      {{ recordContent(scope.row) }}
                    </div>
                    <div
                      v-if="scope.row.normalized_payload.question_type || scope.row.normalized_payload.item_type"
                      class="record-meta"
                    >
                      {{ scope.row.normalized_payload.question_type || scope.row.normalized_payload.item_type }}<span v-if="scope.row.normalized_payload.grade"> · {{ scope.row.normalized_payload.grade }}年级</span>
                    </div>
                  </template>
                </el-table-column>
                <el-table-column
                  label="校验结果"
                  min-width="190"
                >
                  <template #default="scope">
                    <span
                      v-if="scope.row.validation_errors.length"
                      class="validation-error"
                    >{{ validationText(scope.row) }}</span>
                    <span
                      v-else
                      class="validation-ok"
                    >
                      <svg
                        viewBox="0 0 24 24"
                        width="13"
                        height="13"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2.2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                      ><path d="M20 6 9 17l-5-5" /></svg>
                      校验通过
                    </span>
                  </template>
                </el-table-column>
                <el-table-column
                  label="审核状态"
                  width="120"
                >
                  <template #default="scope">
                    <span
                      class="status-badge"
                      :class="`is-${reviewTone(scope.row)}`"
                    ><i />{{ reviewName(scope.row.review_status) }}</span>
                  </template>
                </el-table-column>
                <el-table-column
                  label="操作"
                  min-width="180"
                  fixed="right"
                >
                  <template #default="scope">
                    <div class="row-actions">
                      <el-button
                        v-if="scope.row.validation_errors.length || scope.row.review_status === 'rejected'"
                        link
                        type="primary"
                        @click="openCorrection(scope.row)"
                      >
                        修正
                      </el-button>
                      <el-button
                        v-if="scope.row.review_status === 'pending' && !scope.row.validation_errors.length"
                        link
                        type="success"
                        @click="reviewRecord(scope.row, 'approved')"
                      >
                        通过
                      </el-button>
                      <el-button
                        v-if="scope.row.review_status === 'pending'"
                        link
                        type="danger"
                        @click="reviewRecord(scope.row, 'rejected')"
                      >
                        退回
                      </el-button>
                      <span
                        v-if="scope.row.review_status === 'published'"
                        class="muted"
                      >已入库</span>
                    </div>
                  </template>
                </el-table-column>
              </el-table>

              <div class="batch-footer">
                <el-button @click="backToJobs">
                  <svg
                    class="btn-icon"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M19 12H5M12 19l-7-7 7-7" /></svg>
                  返回批次列表
                </el-button>
                <span>校验失败的行不能通过审核；发布操作不可重复执行。</span>
              </div>
            </el-card>
          </template>
        </template>
      </el-main>
    </el-container>
  </el-container>

  <el-dialog
    v-model="correctionDialog"
    title="修正导入记录"
    width="680px"
    destroy-on-close
  >
    <div class="correction-caption">
      修改 JSON 格式的标准字段。保存后后端会重新校验该记录。
    </div>
    <el-input
      v-model="correctionJson"
      type="textarea"
      :rows="14"
      class="json-editor"
    />
    <template #footer>
      <el-button @click="correctionDialog = false">
        取消
      </el-button>
      <el-button
        type="primary"
        @click="saveCorrection"
      >
        保存并重新校验
      </el-button>
    </template>
  </el-dialog>
</template>
