<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ApiError,
  apiRequest,
  clearSession,
  deleteContent,
  fetchContentDetail,
  fetchContentList,
  fetchContentStats,
  fetchOverview,
  fetchUsers,
  getProfile,
  getToken,
  login,
  updateContent,
  type AdminOverview,
  type AdminProfile,
  type AdminUserListResponse,
  type ContentDetail,
  type ContentItem,
  type ContentListResponse,
  type ContentStats,
  type ContentTypeOption,
  type SubjectCode
} from './core/api'

type PageKey = 'overview' | 'content' | 'users'
type TrendDays = 7 | 30 | 90
type EditFieldType = 'input' | 'textarea' | 'number' | 'select'
type EditFieldOption = { value: string; label: string }
type EditField = {
  key: string
  label: string
  type: EditFieldType
  options?: EditFieldOption[]
  placeholder?: string
  wide?: boolean
}

const FALLBACK_TYPES: Record<SubjectCode, ContentTypeOption[]> = {
  math: [
    { code: 'word_problem', label: '应用题' },
    { code: 'thinking', label: '思维综合题' },
    { code: 'calculation', label: '计算练习' }
  ],
  chinese: [
    { code: 'character', label: '生字' },
    { code: 'word', label: '词语' },
    { code: 'reading', label: '阅读理解' },
    { code: 'writing', label: '作文' },
    { code: 'poem', label: '古诗' },
    { code: 'dictation', label: '听写' },
    { code: 'article', label: '课文' }
  ],
  english: [
    { code: 'word', label: '单词' },
    { code: 'exercise', label: '语法练习' },
    { code: 'reading', label: '阅读理解' },
    { code: 'writing', label: '写作练习' },
    { code: 'phrase', label: '短语' },
    { code: 'sentence', label: '句子' }
  ]
}

const SUBJECT_COLORS: Record<string, string> = {
  math: '#2563eb',
  chinese: '#0f9d76',
  english: '#d18a1f'
}

const FIELD_LABELS: Record<string, string> = {
  stem: '题干',
  answer: '答案',
  explanation: '解析',
  question_type: '题型',
  difficulty: '难度',
  knowledge_point: '知识点',
  knowledge_tags: '知识点标签',
  options_json: '选项',
  sort_order: '排序',
  semester: '册次',
  unit_name: '单元',
  title: '标题',
  lesson_name: '课文',
  content: '内容',
  pinyin: '拼音',
  annotation: '注释',
  character_category: '生字类别',
  radical: '部首',
  stroke_count: '笔画数',
  structure: '结构',
  stroke_order: '笔顺',
  words_json: '组词',
  dictation_prompt: '听写提示',
  memorize_scope: '记忆范围',
  prompt_mode: '提示模式',
  english_text: '英文内容',
  chinese_meaning: '中文释义',
  phonetic: '音标',
  part_of_speech: '词性',
  example_sentence: '例句',
  plural_form: '复数',
  past_form: '过去式',
  exercise_type: '练习类型',
  prompt: '题干',
  body: '正文',
  genre: '体裁 / 类型',
  title_or_prompt: '写作题目',
  requirements: '写作要求',
  suggested_length: '建议字数',
  writing_lines: '写作行数',
  outline_tips: '提纲提示',
  rubric: '评分标准',
  picture_prompt: '图片提示'
}

const READING_QUESTIONS_PLACEHOLDER =
  '[{"question_no": 1, "question_type": "阅读理解", "question_text": "…", "answer": "…"}]'

const DIFFICULTY_OPTIONS: EditFieldOption[] = [
  { value: 'basic', label: '基础' },
  { value: 'intermediate', label: '提高' },
  { value: 'advanced', label: '拓展' }
]

const COMMON_FIELDS: EditField[] = [
  {
    key: 'grade',
    label: '年级',
    type: 'select',
    options: [1, 2, 3, 4, 5, 6].map((grade) => ({ value: String(grade), label: `${grade}年级` }))
  },
  {
    key: 'semester',
    label: '册次',
    type: 'select',
    options: [
      { value: '上册', label: '上册' },
      { value: '下册', label: '下册' }
    ]
  },
  { key: 'unit_name', label: '单元', type: 'input', placeholder: '例如：第一单元' },
  {
    key: 'status',
    label: '状态',
    type: 'select',
    options: [
      { value: 'published', label: '已发布' },
      { value: 'review', label: '待审核' },
      { value: 'draft', label: '草稿' },
      { value: 'disabled', label: '已停用' }
    ]
  },
  {
    key: 'rights_basis',
    label: '来源标注',
    type: 'select',
    options: [
      { value: '', label: '未标注' },
      { value: '原创生成', label: '原创生成' },
      { value: '用户提供', label: '用户提供' },
      { value: '网上搜索', label: '网上搜索' }
    ]
  },
  { key: 'source_note', label: '来源说明', type: 'textarea', placeholder: '例如：程序生成 / AI 生成 / 用户提供', wide: true }
]

