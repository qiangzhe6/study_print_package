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
const loginForm = ref({ username: '', password: '' })
const importForm = ref({
  subject: 'math' as 'math' | 'chinese' | 'english',
  contentType: 'word_problem',
  grade: '3',
  sourceDescription: '',
  rightsBasis: '',
  sourceUrl: '',
  templateCode: 'math_word_problem_v11',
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
  if (importForm.value.templateCode.startsWith('v12_unified')) return
  if (importForm.value.subject === 'math') importForm.value.templateCode = 'math_word_problem_v11'
  else if (importForm.value.subject === 'chinese' && importForm.value.contentType === 'character') importForm.value.templateCode = 'chinese_vocab_v11'
  else if (importForm.value.subject === 'chinese') importForm.value.templateCode = 'chinese_text_v11'
  else importForm.value.templateCode = 'english_exercise_v11'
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
    let filename = '小学学习打印助手_V1.2_数学语文英语三科统一导入模板.xlsx'
    let response = await fetch(`${base}/api/v1/admin/templates/v12-unified`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {}
    })
    if (!response.ok) {
      filename = '小学学习打印助手_V1.1_标准资料导入模板.xlsx'
      response = await fetch(`${base}/api/v1/admin/templates/math-word-problem-v11`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      })
    }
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