function typeFields(subject: SubjectCode, contentType: string): EditField[] {
  if (subject === 'math') {
    return [
      { key: 'stem', label: '题干', type: 'textarea', wide: true },
      { key: 'answer', label: '答案', type: 'input' },
      { key: 'explanation', label: '解析', type: 'textarea', wide: true },
      { key: 'difficulty', label: '难度', type: 'select', options: DIFFICULTY_OPTIONS },
      { key: 'knowledge_point', label: '知识点', type: 'input' },
      { key: 'knowledge_tags', label: '知识点标签（逗号分隔）', type: 'input' },
      { key: 'sort_order', label: '排序', type: 'number' }
    ]
  }
  if (subject === 'chinese' && contentType !== 'reading' && contentType !== 'writing') {
    return [
      { key: 'title', label: '标题', type: 'input' },
      { key: 'lesson_name', label: '课文', type: 'input' },
      { key: 'content', label: '内容', type: 'textarea', wide: true },
      { key: 'pinyin', label: '拼音', type: 'input' },
      { key: 'annotation', label: '注释', type: 'textarea', wide: true },
      {
        key: 'character_category',
        label: '生字类别',
        type: 'select',
        options: [
          { value: '', label: '未设置' },
          { value: '一类字', label: '一类字' },
          { value: '二类字', label: '二类字' }
        ]
      },
      { key: 'radical', label: '部首', type: 'input' },
      { key: 'stroke_count', label: '笔画数', type: 'number' },
      { key: 'structure', label: '结构', type: 'input' },
      { key: 'stroke_order', label: '笔顺', type: 'textarea', wide: true },
      { key: 'words_json', label: '组词（逗号分隔）', type: 'input' },
      { key: 'sort_order', label: '排序', type: 'number' },
      { key: 'dictation_prompt', label: '听写提示', type: 'textarea', wide: true },
      { key: 'memorize_scope', label: '记忆范围', type: 'input' },
      { key: 'prompt_mode', label: '提示模式', type: 'input' }
    ]
  }
  if (subject === 'english' && contentType !== 'reading' && contentType !== 'writing' && contentType !== 'exercise') {
    return [
      { key: 'english_text', label: '英文内容', type: 'textarea', wide: true },
      { key: 'chinese_meaning', label: '中文释义', type: 'input' },
      { key: 'phonetic', label: '音标', type: 'input' },
      { key: 'part_of_speech', label: '词性', type: 'input' },
      { key: 'example_sentence', label: '例句', type: 'textarea', wide: true },
      { key: 'plural_form', label: '复数', type: 'input' },
      { key: 'past_form', label: '过去式', type: 'input' }
    ]
  }
  if (contentType === 'exercise') {
    return [
      { key: 'exercise_type', label: '练习类型', type: 'input' },
      { key: 'prompt', label: '题干', type: 'textarea', wide: true },
      { key: 'answer', label: '答案', type: 'input' },
      { key: 'explanation', label: '解析', type: 'textarea', wide: true },
      { key: 'difficulty', label: '难度', type: 'input' }
    ]
  }
  if (contentType === 'reading') {
    return [
      { key: 'title', label: '阅读标题', type: 'input' },
      { key: 'body', label: '阅读正文', type: 'textarea', wide: true },
      { key: 'genre', label: '体裁', type: 'input' },
      { key: 'difficulty', label: '难度', type: 'input' }
    ]
  }
  return [
    { key: 'title_or_prompt', label: '写作题目', type: 'input' },
    { key: 'genre', label: '写作类型', type: 'input' },
    { key: 'requirements', label: '写作要求', type: 'textarea', wide: true },
    { key: 'suggested_length', label: '建议字数', type: 'input' },
    { key: 'writing_lines', label: '写作行数', type: 'number' },
    { key: 'outline_tips', label: '提纲提示', type: 'textarea', wide: true },
    { key: 'rubric', label: '评分标准', type: 'textarea', wide: true },
    { key: 'picture_prompt', label: '图片提示', type: 'textarea', wide: true }
  ]
}

const activePage = ref<PageKey>('overview')
const profile = ref<AdminProfile | null>(getProfile())
const hasSession = ref(Boolean(getToken()))
const loginBusy = ref(false)
const apiAvailable = ref(false)
const loginForm = ref({ username: '', password: '' })

const overview = ref<AdminOverview | null>(null)
const overviewBusy = ref(false)
const trendDays = ref<TrendDays>(7)

const contentStats = ref<ContentStats | null>(null)
const statsBusy = ref(false)
const statsSubject = ref<SubjectCode>('math')
const contentList = ref<ContentListResponse | null>(null)
const contentBusy = ref(false)
const contentPage = ref(1)
const contentPageSize = 10
const contentFilters = ref({
  subject: 'math' as SubjectCode,
  content_type: 'word_problem',
  grade: 1,
  semester: '上册',
  keyword: '',
  status: 'all'
})

const detailDialog = ref(false)
const detailBusy = ref(false)
const detailItem = ref<ContentDetail | null>(null)
const editDialog = ref(false)
const editBusy = ref(false)
const editItem = ref<ContentDetail | null>(null)
const editForm = ref<Record<string, unknown>>({})
const editQuestionsText = ref('')

const users = ref<AdminUserListResponse | null>(null)
const usersBusy = ref(false)
const userPage = ref(1)
const userPageSize = 10
const userKeyword = ref('')
const userSort = ref<{ sort_by: string; sort_order: 'asc' | 'desc' }>({
  sort_by: 'created_at',
  sort_order: 'desc'
})

const pageLabels: Record<PageKey, string> = {
  overview: '数据总览',
  content: '内容库管理',
  users: '用户管理'
}
const pageTitle = computed(() => pageLabels[activePage.value])
const subjectOptions: Array<{ value: SubjectCode; label: string }> = [
  { value: 'math', label: '数学' },
  { value: 'chinese', label: '语文' },
  { value: 'english', label: '英语' }
]
const gradeOptions = [1, 2, 3, 4, 5, 6].map((grade) => ({ value: grade, label: `${grade}年级` }))
const semesterOptions = ['上册', '下册', '全部']
const statusOptions = [
  { value: 'all', label: '全部状态' },
  { value: 'published', label: '已发布' },
  { value: 'review', label: '待审核' },
  { value: 'draft', label: '草稿' },
  { value: 'disabled', label: '已停用' }
]

const currentTypes = computed<ContentTypeOption[]>(() => {
  return contentStats.value?.subjects[contentFilters.value.subject]?.types ?? FALLBACK_TYPES[contentFilters.value.subject]
})
const statsSubjectData = computed(() => contentStats.value?.subjects[statsSubject.value] ?? null)
const overviewTotals = computed(() => overview.value?.totals ?? null)
const trendPoints = computed(() => overview.value?.trends.points ?? [])