function subjectName(subject: ImportJob['subject']): string {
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

function statusType(status: string): 'success' | 'warning' | 'danger' | 'info' {
  if (status === 'published' || status === 'approved') return 'success'
  if (status === 'review_required' || status === 'parsing') return 'warning'
  if (status === 'failed' || status === 'rejected') return 'danger'
  return 'info'
}

function reviewName(status: ImportRecord['review_status']): string {
  const labels = { pending: '待审核', approved: '已通过', rejected: '已退回', published: '已发布' }
  return labels[status]
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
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
    class="login-page"
  >
    <div class="login-decoration decoration-one" />
    <div class="login-decoration decoration-two" />
    <el-card
      class="login-card"
      shadow="always"
    >
      <div class="login-brand">
        <span class="brand-mark">练</span><div><strong>小学学习打印助手</strong><small>管理工作台 · 内容与审核</small></div>
      </div>
      <div class="login-heading">
        <h1>管理员登录</h1><p>登录后管理学习资料导入、审核与发布</p>
      </div>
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
          登录管理后台
        </el-button>
      </el-form>
      <div class="login-tip">
        需要先启动后端并配置管理员账号。密码不会保存在浏览器中。
      </div>
    </el-card>
    <div class="login-footer">
      小学学习打印助手 <span>·</span> 安全管理入口
    </div>
  </div>

  <el-container
    v-else
    class="app-shell"
  >
    <el-aside
      class="sidebar"
      width="238px"
    >
      <div class="sidebar-brand">
        <span class="brand-mark">练</span><div><strong>学习打印助手</strong><small>内容管理平台</small></div>
      </div>
      <div class="nav-caption">
        工作空间
      </div>
      <el-menu
        :default-active="activePage"
        class="side-menu"
        @select="handleMenuSelect"
      >
        <el-menu-item index="dashboard">
          <span class="nav-icon">▦</span><span>工作台</span>
        </el-menu-item>
        <el-menu-item index="imports">
          <span class="nav-icon">⇧</span><span>资料导入</span>
        </el-menu-item>
        <el-menu-item index="review">
          <span class="nav-icon">✓</span><span>导入审核</span><el-badge
            v-if="waitingCount"
            :value="waitingCount"
            class="nav-badge"
          />
        </el-menu-item>
      </el-menu>
      <div class="sidebar-note">
        <span class="status-dot" /> 后端 API 管理模式<br><small>审核和发布操作会写入审计记录</small>
      </div>
    </el-aside>

    <el-container class="main-container">
      <el-header class="topbar">
        <div class="breadcrumb">
          <span>管理工作台</span><b>/</b><strong>{{ pageTitle }}</strong>
        </div>
        <div class="account-area">
          <span
            class="api-indicator"
            :class="{ disconnected: !apiAvailable }"
          ><i /> {{ apiAvailable ? 'API 已连接' : 'API 未连接' }}</span>
          <el-dropdown
            trigger="click"
            @command="handleAccountCommand"
          >
            <button class="account-button">
              <span class="avatar">{{ (profile?.display_name || profile?.username || '管').slice(0, 1) }}</span><span class="account-name">{{ profile?.display_name || profile?.username || '管理员' }}<small>{{ profile?.role_code || 'admin' }}</small></span><span class="chevron">⌄</span>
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
            <div>
              <div class="eyebrow">
                OVERVIEW
              </div><h1>工作台</h1><p>查看导入任务状态，快速处理待审核资料。</p>
            </div><el-button
              type="primary"
              @click="navigate('imports')"
            >
              ＋ 新建资料导入
            </el-button>
          </div>
          <div class="stat-grid">
            <el-card
              class="stat-card"
              shadow="never"
            >
              <div class="stat-label">
                导入任务
              </div><div class="stat-value">
                {{ jobs.length }}<small>个</small>
              </div><div class="stat-foot">
                最近 100 条任务记录
              </div><span class="stat-symbol blue">▤</span>
            </el-card>
            <el-card
              class="stat-card"
              shadow="never"
            >
              <div class="stat-label">
                待审核批次
              </div><div class="stat-value">
                {{ waitingCount }}<small>个</small>
              </div><div class="stat-foot">
                审核通过后方可发布
              </div><span class="stat-symbol amber">◷</span>
            </el-card>
            <el-card
              class="stat-card"
              shadow="never"
            >
              <div class="stat-label">
                已发布批次
              </div><div class="stat-value">
                {{ publishedCount }}<small>个</small>
              </div><div class="stat-foot">
                累计发布 {{ jobs.filter((job) => job.status === 'published').reduce((sum, job) => sum + job.total_rows, 0) }} 条记录
              </div><span class="stat-symbol green">✓</span>
            </el-card>
            <el-card
              class="stat-card"
              shadow="never"
            >
              <div class="stat-label">
                待修正记录
              </div><div class="stat-value">
                {{ errorRows }}<small>条</small>
              </div><div class="stat-foot">
                所有批次共 {{ totalRows }} 条解析记录
              </div><span class="stat-symbol red">!</span>
            </el-card>
          </div>
          <el-card
            class="content-card"
            shadow="never"
          >
            <div class="section-heading">
              <div><h2>最近导入任务</h2><p>数据来自后端导入任务，不含演示数据。</p></div><el-button
                text
                type="primary"
                :loading="jobsBusy"
                @click="loadJobs"
              >
                刷新
              </el-button>
            </div>
            <el-table
              v-loading="jobsBusy"
              :data="jobs.slice(0, 8)"
              empty-text="还没有导入任务，先上传一份资料吧。"
              row-class-name="table-row"
            >
              <el-table-column
                prop="filename"
                label="文件名称"
                min-width="190"
              >
                <template #default="scope">
                  <div class="file-cell">
                    <span class="file-icon">DOC</span><div><strong>{{ scope.row.filename || `导入批次 #${scope.row.id}` }}</strong><small>{{ formatDate(scope.row.created_at) }}</small></div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                label="学科 / 年级"
                min-width="120"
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
                width="130"
              >
                <template #default="scope">
                  <strong>{{ scope.row.valid_rows }}</strong><span class="muted"> / {{ scope.row.total_rows }} 有效</span>
                </template>
              </el-table-column>
              <el-table-column
                label="状态"
                width="110"
              >
                <template #default="scope">
                  <el-tag
                    :type="statusType(scope.row.status)"
                    effect="light"
                    round
                  >
                    {{ statusName(scope.row.status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                width="100"
                align="right"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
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
              <p>导入任务完成后，会显示在这里。</p><el-button
                type="primary"
                plain
                @click="navigate('imports')"
              >
                创建第一条导入
              </el-button>
            </div>
          </el-card>
          <div class="notice-strip">
            <span class="notice-icon">i</span><span><strong>内容安全提醒</strong>　发布前请确认资料来源和授权依据。审核通过后，内容才会写入用户可用题库。</span>
          </div>
        </template>

        <template v-else-if="activePage === 'imports'">
          <div class="page-heading">
            <div>
              <div class="eyebrow">
                CONTENT CENTER
              </div><h1>资料导入</h1><p>上传结构化学习资料，系统校验后进入待审核区。</p>
            </div><el-button @click="navigate('dashboard')">
              返回工作台
            </el-button>
          </div>
          <div class="import-layout">
            <el-card
              class="content-card import-form-card"
              shadow="never"
            >
              <div class="section-heading">
                <div><h2>创建导入任务</h2><p>支持 CSV、TSV、TXT、XLSX、DOCX 和文本型 PDF。</p></div><span class="required-note">* 必填</span>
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
                  <el-form-item label="V1.1 标准模板">
                    <el-button @click="downloadTemplate">下载当前学科模板</el-button>
                  </el-form-item>
                  <el-form-item label="重复内容策略">
                    <el-switch v-model="importForm.replaceExisting" active-text="允许幂等替换" inactive-text="拒绝重复" />
                  </el-form-item>
                </div>
                <el-form-item
                  label="选择资料文件"
                  required
                >
                  <label
                    class="upload-box"
                    for="import-file"
                  ><span class="upload-icon">⇧</span><strong>{{ selectedFile?.name || '点击选择文件' }}</strong><small>{{ selectedFile ? `${(selectedFile.size / 1024).toFixed(1)} KB · 已准备上传` : '支持 CSV / TSV / TXT / XLSX / DOCX / 文本型 PDF' }}</small><input
                    id="import-file"
                    type="file"
                    accept=".csv,.tsv,.txt,.xlsx,.docx,.pdf"
                    @change="handleFileChange"
                  ></label>
                </el-form-item>
                <div class="upload-warning">
                  上传文件会发送至后端私有存储。请勿上传无授权的教材、教辅或试卷内容。
                </div>
                <div class="form-actions">
                  <el-button @click="resetImportForm">
                    清空表单
                  </el-button><el-button
                    type="primary"
                    :loading="importBusy"
                    @click="submitImport"
                  >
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
                <div><h2>导入流程</h2><p>每条资料都会先校验，再审核发布。</p></div>
              </div>
              <div class="guide-steps">
                <div class="guide-step active">
                  <span>01</span><div><strong>上传资料</strong><small>选择学科、来源及文件</small></div>
                </div><div class="guide-line" /><div class="guide-step">
                  <span>02</span><div><strong>检查解析</strong><small>查看字段和错误行</small></div>
                </div><div class="guide-line" /><div class="guide-step">
                  <span>03</span><div><strong>逐条审核</strong><small>通过或退回修正</small></div>
                </div><div class="guide-line" /><div class="guide-step">
                  <span>04</span><div><strong>发布入库</strong><small>所有记录通过后发布</small></div>
                </div>
              </div>
              <el-divider />
              <h3>文件字段要求</h3>
              <ul class="guide-list">
                <li><strong>数学应用题</strong> Sheet：question_type、stem、answer 必填</li><li><strong>语文词条 / 古诗课文</strong> 使用独立 Sheet 与模板表头</li><li><strong>阅读理解</strong> 使用文章主记录关联 question_no 子题</li><li><strong>作文任务</strong> 使用 genre、title_or_prompt 与稿纸行数</li><li><strong>英语练习</strong> 使用 exercise_type、prompt、answer</li>
              </ul>
              <el-alert
                title="提醒"
                description="每行必须具备对应学科的必填内容。解析错误行需先修正，且批次所有记录审核通过后才能发布。"
                type="info"
                :closable="false"
                show-icon
              />
            </el-card>
          </div>
          <el-card
            class="content-card jobs-card"
            shadow="never"
          >
            <div class="section-heading">
              <div><h2>导入任务</h2><p>查看最近提交的资料及处理进度。</p></div><el-button
                text
                type="primary"
                :loading="jobsBusy"
                @click="loadJobs"
              >
                刷新列表
              </el-button>
            </div><el-table
              v-loading="jobsBusy"
              :data="jobs"
              empty-text="暂无导入任务"
            >
              <el-table-column
                prop="id"
                label="任务号"
                width="95"
              >
                <template #default="scope">
                  #{{ scope.row.id }}
                </template>
              </el-table-column><el-table-column
                prop="filename"
                label="文件名称"
                min-width="180"
              /><el-table-column
                label="学科"
                width="100"
              >
                <template #default="scope">
                  {{ subjectName(scope.row.subject) }}
                </template>
              </el-table-column><el-table-column
                label="记录进度"
                width="150"
              >
                <template #default="scope">
                  {{ scope.row.valid_rows }} / {{ scope.row.total_rows }} 有效
                </template>
              </el-table-column><el-table-column
                label="状态"
                width="115"
              >
                <template #default="scope">
                  <el-tag
                    :type="statusType(scope.row.status)"
                    effect="light"
                    round
                  >
                    {{ statusName(scope.row.status) }}
                  </el-tag>
                </template>
              </el-table-column><el-table-column
                label="提交时间"
                min-width="170"
              >
                <template #default="scope">
                  {{ formatDate(scope.row.created_at) }}
                </template>
              </el-table-column><el-table-column
                label="操作"
                width="100"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
                    @click="openJob(scope.row.id)"
                  >
                    打开
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-card>
        </template>

        <template v-else>
          <div class="page-heading">
            <div>
              <div class="eyebrow">
                REVIEW QUEUE
              </div><h1>导入审核</h1><p>检查解析结果和校验问题，逐条审核后再发布。</p>
            </div><div class="heading-actions">
              <el-button @click="loadJobs">
                任务列表
              </el-button><el-button
                type="primary"
                plain
                @click="navigate('imports')"
              >
                ＋ 新建导入
              </el-button>
            </div>
          </div>
          <el-card
            v-if="!activeJobId"
            class="content-card"
            shadow="never"
          >
            <div class="section-heading">
              <div><h2>选择导入批次</h2><p>从任务列表打开一批资料开始审核。</p></div><el-button
                text
                type="primary"
                @click="loadJobs"
              >
                刷新
              </el-button>
            </div><el-table
              v-loading="jobsBusy"
              :data="jobs"
              empty-text="没有可审核的导入任务"
            >
              <el-table-column
                label="导入批次"
                min-width="210"
              >
                <template #default="scope">
                  <strong>#{{ scope.row.id }} · {{ scope.row.filename || '未命名文件' }}</strong>
                </template>
              </el-table-column><el-table-column
                label="学科 / 年级"
                width="140"
              >
                <template #default="scope">
                  {{ subjectName(scope.row.subject) }}<span
                    v-if="scope.row.grade"
                    class="muted"
                  > · {{ scope.row.grade }}年级</span>
                </template>
              </el-table-column><el-table-column
                label="记录数"
                width="130"
              >
                <template #default="scope">
                  {{ scope.row.total_rows }} 条 <span class="muted">（错误 {{ scope.row.error_rows }}）</span>
                </template>
              </el-table-column><el-table-column
                label="状态"
                width="110"
              >
                <template #default="scope">
                  <el-tag
                    :type="statusType(scope.row.status)"
                    effect="light"
                    round
                  >
                    {{ statusName(scope.row.status) }}
                  </el-tag>
                </template>
              </el-table-column><el-table-column
                label="操作"
                width="100"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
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
                  </div><h2>{{ jobs.find((job) => job.id === activeJobId)?.filename || '导入资料详情' }}</h2><p>{{ subjectName(jobs.find((job) => job.id === activeJobId)?.subject ?? null) }}　·　{{ formatDate(jobs.find((job) => job.id === activeJobId)?.created_at ?? null) }}</p>
                </div><el-tag
                  v-if="activeJob"
                  :type="statusType(activeJob.status)"
                  effect="light"
                  round
                  size="large"
                >
                  {{ statusName(activeJob.status) }}
                </el-tag>
              </div>
              <div class="batch-metrics">
                <div><span>总记录</span><strong>{{ activeJob?.total_rows ?? '—' }}</strong></div><div><span>有效记录</span><strong class="text-green">{{ activeJob?.valid_rows ?? '—' }}</strong></div><div><span>错误记录</span><strong class="text-red">{{ activeJob?.error_rows ?? '—' }}</strong></div><div><span>待审核</span><strong>{{ activeJob?.records?.filter((record) => record.review_status === 'pending').length ?? '—' }}</strong></div>
              </div>
              <div class="review-toolbar">
                <div><h3>解析记录</h3><span>通过或退回单条记录；错误记录需修改后重新审核。</span></div><el-button
                  v-if="activeJob?.status === 'approved'"
                  type="success"
                  :loading="detailBusy"
                  @click="publishJob"
                >
                  全部通过，发布到题库
                </el-button><el-button
                  v-else-if="activeJob?.status === 'published'"
                  type="success"
                  disabled
                >
                  该批次已发布
                </el-button><el-button
                  v-else
                  text
                  type="primary"
                  :loading="detailBusy"
                  @click="refreshActiveJob"
                >
                  刷新记录
                </el-button>
              </div>
              <el-alert
                v-if="activeJob?.status === 'approved'"
                class="batch-alert"
                title="该批次已全部审核通过，可以发布。"
                type="success"
                :closable="false"
                show-icon
              />
              <el-alert
                v-if="activeJob?.status === 'published'"
                class="batch-alert"
                title="批次已发布，内容已进入对应学科资料表。"
                type="success"
                :closable="false"
                show-icon
              />
              <el-table
                :data="activeJob?.records ?? []"
                empty-text="该批次没有解析记录"
                class="records-table"
              >
                <el-table-column
                  prop="row_no"
                  label="行号"
                  width="70"
                />
                <el-table-column
                  label="资料内容"
                  min-width="220"
                >
                  <template #default="scope">
                    <div class="record-content">
                      {{ recordContent(scope.row) }}
                    </div><div
                      v-if="scope.row.normalized_payload.question_type || scope.row.normalized_payload.item_type"
                      class="record-meta"
                    >
                      {{ scope.row.normalized_payload.question_type || scope.row.normalized_payload.item_type }}<span v-if="scope.row.normalized_payload.grade"> · {{ scope.row.normalized_payload.grade }}年级</span>
                    </div>
                  </template>
                </el-table-column>
                <el-table-column
                  label="校验结果"
                  min-width="180"
                >
                  <template #default="scope">
                    <span
                      v-if="scope.row.validation_errors.length"
                      class="validation-error"
                    >{{ validationText(scope.row) }}</span><span
                      v-else
                      class="validation-ok"
                    >✓ 校验通过</span>
                  </template>
                </el-table-column>
                <el-table-column
                  label="审核状态"
                  width="110"
                >
                  <template #default="scope">
                    <el-tag
                      :type="scope.row.review_status === 'approved' || scope.row.review_status === 'published' ? 'success' : scope.row.review_status === 'rejected' || scope.row.validation_errors.length ? 'danger' : 'warning'"
                      effect="light"
                      round
                    >
                      {{ reviewName(scope.row.review_status) }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column
                  label="操作"
                  min-width="185"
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
                      </el-button><el-button
                        v-if="scope.row.review_status === 'pending' && !scope.row.validation_errors.length"
                        link
                        type="success"
                        @click="reviewRecord(scope.row, 'approved')"
                      >
                        通过
                      </el-button><el-button
                        v-if="scope.row.review_status === 'pending'"
                        link
                        type="danger"
                        @click="reviewRecord(scope.row, 'rejected')"
                      >
                        退回
                      </el-button><span
                        v-if="scope.row.review_status === 'published'"
                        class="muted"
                      >已入库</span>
                    </div>
                  </template>
                </el-table-column>
              </el-table>
              <div class="batch-footer">
                <el-button @click="backToJobs">
                  返回批次列表
                </el-button><span>校验失败的行不能通过审核；发布操作不可重复执行。</span>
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
      </el-button><el-button
        type="primary"
        @click="saveCorrection"
      >
        保存并重新校验
      </el-button>
    </template>
  </el-dialog>
</template>

<style>
:root{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;color:#243349;background:#f4f7fb;font-synthesis:none;text-rendering:optimizeLegibility}*{box-sizing:border-box}body{margin:0;min-width:320px;min-height:100vh;background:#f4f7fb}.login-page{position:relative;display:grid;min-height:100vh;place-items:center;overflow:hidden;padding:32px;background:linear-gradient(135deg,#edf4ff 0%,#f8faff 48%,#eef8f7 100%)}.login-decoration{position:absolute;border-radius:50%;filter:blur(1px);pointer-events:none}.decoration-one{width:480px;height:480px;right:-140px;top:-180px;background:#dceaff88}.decoration-two{width:370px;height:370px;left:-125px;bottom:-170px;background:#d7f0e788}.login-card{position:relative;width:min(100%,440px);padding:30px 32px 26px;border:1px solid #e8edf4;border-radius:18px;box-shadow:0 24px 70px #273d5c14}.login-card .el-card__body{padding:0}.login-brand,.sidebar-brand{display:flex;align-items:center;gap:12px}.brand-mark{display:grid;width:44px;height:44px;place-items:center;border-radius:13px;background:linear-gradient(145deg,#347bd6,#2767bd);color:white;font-size:20px;font-weight:800;box-shadow:0 7px 15px #3276ce35}.login-brand strong,.sidebar-brand strong{display:block;color:#23364e;font-size:15px}.login-brand small,.sidebar-brand small{display:block;margin-top:4px;color:#91a0b2;font-size:11px}.login-heading{margin:35px 0 23px}.login-heading h1{margin:0 0 8px;color:#22354d;font-size:25px;letter-spacing:.3px}.login-heading p,.page-heading p{margin:0;color:#8492a4;font-size:13px}.login-card .el-form-item{margin-bottom:20px}.login-card .el-form-item__label{padding-bottom:7px;color:#46566c;font-size:12px;font-weight:600}.login-submit{width:100%;margin-top:5px;border-radius:9px;font-weight:600;letter-spacing:1px}.login-tip{margin-top:19px;color:#99a5b4;font-size:11px;line-height:1.7;text-align:center}.login-footer{position:absolute;bottom:22px;color:#a6b0bd;font-size:11px}.login-footer span{padding:0 5px;color:#c7cfd8}.app-shell{min-height:100vh}.sidebar{position:fixed;z-index:5;top:0;bottom:0;left:0;display:flex;flex-direction:column;background:#182c45;color:#d7e2ee}.sidebar-brand{height:83px;padding:0 22px;border-bottom:1px solid #ffffff12}.sidebar-brand .brand-mark{width:37px;height:37px;border-radius:11px;background:#3779ce;font-size:17px}.sidebar-brand strong{color:#f5f8fc;font-size:13px}.sidebar-brand small{color:#8da2b9;font-size:10px}.nav-caption{padding:26px 22px 10px;color:#7890aa;font-size:10px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase}.side-menu{border:0;background:transparent}.side-menu .el-menu-item{height:46px;margin:3px 12px;padding:0 14px!important;border-radius:8px;color:#b8c7d7;font-size:13px}.side-menu .el-menu-item:hover{background:#ffffff0c;color:#fff}.side-menu .el-menu-item.is-active{background:#2b4d73;color:#fff}.nav-icon{display:inline-grid;width:24px;margin-right:8px;place-items:center;font-size:17px}.nav-badge{margin-left:auto}.nav-badge .el-badge__content{border:0;background:#e39a45}.sidebar-note{margin:auto 18px 22px;padding:13px 12px;border:1px solid #ffffff15;border-radius:9px;color:#9eb0c4;font-size:10px;line-height:1.8}.sidebar-note small{color:#7188a1}.status-dot{display:inline-block;width:7px;height:7px;margin:0 6px 1px 0;border-radius:50%;background:#48c48a;box-shadow:0 0 0 3px #48c48a20}.main-container{min-height:100vh;margin-left:238px}.topbar{position:sticky;z-index:4;top:0;display:flex;height:66px;align-items:center;justify-content:space-between;border-bottom:1px solid #e8edf3;background:#ffffffed;padding:0 34px;backdrop-filter:blur(12px)}.breadcrumb{display:flex;align-items:center;gap:11px;color:#91a0b0;font-size:12px}.breadcrumb b{color:#c5cdd7;font-weight:400}.breadcrumb strong{color:#35475e;font-size:12px}.account-area,.account-button{display:flex;align-items:center}.account-area{gap:24px}.api-indicator{display:flex;align-items:center;gap:7px;color:#7a8a9d;font-size:11px}.api-indicator i{width:7px;height:7px;border-radius:50%;background:#32b77d}.api-indicator.disconnected i{background:#db7772}.account-button{gap:9px;border:0;background:transparent;color:#36475c;cursor:pointer;text-align:left}.avatar{display:grid;width:31px;height:31px;place-items:center;border-radius:50%;background:#e5effb;color:#3777c5;font-size:13px;font-weight:700}.account-name{font-size:12px;font-weight:600}.account-name small{display:block;margin-top:3px;color:#a0aab6;font-size:10px;font-weight:400}.chevron{color:#9ba8b5}.main-content{width:min(100%,1500px);margin:0 auto;padding:29px 34px 42px}.page-heading{display:flex;align-items:center;justify-content:space-between;margin-bottom:23px}.page-heading h1{margin:5px 0 7px;color:#24364d;font-size:25px;letter-spacing:.2px}.eyebrow{color:#a1adbb;font-size:9px;font-weight:700;letter-spacing:1.8px}.page-heading .el-button{border-radius:8px}.stat-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:15px;margin-bottom:20px}.stat-card,.content-card{border:1px solid #e9eef4;border-radius:11px;background:#fff}.stat-card{position:relative;overflow:hidden;min-height:135px}.stat-card .el-card__body{position:relative;padding:17px 19px}.stat-label{color:#77879a;font-size:12px}.stat-value{margin-top:9px;color:#263a53;font-size:28px;font-weight:700;letter-spacing:-.7px}.stat-value small{margin-left:4px;color:#98a5b3;font-size:12px;font-weight:400}.stat-foot{margin-top:4px;color:#a0abb8;font-size:10px}.stat-symbol{position:absolute;top:19px;right:19px;display:grid;width:34px;height:34px;place-items:center;border-radius:10px;font-size:17px;font-weight:700}.stat-symbol.blue{background:#edf4ff;color:#4484d2}.stat-symbol.amber{background:#fff5e7;color:#d7963d}.stat-symbol.green{background:#eaf8f1;color:#3aaf7d}.stat-symbol.red{background:#fff0ef;color:#da7773}.content-card .el-card__body{padding:21px 22px}.section-heading{display:flex;align-items:center;justify-content:space-between;margin-bottom:17px}.section-heading h2{margin:0 0 6px;color:#2d3e53;font-size:15px}.section-heading p{margin:0;color:#9aa6b4;font-size:11px}.section-heading .el-button{font-size:12px}.el-table{--el-table-border-color:#edf0f4;--el-table-header-bg-color:#f8fafc;--el-table-header-text-color:#8794a4;--el-table-text-color:#4b5c70;font-size:12px}.el-table th.el-table__cell{height:42px;font-size:11px;font-weight:600}.el-table td.el-table__cell{height:54px}.el-table .cell{line-height:1.5}.file-cell{display:flex;align-items:center;gap:10px}.file-icon{display:grid;width:32px;height:35px;place-items:center;border-radius:7px;background:#eef4fd;color:#5584bf;font-size:8px;font-weight:800}.file-cell strong{display:block;max-width:230px;overflow:hidden;color:#3b4e64;font-size:12px;text-overflow:ellipsis;white-space:nowrap}.file-cell small{display:block;margin-top:4px;color:#a3adba;font-size:10px}.muted{color:#a3adba;font-size:11px}.empty-action{padding:12px 0 0;color:#97a3b1;font-size:12px;text-align:center}.notice-strip{display:flex;align-items:center;gap:10px;margin-top:16px;padding:13px 15px;border:1px solid #e5eef8;border-radius:9px;background:#f5f9fe;color:#7b8b9d;font-size:11px}.notice-strip strong{color:#4b6685}.notice-icon{display:grid;width:19px;height:19px;flex:none;place-items:center;border-radius:50%;background:#dfebf9;color:#5887bc;font-size:12px;font-weight:700}.import-layout{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(270px,.8fr);align-items:start;gap:17px}.import-form-card .el-card__body{padding:22px 24px}.required-note{color:#b0a1a1;font-size:10px}.import-form .el-form-item{margin-bottom:15px}.import-form .el-form-item__label{padding-bottom:6px;color:#506178;font-size:11px;font-weight:600}.form-row{display:grid;grid-template-columns:1fr 1fr;gap:15px}.full-width{width:100%}.upload-box{display:flex;width:100%;min-height:135px;flex-direction:column;align-items:center;justify-content:center;gap:8px;border:1px dashed #bfd0e4;border-radius:10px;background:#f9fbfe;color:#526b87;cursor:pointer;transition:.15s}.upload-box:hover{border-color:#5b91d1;background:#f3f8ff}.upload-box input{display:none}.upload-icon{display:grid;width:34px;height:34px;place-items:center;border-radius:10px;background:#e8f1fc;color:#4782c6;font-size:20px}.upload-box strong{max-width:90%;overflow:hidden;color:#48617e;font-size:12px;text-overflow:ellipsis;white-space:nowrap}.upload-box small{color:#9aa7b6;font-size:10px}.upload-warning{padding:10px 12px;border-radius:7px;background:#fff9ed;color:#a88955;font-size:10px;line-height:1.6}.form-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}.form-actions .el-button{border-radius:7px}.guide-card .el-card__body{padding:22px}.guide-steps{display:flex;flex-direction:column;align-items:stretch;margin:8px 0 18px}.guide-step{display:flex;align-items:center;gap:11px}.guide-step>span{display:grid;width:30px;height:30px;flex:none;place-items:center;border-radius:50%;background:#f0f3f7;color:#8694a4;font-size:9px;font-weight:700}.guide-step.active>span{background:#e7f1ff;color:#4280c5}.guide-step strong{display:block;color:#52647a;font-size:11px}.guide-step small{display:block;margin-top:3px;color:#a0abb7;font-size:10px}.guide-line{height:15px;margin:3px 0 3px 14px;border-left:1px dashed #d9e0e8}.guide-card h3{margin:4px 0 10px;color:#52647b;font-size:11px}.guide-list{margin:0 0 16px;padding-left:17px;color:#8593a2;font-size:10px;line-height:2}.guide-list strong{color:#64758a}.guide-card .el-alert{padding:9px 10px}.guide-card .el-alert__title,.guide-card .el-alert__description{font-size:10px}.jobs-card{margin-top:17px}.jobs-card .el-card__body{padding:20px 22px}.heading-actions{display:flex;gap:8px}.batch-card .el-card__body{padding:23px}.batch-header{display:flex;align-items:flex-start;justify-content:space-between;padding-bottom:18px;border-bottom:1px solid #eef1f5}.batch-kicker{color:#8d9aac;font-size:10px;letter-spacing:.4px}.batch-header h2{margin:7px 0;color:#2d4058;font-size:18px}.batch-header p{margin:0;color:#9ca8b5;font-size:11px}.batch-metrics{display:grid;grid-template-columns:repeat(4,1fr);margin:18px 0 21px;padding:15px 0;border:1px solid #edf1f5;border-radius:9px;background:#fafbfd}.batch-metrics>div{padding:0 18px;border-right:1px solid #edf1f5}.batch-metrics>div:last-child{border:0}.batch-metrics span{display:block;color:#95a1af;font-size:10px}.batch-metrics strong{display:block;margin-top:6px;color:#41546c;font-size:19px}.batch-metrics .text-green{color:#39a879}.batch-metrics .text-red{color:#d77770}.review-toolbar{display:flex;align-items:center;justify-content:space-between;margin-bottom:13px}.review-toolbar h3{margin:0 0 5px;color:#35475d;font-size:13px}.review-toolbar span{color:#99a5b1;font-size:10px}.review-toolbar .el-button{font-size:11px}.batch-alert{margin-bottom:12px}.records-table .record-content{max-height:70px;overflow:hidden;color:#43556a;line-height:1.6}.record-meta{margin-top:5px;color:#9aa6b5;font-size:10px}.validation-error{color:#cf6d64;font-size:10px;line-height:1.6}.validation-ok{color:#43a87c;font-size:10px}.row-actions{display:flex;align-items:center;gap:4px}.row-actions .el-button{padding:3px 2px;font-size:11px}.batch-footer{display:flex;align-items:center;justify-content:space-between;margin-top:17px;color:#a3adba;font-size:10px}.batch-footer .el-button{font-size:11px}.correction-caption{margin:-8px 0 12px;color:#8f9cac;font-size:11px}.json-editor textarea{font-family:Consolas,"SFMono-Regular",monospace;font-size:12px;line-height:1.6}
@media(max-width:1100px){.main-content{padding-right:22px;padding-left:22px}.topbar{padding:0 22px}.stat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.import-layout{grid-template-columns:1fr}.guide-card{order:-1}.guide-steps{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.guide-line{display:none}.guide-step{align-items:flex-start;flex-direction:column}.guide-list{columns:2}}
@media(max-width:700px){.sidebar{width:65px!important}.sidebar-brand{justify-content:center;padding:0}.sidebar-brand>div,.nav-caption,.side-menu .el-menu-item span:not(.nav-icon),.sidebar-note{display:none}.sidebar-brand .brand-mark{width:36px;height:36px}.side-menu .el-menu-item{justify-content:center;margin:5px 7px;padding:0!important}.nav-icon{margin:0}.nav-badge{display:none}.main-container{margin-left:65px}.topbar{height:58px;padding:0 13px}.breadcrumb{gap:6px;font-size:10px}.api-indicator{display:none}.account-area{gap:0}.account-name{display:none}.main-content{padding:21px 13px 30px}.page-heading{align-items:flex-start;gap:12px}.page-heading h1{font-size:21px}.page-heading p{max-width:240px;font-size:11px;line-height:1.6}.page-heading>.el-button,.heading-actions{flex:none}.heading-actions{flex-direction:column}.stat-grid{gap:9px}.stat-card{min-height:120px}.stat-card .el-card__body{padding:13px}.stat-value{font-size:24px}.stat-symbol{top:12px;right:12px;width:28px;height:28px}.content-card .el-card__body,.import-form-card .el-card__body{padding:16px 13px}.form-row{grid-template-columns:1fr;gap:0}.guide-steps{grid-template-columns:repeat(2,1fr)}.guide-list{columns:1}.batch-metrics{grid-template-columns:repeat(2,1fr);row-gap:14px}.batch-metrics>div:nth-child(2){border:0}.review-toolbar{align-items:flex-start;gap:10px;flex-direction:column}.batch-footer{align-items:flex-start;gap:10px;flex-direction:column}.login-card{padding:25px 22px}.login-page{padding:18px}}
</style>