const trendChart = computed(() => {
  const width = 820
  const height = 280
  const pad = { left: 46, right: 22, top: 22, bottom: 38 }
  const plotWidth = width - pad.left - pad.right
  const plotHeight = height - pad.top - pad.bottom
  const points = trendPoints.value
  const values = points.flatMap((point) => [point.visits, point.prints, point.registrations])
  const maxValue = Math.max(4, ...values)
  const step = Math.max(1, Math.ceil(maxValue / 4))
  const niceMax = step * 4
  const xAt = (index: number) => {
    if (points.length <= 1) return pad.left + plotWidth / 2
    return pad.left + (index / (points.length - 1)) * plotWidth
  }
  const yAt = (value: number) => pad.top + (1 - value / niceMax) * plotHeight
  const grid = [0, 1, 2, 3, 4].map((index) => ({
    value: niceMax - step * index,
    y: pad.top + (plotHeight / 4) * index
  }))
  const labelEvery = points.length <= 7 ? 1 : points.length <= 30 ? 5 : 15
  const xLabels = points
    .map((point, index) => ({ index, label: point.label, x: xAt(index) }))
    .filter((item) => item.index % labelEvery === 0 || item.index === points.length - 1)
  const buildSeries = (key: 'visits' | 'prints' | 'registrations', label: string, color: string) => {
    const seriesPoints = points.map((point, index) => ({
      x: xAt(index),
      y: yAt(point[key]),
      value: point[key],
      label: point.label
    }))
    return {
      key,
      label,
      color,
      points: seriesPoints,
      polyline: seriesPoints.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' ')
    }
  }
  return {
    width,
    height,
    pad,
    grid,
    xLabels,
    series: [
      buildSeries('visits', '访问', '#2563eb'),
      buildSeries('prints', '打印', '#0f9d76'),
      buildSeries('registrations', '注册', '#d18a1f')
    ],
    hasData: values.some((value) => value > 0)
  }
})

const pieChart = computed(() => {
  const usage = overview.value?.subject_usage ?? []
  const total = usage.reduce((sum, item) => sum + item.count, 0)
  const radius = 62
  const circumference = 2 * Math.PI * radius
  let offset = 0
  const segments = usage.map((item) => {
    const length = total ? (item.count / total) * circumference : 0
    const segment = {
      ...item,
      color: SUBJECT_COLORS[item.subject] ?? '#94a3b8',
      dasharray: `${length.toFixed(2)} ${(circumference - length).toFixed(2)}`,
      dashoffset: (-offset).toFixed(2)
    }
    offset += length
    return segment
  })
  return { radius, circumference, segments, total }
})

const editFields = computed<EditField[]>(() => {
  const item = editItem.value
  if (!item) return []
  return [...typeFields(item.subject, item.content_type), ...COMMON_FIELDS]
})

const detailRows = computed(() => {
  const item = detailItem.value
  if (!item) return []
  const rows: Array<{ label: string; value: string; wide?: boolean }> = [
    { label: '年级', value: item.grade_label || '未分年级' },
    { label: '册次', value: item.semester || '—' },
    { label: '单元', value: item.unit_name || '—' },
    { label: '状态', value: statusLabel(item.status) },
    { label: '来源标注', value: item.rights_basis || '未标注' },
    { label: '来源说明', value: item.source_note || '—', wide: true }
  ]
  for (const [key, raw] of Object.entries(item.fields || {})) {
    if (key === 'semester' || key === 'unit_name') continue
    if (raw === null || raw === undefined || raw === '') continue
    let value: string
    if (Array.isArray(raw)) {
      value = raw.map((entry) => (typeof entry === 'object' ? JSON.stringify(entry) : String(entry))).join('，')
    } else if (typeof raw === 'object') {
      value = JSON.stringify(raw, null, 2)
    } else {
      value = String(raw)
    }
    rows.push({ label: FIELD_LABELS[key] || key, value, wide: value.length > 60 })
  }
  return rows
})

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
  overview.value = null
  contentStats.value = null
  contentList.value = null
  users.value = null
  detailDialog.value = false
  editDialog.value = false
  loginForm.value.password = ''
  activePage.value = 'overview'
  if (showNotice) ElMessage.success('已安全退出')
}

async function checkBackend(): Promise<void> {
  try {
    await apiRequest<{ status: string }>('/health')
    apiAvailable.value = true
  } catch {
    apiAvailable.value = false
  }
}

async function loadOverview(): Promise<void> {
  overviewBusy.value = true
  try {
    overview.value = await fetchOverview(trendDays.value)
    apiAvailable.value = true
  } catch (error) {
    showError(error)
  } finally {
    overviewBusy.value = false
  }
}

function changeTrendDays(days: TrendDays): void {
  if (trendDays.value === days) return
  trendDays.value = days
  void loadOverview()
}

async function loadContentStats(): Promise<void> {
  statsBusy.value = true
  try {
    const stats = await fetchContentStats()
    contentStats.value = stats
    const types = stats.subjects[contentFilters.value.subject]?.types ?? []
    if (types.length && !types.some((item) => item.code === contentFilters.value.content_type)) {
      contentFilters.value.content_type = types[0].code
    }
  } catch (error) {
    showError(error)
  } finally {
    statsBusy.value = false
  }
}

async function loadContentList(page = contentPage.value): Promise<void> {
  contentBusy.value = true
  try {
    const response = await fetchContentList({
      subject: contentFilters.value.subject,
      content_type: contentFilters.value.content_type,
      grade: contentFilters.value.grade,
      semester: contentFilters.value.semester,
      keyword: contentFilters.value.keyword,
      status: contentFilters.value.status,
      page,
      page_size: contentPageSize
    })
    contentList.value = response
    contentPage.value = response.page
  } catch (error) {
    showError(error)
  } finally {
    contentBusy.value = false
  }
}

function searchContent(): void {
  contentPage.value = 1
  void loadContentList(1)
}

function resetContentFilters(): void {
  contentFilters.value = {
    subject: 'math',
    content_type: 'word_problem',
    grade: 1,
    semester: '上册',
    keyword: '',
    status: 'all'
  }
  contentPage.value = 1
  void loadContentList(1)
}

function handleContentSubjectChange(): void {
  const types = currentTypes.value
  contentFilters.value.content_type = types[0]?.code ?? ''
  contentPage.value = 1
  void loadContentList(1)
}

function handleContentTypeChange(): void {
  contentPage.value = 1
  void loadContentList(1)
}

function handleContentPageChange(page: number): void {
  contentPage.value = page
  void loadContentList(page)
}

async function openDetail(item: ContentItem): Promise<void> {
  detailDialog.value = true
  detailBusy.value = true
  detailItem.value = null
  try {
    detailItem.value = await fetchContentDetail(item.subject, item.content_type, item.id)
  } catch (error) {
    detailDialog.value = false
    showError(error)
  } finally {
    detailBusy.value = false
  }
}

function editFromDetail(): void {
  const item = detailItem.value
  detailDialog.value = false
  if (item) void openEdit(item)
}

async function openEdit(item: ContentItem): Promise<void> {
  editBusy.value = true
  try {
    const detail = await fetchContentDetail(item.subject, item.content_type, item.id)
    editItem.value = detail
    const form: Record<string, unknown> = {}
    for (const field of [...typeFields(detail.subject, detail.content_type), ...COMMON_FIELDS]) {
      let value: unknown
      if (field.key === 'grade') value = detail.grade ?? ''
      else if (field.key === 'semester') value = detail.semester ?? ''
      else if (field.key === 'unit_name') value = detail.unit_name ?? ''
      else if (field.key === 'status') value = detail.status ?? 'draft'
      else if (field.key === 'rights_basis') value = detail.rights_basis ?? ''
      else if (field.key === 'source_note') value = detail.source_note ?? ''
      else value = (detail.fields as Record<string, unknown>)[field.key]
      if (field.key === 'knowledge_tags' || field.key === 'words_json') {
        value = Array.isArray(value) ? value.join('，') : (value ?? '')
      } else if (field.key === 'character_category') {
        value = value === 'category_1' ? '一类字' : value === 'category_2' ? '二类字' : (value ?? '')
      } else if (field.key === 'options_json') {
        value = value ? JSON.stringify(value, null, 2) : ''
      }
      if (value === null || value === undefined) value = ''
      form[field.key] = value
    }
    editForm.value = form
    editQuestionsText.value = detail.questions?.length
      ? JSON.stringify(
          detail.questions.map((question) => {
            const copy: Record<string, unknown> = { ...question }
            delete copy.id
            return copy
          }),
          null,
          2
        )
      : ''
    editDialog.value = true
  } catch (error) {
    showError(error)
  } finally {
    editBusy.value = false
  }
}

async function saveEdit(): Promise<void> {
  const item = editItem.value
  if (!item) return
  const fields: Record<string, unknown> = {}
  for (const field of editFields.value) {
    const raw = editForm.value[field.key]
    if (field.key === 'rights_basis' && (raw === null || raw === undefined || String(raw).trim() === '')) {
      // 未标注的资料保持未标注，不自动贴来源标签
      continue
    }
    if (field.type === 'number' || field.key === 'grade') {
      fields[field.key] = raw === '' || raw === null || raw === undefined ? null : Number(raw)
    } else if (field.key === 'character_category') {
      fields[field.key] = raw ? String(raw) : null
    } else {
      const text = raw === null || raw === undefined ? '' : String(raw)
      fields[field.key] = text.trim() === '' ? null : text
    }
  }
  const payload: { fields: Record<string, unknown>; questions?: unknown[] } = { fields }
  if (item.content_type === 'reading') {
    const text = editQuestionsText.value.trim()
    if (text) {
      try {
        const parsed: unknown = JSON.parse(text)
        if (!Array.isArray(parsed)) throw new Error('阅读题目必须为 JSON 数组')
        payload.questions = parsed
      } catch (error) {
        ElMessage.error(error instanceof Error ? error.message : '阅读题目 JSON 格式无效')
        return
      }
    } else {
      payload.questions = []
    }
  }
  editBusy.value = true
  try {
    await updateContent(item.subject, item.content_type, item.id, payload)
    editDialog.value = false
    ElMessage.success('资料已保存')
    await Promise.all([loadContentList(contentPage.value), loadContentStats()])
  } catch (error) {
    showError(error)
  } finally {
    editBusy.value = false
  }
}

async function removeContent(item: ContentItem): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `确定删除「${item.title}」吗？删除后小程序将不再展示该资料。`,
      '删除资料',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }
  try {
    await deleteContent(item.subject, item.content_type, item.id)
    ElMessage.success('资料已删除')
    if (contentList.value && contentList.value.items.length === 1 && contentPage.value > 1) {
      contentPage.value -= 1
    }
    await Promise.all([loadContentList(contentPage.value), loadContentStats()])
  } catch (error) {
    showError(error)
  }
}

async function loadUsers(page = userPage.value): Promise<void> {
  usersBusy.value = true
  try {
    const response = await fetchUsers({
      page,
      page_size: userPageSize,
      sort_by: userSort.value.sort_by,
      sort_order: userSort.value.sort_order,
      keyword: userKeyword.value
    })
    users.value = response
    userPage.value = response.page
  } catch (error) {
    showError(error)
  } finally {
    usersBusy.value = false
  }
}

function searchUsers(): void {
  userPage.value = 1
  void loadUsers(1)
}

function resetUsers(): void {
  userKeyword.value = ''
  userSort.value = { sort_by: 'created_at', sort_order: 'desc' }
  userPage.value = 1
  void loadUsers(1)
}

function handleUserSortChange(payload: { prop?: string; order?: string | null }): void {
  const propMap: Record<string, string> = {
    user_label: 'user',
    nickname: 'nickname',
    gender: 'gender',
    age: 'age',
    region: 'region',
    device_model: 'device_model',
    visit_count: 'visit_count',
    print_count: 'print_count',
    last_active_at: 'last_active_at',
    created_at: 'created_at'
  }
  if (!payload.prop || !payload.order) {
    userSort.value = { sort_by: 'created_at', sort_order: 'desc' }
  } else {
    userSort.value = {
      sort_by: propMap[payload.prop] ?? 'created_at',
      sort_order: payload.order === 'ascending' ? 'asc' : 'desc'
    }
  }
  userPage.value = 1
  void loadUsers(1)
}

function handleUserPageChange(page: number): void {
  userPage.value = page
  void loadUsers(page)
}

async function navigate(page: PageKey): Promise<void> {
  activePage.value = page
  if (page === 'overview') {
    await loadOverview()
  } else if (page === 'content') {
    await loadContentStats()
    await loadContentList(1)
  } else if (page === 'users') {
    await loadUsers(1)
  }
}

function handleMenuSelect(index: string): void {
  if (index === 'overview' || index === 'content' || index === 'users') {
    void navigate(index)
  }
}

function handleAccountCommand(command: string): void {
  if (command === 'logout') logout()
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
    activePage.value = 'overview'
    await Promise.all([loadOverview(), loadContentStats()])
    ElMessage.success('登录成功')
  } catch (error) {
    showError(error)
  } finally {
    loginBusy.value = false
  }
}

function statusLabel(status: string | null): string {
  const labels: Record<string, string> = {
    draft: '草稿',
    review: '待审核',
    published: '已发布',
    disabled: '已停用'
  }
  return status ? labels[status] ?? status : '—'
}

function statusTone(status: string | null): 'success' | 'warning' | 'danger' | 'info' {
  if (status === 'published') return 'success'
  if (status === 'review') return 'warning'
  if (status === 'disabled') return 'danger'
  return 'info'
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

function formatNumber(value: number | null | undefined): string {
  return typeof value === 'number' ? value.toLocaleString('zh-CN') : '—'
}

onMounted(() => {
  if (hasSession.value) {
    void checkBackend()
    void loadOverview()
    void loadContentStats()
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
            <small>数据与内容管理台</small>
          </div>
        </div>
        <div class="auth-story-body">
          <span class="story-pill"><i />数据洞察 · 内容治理</span>
          <h2>看清使用情况，<br>管好每一份学习资料。</h2>
          <p>口算由程序生成，其他资料由 AI 生成。管理台聚焦数据总览、内容库管理和用户管理，帮助管理员持续优化资料质量。</p>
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
              访问、打印、注册趋势与学科使用占比一目了然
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
              按学科、年级、册次和题型管理已生成资料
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
              查看匿名用户资料、访问次数与打印次数
            </li>
          </ul>
        </div>
        <div class="auth-story-foot">
          资料发布前请确认来源标注：用户提供 / 原创生成 / 网上搜索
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
              <small>数据与内容管理台</small>
            </div>
          </div>
          <h1>管理员登录</h1>
          <p class="auth-sub">
            登录后查看数据总览、管理内容库与用户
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
              登录管理台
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
          小学学习打印助手 · 内部管理入口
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
          <small>数据与内容管理台</small>
        </div>
      </div>
      <div class="sidebar-caption">
        管理空间
      </div>
      <el-menu
        :default-active="activePage"
        class="side-menu"
        @select="handleMenuSelect"
      >
        <el-menu-item index="overview">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M3 3v18h18" />
            <path d="m7 15 4-4 3 3 5-6" />
          </svg>
          <span>数据总览</span>
        </el-menu-item>
        <el-menu-item index="content">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z" />
            <path d="M8 7h8M8 11h6" />
          </svg>
          <span>内容库管理</span>
        </el-menu-item>
        <el-menu-item index="users">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
            <circle
              cx="9"
              cy="7"
              r="4"
            />
            <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
            <path d="M16 3.13a4 4 0 0 1 0 7.75" />
          </svg>
          <span>用户管理</span>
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
          内容说明
        </div>
        口算由程序生成，其他资料由 AI 生成；导入流程暂不启用。发布前请确认来源标注。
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
            <path d="M3 3v18h18" />
            <path d="m7 15 4-4 3 3 5-6" />
          </svg>
          <span>管理台</span>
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
        <!-- 数据总览 -->
        <template v-if="activePage === 'overview'">
          <div class="page-heading">
            <div class="page-title-group">
              <h1>数据总览</h1>
              <p>查看资料规模、用户使用与打印趋势，数据来自小程序真实访问与打印记录。</p>
            </div>
            <div class="heading-actions">
              <el-button
                :loading="overviewBusy"
                @click="loadOverview"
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
                刷新数据
              </el-button>
            </div>
          </div>

          <div class="overview-stats">
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">资料总数</span>
                <span class="stat-icon is-blue">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ formatNumber(overviewTotals?.content_count) }}<small>条</small>
              </div>
              <div class="stat-foot">
                其中已发布 {{ formatNumber(overviewTotals?.published_content_count) }} 条
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">注册用户</span>
                <span class="stat-icon is-green">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle
                    cx="9"
                    cy="7"
                    r="4"
                  /><path d="M22 21v-2a4 4 0 0 0-3-3.87" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ formatNumber(overviewTotals?.user_count) }}<small>人</small>
              </div>
              <div class="stat-foot">
                小程序匿名用户
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">累计打印</span>
                <span class="stat-icon is-amber">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M6 9V3h12v6" /><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" /><rect
                    x="6"
                    y="14"
                    width="12"
                    height="7"
                    rx="1"
                  /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ formatNumber(overviewTotals?.print_count) }}<small>次</small>
              </div>
              <div class="stat-foot">
                已完成打印任务
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">今日访问</span>
                <span class="stat-icon is-blue">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" /><circle
                    cx="12"
                    cy="12"
                    r="3"
                  /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ formatNumber(overviewTotals?.today_visits) }}<small>次</small>
              </div>
              <div class="stat-foot">
                按北京时间统计
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-top">
                <span class="stat-label">今日打印</span>
                <span class="stat-icon is-red">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  ><path d="M6 9V3h12v6" /><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" /><path d="M8 18h8" /></svg>
                </span>
              </div>
              <div class="stat-value">
                {{ formatNumber(overviewTotals?.today_prints) }}<small>次</small>
              </div>
              <div class="stat-foot">
                今日完成打印
              </div>
            </div>
          </div>

          <div class="overview-grid">
            <el-card
              class="content-card trend-card"
              shadow="never"
            >
              <div class="section-heading">
                <div>
                  <h2>使用趋势</h2>
                  <p>访问、打印与注册用户数按天统计。</p>
                </div>
                <div class="segmented">
                  <button
                    v-for="days in [7, 30, 90]"
                    :key="days"
                    type="button"
                    class="segmented-btn"
                    :class="{ active: trendDays === days }"
                    @click="changeTrendDays(days as TrendDays)"
                  >
                    {{ days }} 天
                  </button>
                </div>
              </div>
              <div
                v-loading="overviewBusy"
                class="trend-wrap"
              >
                <div class="trend-legend">
                  <span
                    v-for="series in trendChart.series"
                    :key="series.key"
                    class="legend-item"
                  >
                    <i :style="{ background: series.color }" />{{ series.label }}
                  </span>
                </div>
                <svg
                  class="trend-svg"
                  :viewBox="`0 0 ${trendChart.width} ${trendChart.height}`"
                  role="img"
                  aria-label="访问、打印与注册趋势折线图"
                >
                  <g class="trend-grid">
                    <template
                      v-for="line in trendChart.grid"
                      :key="line.value"
                    >
                      <line
                        :x1="trendChart.pad.left"
                        :x2="trendChart.width - trendChart.pad.right"
                        :y1="line.y"
                        :y2="line.y"
                      />
                      <text
                        :x="trendChart.pad.left - 8"
                        :y="line.y + 4"
                        text-anchor="end"
                      >{{ line.value }}</text>
                    </template>
                  </g>
                  <g class="trend-x">
                    <text
                      v-for="label in trendChart.xLabels"
                      :key="label.index"
                      :x="label.x"
                      :y="trendChart.height - 12"
                      text-anchor="middle"
                    >{{ label.label }}</text>
                  </g>
                  <g
                    v-for="series in trendChart.series"
                    :key="series.key"
                  >
                    <polyline
                      :points="series.polyline"
                      fill="none"
                      :stroke="series.color"
                      stroke-width="2.5"
                      stroke-linejoin="round"
                      stroke-linecap="round"
                    />
                    <circle
                      v-for="point in series.points"
                      :key="`${series.key}-${point.label}`"
                      :cx="point.x"
                      :cy="point.y"
                      r="3"
                      :fill="series.color"
                    >
                      <title>{{ series.label }} {{ point.label }}：{{ point.value }}</title>
                    </circle>
                  </g>
                </svg>
                <div
                  v-if="!trendChart.hasData && !overviewBusy"
                  class="chart-empty"
                >
                  暂无趋势数据，小程序产生访问或打印后会显示在这里。
                </div>
              </div>
            </el-card>

            <el-card
              class="content-card pie-card"
              shadow="never"
            >
              <div class="section-heading">
                <div>
                  <h2>学科使用占比</h2>
                  <p>按打印任务所属学科统计。</p>
                </div>
              </div>
              <div
                v-loading="overviewBusy"
                class="pie-wrap"
              >
                <div class="pie-chart-box">
                  <svg
                    viewBox="0 0 160 160"
                    class="pie-svg"
                    role="img"
                    aria-label="学科使用占比饼图"
                  >
                    <circle
                      cx="80"
                      cy="80"
                      :r="pieChart.radius"
                      fill="none"
                      stroke="#eef2f7"
                      stroke-width="22"
                    />
                    <circle
                      v-for="segment in pieChart.segments"
                      :key="segment.subject"
                      cx="80"
                      cy="80"
                      :r="pieChart.radius"
                      fill="none"
                      :stroke="segment.color"
                      stroke-width="22"
                      :stroke-dasharray="segment.dasharray"
                      :stroke-dashoffset="segment.dashoffset"
                      transform="rotate(-90 80 80)"
                    />
                  </svg>
                  <div class="pie-center">
                    <strong>{{ formatNumber(pieChart.total) }}</strong>
                    <small>打印次数</small>
                  </div>
                </div>
                <div class="pie-legend">
                  <template v-if="pieChart.total > 0">
                    <div
                      v-for="segment in pieChart.segments"
                      :key="segment.subject"
                      class="pie-legend-row"
                    >
                      <span class="pie-legend-name">
                        <i :style="{ background: segment.color }" />{{ segment.label }}
                      </span>
                      <span class="pie-legend-value">
                        <strong>{{ segment.count }}</strong>
                        <small>{{ segment.percent }}%</small>
                      </span>
                    </div>
                  </template>
                  <div
                    v-else
                    class="chart-empty"
                  >
                    暂无打印数据，小程序完成打印后会显示学科占比。
                  </div>
                </div>
              </div>
            </el-card>
          </div>

          <div class="notice-strip">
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
            <span><strong>说明</strong>：口算由程序生成，其他资料由 AI 生成，导入流程暂不启用。访问与打印数据由小程序匿名上报，不采集姓名、手机号等个人身份信息。</span>
          </div>
        </template>

        <!-- 内容库管理 -->
        <template v-else-if="activePage === 'content'">
          <div class="page-heading">
            <div class="page-title-group">
              <h1>内容库管理</h1>
              <p>按学科、年级、册次和题型查看、编辑或删除已生成资料。</p>
            </div>
            <div class="heading-actions">
              <el-button
                :loading="statsBusy || contentBusy"
                @click="loadContentStats(); loadContentList(contentPage)"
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
          </div>

          <el-card
            class="content-card stats-card"
            shadow="never"
          >
            <div class="section-heading">
              <div>
                <h2>资料数量统计</h2>
                <p>按学科、年级和题型汇总当前内容库。</p>
              </div>
              <div class="subject-tabs">
                <button
                  v-for="subject in subjectOptions"
                  :key="subject.value"
                  type="button"
                  class="subject-tab"
                  :class="{ active: statsSubject === subject.value }"
                  @click="statsSubject = subject.value"
                >
                  {{ subject.label }}
                  <small>{{ contentStats?.subjects[subject.value]?.total ?? 0 }}</small>
                </button>
              </div>
            </div>
            <div
              v-loading="statsBusy"
              class="matrix-wrap"
            >
              <table
                v-if="statsSubjectData"
                class="matrix-table"
              >
                <thead>
                  <tr>
                    <th>年级</th>
                    <th
                      v-for="type in statsSubjectData.types"
                      :key="type.code"
                    >
                      {{ type.label }}
                    </th>
                    <th>合计</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in statsSubjectData.rows"
                    :key="row.grade"
                  >
                    <td class="matrix-grade">
                      {{ row.grade_label }}
                    </td>
                    <td
                      v-for="type in statsSubjectData.types"
                      :key="type.code"
                    >
                      {{ row.counts[type.code] ?? 0 }}
                    </td>
                    <td class="matrix-total">
                      {{ row.total }}
                    </td>
                  </tr>
                </tbody>
                <tfoot>
                  <tr>
                    <td>合计</td>
                    <td
                      v-for="type in statsSubjectData.types"
                      :key="type.code"
                    >
                      {{ statsSubjectData.totals.counts[type.code] ?? 0 }}
                    </td>
                    <td>{{ statsSubjectData.totals.total }}</td>
                  </tr>
                </tfoot>
              </table>
              <div
                v-else
                class="chart-empty"
              >
                暂无统计数据。
              </div>
            </div>
          </el-card>

          <el-card
            class="content-card library-card"
            shadow="never"
          >
            <div class="section-heading">
              <div>
                <h2>资料列表</h2>
                <p>默认展示数学一年级上册应用题，每页 10 条。</p>
              </div>
              <span class="result-count">共 {{ contentList?.total ?? 0 }} 条</span>
            </div>

            <div class="filter-bar">
              <el-select
                v-model="contentFilters.subject"
                class="filter-select"
                @change="handleContentSubjectChange"
              >
                <el-option
                  v-for="item in subjectOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
              <el-select
                v-model="contentFilters.grade"
                class="filter-select is-narrow"
                @change="searchContent"
              >
                <el-option
                  v-for="item in gradeOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
              <el-select
                v-model="contentFilters.semester"
                class="filter-select is-narrow"
                @change="searchContent"
              >
                <el-option
                  v-for="item in semesterOptions"
                  :key="item"
                  :label="item"
                  :value="item"
                />
              </el-select>
              <el-select
                v-model="contentFilters.content_type"
                class="filter-select"
                @change="handleContentTypeChange"
              >
                <el-option
                  v-for="item in currentTypes"
                  :key="item.code"
                  :label="item.label"
                  :value="item.code"
                />
              </el-select>
              <el-select
                v-model="contentFilters.status"
                class="filter-select is-narrow"
                @change="searchContent"
              >
                <el-option
                  v-for="item in statusOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
              <el-input
                v-model="contentFilters.keyword"
                class="filter-keyword"
                clearable
                placeholder="搜索标题、题干或内容"
                @keyup.enter="searchContent"
              />
              <el-button
                type="primary"
                @click="searchContent"
              >
                查询
              </el-button>
              <el-button @click="resetContentFilters">
                重置
              </el-button>
            </div>

            <el-table
              v-loading="contentBusy"
              :data="contentList?.items ?? []"
              empty-text="当前筛选条件下暂无资料。"
            >
              <el-table-column
                label="资料"
                min-width="280"
              >
                <template #default="scope">
                  <div class="content-cell">
                    <strong>{{ scope.row.title || '未命名资料' }}</strong>
                    <small>{{ scope.row.summary || '—' }}</small>
                    <em>#{{ scope.row.id }} · {{ scope.row.subject_label }} / {{ scope.row.type_label }}</em>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                label="年级 / 册次"
                width="110"
              >
                <template #default="scope">
                  {{ scope.row.grade_label || '未分年级' }}
                  <span class="muted">· {{ scope.row.semester || '—' }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="题型"
                width="96"
              >
                <template #default="scope">
                  {{ scope.row.type_label }}
                </template>
              </el-table-column>
              <el-table-column
                label="状态"
                width="96"
              >
                <template #default="scope">
                  <span
                    class="status-badge"
                    :class="`is-${statusTone(scope.row.status)}`"
                  ><i />{{ statusLabel(scope.row.status) }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="来源标注"
                width="96"
              >
                <template #default="scope">
                  {{ scope.row.rights_basis || '未标注' }}
                </template>
              </el-table-column>
              <el-table-column
                label="更新时间"
                width="150"
              >
                <template #default="scope">
                  {{ formatDate(scope.row.updated_at || scope.row.created_at) }}
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                width="150"
                fixed="right"
                align="right"
              >
                <template #default="scope">
                  <el-button
                    link
                    type="primary"
                    class="table-link"
                    @click="openDetail(scope.row)"
                  >
                    查看
                  </el-button>
                  <el-button
                    link
                    type="primary"
                    class="table-link"
                    @click="openEdit(scope.row)"
                  >
                    编辑
                  </el-button>
                  <el-button
                    link
                    type="danger"
                    class="table-link"
                    @click="removeContent(scope.row)"
                  >
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>

            <div class="pager-row">
              <span class="pager-summary">
                第 {{ contentPage }} / {{ contentList?.pages || 1 }} 页 · 每页 {{ contentPageSize }} 条
              </span>
              <el-pagination
                background
                layout="prev, pager, next"
                :current-page="contentPage"
                :page-size="contentPageSize"
                :total="contentList?.total ?? 0"
                @current-change="handleContentPageChange"
              />
            </div>
          </el-card>
        </template>

        <!-- 用户管理 -->
        <template v-else>
          <div class="page-heading">
            <div class="page-title-group">
              <h1>用户管理</h1>
              <p>查看小程序匿名用户的基础资料、访问次数与打印次数，支持按字段排序。</p>
            </div>
            <div class="heading-actions">
              <el-button
                :loading="usersBusy"
                @click="loadUsers(userPage)"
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
          </div>

          <el-card
            class="content-card users-card"
            shadow="never"
          >
            <div class="section-heading">
              <div>
                <h2>用户列表</h2>
                <p>每页 10 位用户；点击表头可排序。</p>
              </div>
              <span class="result-count">共 {{ users?.total ?? 0 }} 位用户</span>
            </div>

            <div class="filter-bar">
              <el-input
                v-model="userKeyword"
                class="filter-keyword"
                clearable
                placeholder="搜索昵称、性别、地区、设备或用户编号"
                @keyup.enter="searchUsers"
              />
              <el-button
                type="primary"
                @click="searchUsers"
              >
                查询
              </el-button>
              <el-button @click="resetUsers">
                重置
              </el-button>
            </div>

            <el-table
              v-loading="usersBusy"
              :data="users?.items ?? []"
              empty-text="暂无用户数据，小程序访问后会自动记录。"
              @sort-change="handleUserSortChange"
            >
              <el-table-column
                prop="user_label"
                label="用户"
                min-width="130"
                sortable="custom"
              >
                <template #default="scope">
                  <div class="user-cell">
                    <strong>{{ scope.row.user_label }}</strong>
                    <small>#{{ scope.row.id }}</small>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                prop="gender"
                label="性别"
                width="70"
                sortable="custom"
              />
              <el-table-column
                prop="age"
                label="年龄"
                width="70"
                sortable="custom"
              >
                <template #default="scope">
                  {{ scope.row.age ?? '—' }}
                </template>
              </el-table-column>
              <el-table-column
                prop="region"
                label="地区"
                min-width="110"
                sortable="custom"
              />
              <el-table-column
                prop="device_model"
                label="设备型号"
                min-width="140"
                sortable="custom"
              />
              <el-table-column
                prop="visit_count"
                label="访问次数"
                width="90"
                align="right"
                sortable="custom"
              >
                <template #default="scope">
                  <strong class="number-cell">{{ scope.row.visit_count }}</strong>
                </template>
              </el-table-column>
              <el-table-column
                prop="print_count"
                label="打印次数"
                width="90"
                align="right"
                sortable="custom"
              >
                <template #default="scope">
                  <strong class="number-cell">{{ scope.row.print_count }}</strong>
                </template>
              </el-table-column>
              <el-table-column
                prop="last_active_at"
                label="最近活跃"
                width="150"
                sortable="custom"
              >
                <template #default="scope">
                  {{ formatDate(scope.row.last_active_at) }}
                </template>
              </el-table-column>
              <el-table-column
                prop="created_at"
                label="注册时间"
                width="150"
                sortable="custom"
              >
                <template #default="scope">
                  {{ formatDate(scope.row.created_at) }}
                </template>
              </el-table-column>
            </el-table>

            <div class="pager-row">
              <span class="pager-summary">
                第 {{ userPage }} / {{ users?.pages || 1 }} 页 · 每页 {{ userPageSize }} 位
              </span>
              <el-pagination
                background
                layout="prev, pager, next"
                :current-page="userPage"
                :page-size="userPageSize"
                :total="users?.total ?? 0"
                @current-change="handleUserPageChange"
              />
            </div>
          </el-card>
        </template>
      </el-main>
    </el-container>
  </el-container>

  <!-- 资料详情 -->
  <el-dialog
    v-model="detailDialog"
    title="资料详情"
    width="820px"
    destroy-on-close
  >
    <div
      v-loading="detailBusy"
      class="dialog-body"
    >
      <template v-if="detailItem">
        <div class="detail-head">
          <div>
            <h3>{{ detailItem.title || '未命名资料' }}</h3>
            <p>
              {{ detailItem.subject_label }} / {{ detailItem.type_label }} · {{ detailItem.grade_label }}
              <span v-if="detailItem.semester"> · {{ detailItem.semester }}</span>
              <span v-if="detailItem.unit_name"> · {{ detailItem.unit_name }}</span>
            </p>
          </div>
          <span
            class="status-badge"
            :class="`is-${statusTone(detailItem.status)}`"
          ><i />{{ statusLabel(detailItem.status) }}</span>
        </div>
        <div class="detail-grid">
          <div
            v-for="row in detailRows"
            :key="row.label"
            class="detail-row"
            :class="{ 'is-wide': row.wide }"
          >
            <span>{{ row.label }}</span>
            <strong>{{ row.value }}</strong>
          </div>
        </div>
        <div
          v-if="detailItem.questions?.length"
          class="detail-questions"
        >
          <h4>阅读题目（{{ detailItem.questions.length }} 道）</h4>
          <div
            v-for="question in detailItem.questions"
            :key="question.id ?? question.question_no"
            class="question-row"
          >
            <strong>{{ question.question_no }}. {{ question.question_text }}</strong>
            <small v-if="question.answer">答案：{{ question.answer }}</small>
            <small v-if="question.explanation">解析：{{ question.explanation }}</small>
          </div>
        </div>
      </template>
      <div
        v-else-if="!detailBusy"
        class="chart-empty"
      >
        暂无详情。
      </div>
    </div>
    <template #footer>
      <el-button @click="detailDialog = false">
        关闭
      </el-button>
      <el-button
        v-if="detailItem"
        type="primary"
        @click="editFromDetail"
      >
        编辑资料
      </el-button>
    </template>
  </el-dialog>

  <!-- 编辑资料 -->
  <el-dialog
    v-model="editDialog"
    title="编辑资料"
    width="820px"
    destroy-on-close
  >
    <div
      v-loading="editBusy"
      class="dialog-body"
    >
      <template v-if="editItem">
        <div class="edit-meta">
          <span>{{ editItem.subject_label }} / {{ editItem.type_label }}</span>
          <span>#{{ editItem.id }}</span>
        </div>
        <el-form
          label-position="top"
          class="edit-form"
        >
          <div class="edit-grid">
            <el-form-item
              v-for="field in editFields"
              :key="field.key"
              :label="field.label"
              :class="{ 'is-wide': field.wide || field.type === 'textarea' }"
            >
              <el-select
                v-if="field.type === 'select'"
                v-model="editForm[field.key]"
                class="full-width"
              >
                <el-option
                  v-for="option in field.options ?? []"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </el-select>
              <el-input
                v-else-if="field.type === 'textarea'"
                v-model="editForm[field.key]"
                type="textarea"
                :rows="field.key === 'body' || field.key === 'content' ? 5 : 3"
                :placeholder="field.placeholder"
              />
              <el-input
                v-else-if="field.type === 'number'"
                v-model="editForm[field.key]"
                type="number"
                :placeholder="field.placeholder"
              />
              <el-input
                v-else
                v-model="editForm[field.key]"
                :placeholder="field.placeholder"
              />
            </el-form-item>
          </div>
          <el-form-item
            v-if="editItem.content_type === 'reading'"
            label="阅读题目（JSON 数组）"
            class="is-wide"
          >
            <el-input
              v-model="editQuestionsText"
              type="textarea"
              :rows="8"
              :placeholder="READING_QUESTIONS_PLACEHOLDER"
            />
          </el-form-item>
        </el-form>
      </template>
    </div>
    <template #footer>
      <el-button @click="editDialog = false">
        取消
      </el-button>
      <el-button
        type="primary"
        :loading="editBusy"
        @click="saveEdit"
      >
        保存修改
      </el-button>
    </template>
  </el-dialog>
</template>
