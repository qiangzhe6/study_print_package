import { API_BASE_URL, request } from '../../utils/api'
import {
  formatDifficulty,
  getProfileSettings,
  getRememberedGradeState,
  openPreview,
  PreviewPayload,
  rememberGrade,
  rememberSemester,
  rememberUnit,
  semesterIndexOf,
  withSourceInfo
} from '../../utils/preview'
import { loadUnitOptions, resolveUnitIndex, SEMESTER_LABELS, SEMESTER_VALUES, unitLabels } from '../../utils/curriculum'

type OperationCode = 'add' | 'subtract' | 'multiply' | 'divide'
type MathMode = 'oral' | 'word'
type MathQuestion = {
  number: number
  operation: OperationCode
  left: number
  right: number
  answer: number
  remainder: number
  expression: string
  answer_text: string
}
type OperationOption = { code: OperationCode; label: string; selected: boolean }
type WordProblem = {
  id: number
  stem: string
  answer: string
  explanation: string | null
  difficulty: string | null
  difficulty_label?: string
  options_json: unknown | null
  knowledge_tags: string[]
  question_type?: string | null
  content_type?: string | null
  semester?: string | null
  unit_name?: string | null
  source_note?: string | null
  rights_basis?: string | null
  source_label?: string
}
type DifficultyOption = { label: string; value: string }
type MathPageData = {
  mode: MathMode
  grade: number
  gradeLabel: string
  gradeOptions: string[]
  gradeIndex: number
  semesterLabels: string[]
  semesterIndex: number
  semester: string
  unitLabels: string[]
  unitCodes: string[]
  unitIndex: number
  unitName: string
  countOptions: string[]
  countIndex: number
  questionCount: number
  digitOptions: number[]
  leftDigits: number
  rightDigits: number
  operations: OperationOption[]
  selectedOperations: OperationCode[]
  questions: MathQuestion[]
  hasQuestions: boolean
  loading: boolean
  exporting: boolean
  includeAnswerSheet: boolean
  serviceStatus: string
  serviceAvailable: boolean
  layoutOptions: { code: string; label: string }[]
  layout: string
  addCarryLabels: string[]
  addCarryValues: string[]
  addCarryIndex: number
  subtractBorrowLabels: string[]
  subtractBorrowValues: string[]
  subtractBorrowIndex: number
  difficultyOptions: DifficultyOption[]
  wordDifficulty: string
  wordCount: number
  wordProblems: WordProblem[]
  wordLoading: boolean
  wordExporting: boolean
}

const operationLabels: Record<OperationCode, string> = {
  add: '加法',
  subtract: '减法',
  multiply: '乘法',
  divide: '除法'
}
const countOptions = [10, 20, 30, 40, 50]

Page({
  data: {
    mode: 'oral',
    grade: 1,
    gradeLabel: '一年级',
    gradeOptions: ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级'],
    gradeIndex: 0,
    semesterLabels: SEMESTER_LABELS,
    semesterIndex: 1,
    semester: '上册',
    unitLabels: ['全部'],
    unitCodes: [''],
    unitIndex: 0,
    unitName: '',
    countOptions: countOptions.map((count) => `${count} 道`),
    countIndex: 1,
    questionCount: 20,
    digitOptions: [1, 2, 3],
    leftDigits: 1,
    rightDigits: 1,
    operations: [
      { code: 'add', label: operationLabels.add, selected: true },
      { code: 'subtract', label: operationLabels.subtract, selected: true },
      { code: 'multiply', label: operationLabels.multiply, selected: false },
      { code: 'divide', label: operationLabels.divide, selected: false }
    ],
    selectedOperations: ['add', 'subtract'],
    questions: [],
    hasQuestions: false,
    loading: false,
    exporting: false,
    includeAnswerSheet: true,
    serviceStatus: '正在检查本地服务…',
    serviceAvailable: false,
    layoutOptions: [
      { code: 'normal', label: '普通排版' },
      { code: 'vertical', label: '预留竖式区' }
    ],
    layout: 'normal',
    addCarryLabels: ['不限', '不进位', '进位'],
    addCarryValues: ['unlimited', 'no_carry', 'carry'],
    addCarryIndex: 0,
    subtractBorrowLabels: ['不限', '不退位', '退位'],
    subtractBorrowValues: ['unlimited', 'no_borrow', 'borrow'],
    subtractBorrowIndex: 0,
    difficultyOptions: [
      { label: '全部', value: 'all' },
      { label: '基础', value: 'basic' },
      { label: '提高', value: 'intermediate' },
      { label: '拓展', value: 'advanced' }
    ],
    wordDifficulty: 'all',
    wordCount: 10,
    wordProblems: [],
    wordLoading: false,
    wordExporting: false
  } as MathPageData,

  onLoad() {
    const remembered = getRememberedGradeState()
    const profile = getProfileSettings()
    this.setData({
      grade: remembered.grade,
      gradeLabel: remembered.gradeLabel,
      gradeIndex: remembered.gradeIndex,
      semester: profile.semester,
      semesterIndex: semesterIndexOf(profile.semester)
    })
    this.refreshUnits()
    this.checkBackend()
  },

  async refreshUnits() {
    const options = await loadUnitOptions('math', this.data.grade, this.data.semester)
    const profile = getProfileSettings()
    const unitIndex = resolveUnitIndex(options, profile.unitName)
    this.setData({
      unitLabels: unitLabels(options),
      unitCodes: options.map((item) => item.code),
      unitIndex,
      unitName: options[unitIndex] ? options[unitIndex].code : ''
    })
  },

  async checkBackend() {
    this.setData({ serviceStatus: '正在检查本地服务…', serviceAvailable: false })
    try {
      await request<{ status: string }>('/health')
      this.setData({ serviceStatus: '本地服务已连接', serviceAvailable: true })
    } catch {
      this.setData({ serviceStatus: '服务未连接，请检查后端和网络', serviceAvailable: false })
    }
  },

  switchMode(event: { currentTarget: { dataset: { mode: MathMode } } }) {
    this.setData({ mode: event.currentTarget.dataset.mode })
  },

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    const grade = gradeIndex + 1
    const gradeLabel = this.data.gradeOptions[gradeIndex]
    this.setData({
      gradeIndex,
      grade,
      gradeLabel,
      questions: [],
      hasQuestions: false,
      wordProblems: []
    })
    rememberGrade(grade, gradeLabel)
    this.refreshUnits()
  },

  onSemesterChange(event: { detail: { value: string } }) {
    const semesterIndex = Number(event.detail.value)
    const semester = SEMESTER_VALUES[semesterIndex] || ''
    this.setData({ semesterIndex, semester, wordProblems: [] })
    if (semester) rememberSemester(semester)
    this.refreshUnits()
  },

  onUnitChange(event: { detail: { value: string } }) {
    const unitIndex = Number(event.detail.value)
    const unitName = this.data.unitCodes[unitIndex] || ''
    this.setData({ unitIndex, unitName, wordProblems: [] })
    if (unitName) {
      // 数学单元名不是“第N单元”样式，按序号写入偏好，方便语文/英语按单元序号复用
      const unitLabel = this.data.unitLabels[unitIndex] || ''
      const match = unitLabel.match(/第\s*(\d+)\s*单元/)
      rememberUnit(match ? `第${match[1]}单元` : unitName)
    }
  },

  selectLayout(event: { currentTarget: { dataset: { layout: string } } }) {
    const layout = event.currentTarget.dataset.layout || 'normal'
    if (layout === this.data.layout) return
    this.setData({ layout })
  },

  onAddCarryChange(event: { detail: { value: string } }) {
    this.setData({ addCarryIndex: Number(event.detail.value), questions: [], hasQuestions: false })
  },

  onSubtractBorrowChange(event: { detail: { value: string } }) {
    this.setData({ subtractBorrowIndex: Number(event.detail.value), questions: [], hasQuestions: false })
  },

  onCountChange(event: { detail: { value: string } }) {
    const countIndex = Number(event.detail.value)
    this.setData({ countIndex, questionCount: countOptions[countIndex], questions: [], hasQuestions: false })
  },

  changeCount(event: { currentTarget: { dataset: { delta: number | string } } }) {
    const delta = Number(event.currentTarget.dataset.delta)
    const questionCount = Math.min(50, Math.max(1, this.data.questionCount + delta))
    this.setData({
      questionCount,
      questions: [],
      hasQuestions: false,
      wordProblems: []
    })
  },

  changeWordCount(event: { currentTarget: { dataset: { delta: number | string } } }) {
    const delta = Number(event.currentTarget.dataset.delta)
    const wordCount = Math.min(50, Math.max(10, this.data.wordCount + delta))
    this.setData({ wordCount, wordProblems: [] })
  },

  selectLeftDigits(event: { currentTarget: { dataset: { digit: number | string } } }) {
    const leftDigits = Number(event.currentTarget.dataset.digit)
    if (leftDigits === this.data.leftDigits) return
    this.setData({ leftDigits, questions: [], hasQuestions: false })
  },

  selectRightDigits(event: { currentTarget: { dataset: { digit: number | string } } }) {
    const rightDigits = Number(event.currentTarget.dataset.digit)
    if (rightDigits === this.data.rightDigits) return
    this.setData({ rightDigits, questions: [], hasQuestions: false })
  },

  selectDifficulty(event: { currentTarget: { dataset: { difficulty: string } } }) {
    const wordDifficulty = event.currentTarget.dataset.difficulty
    this.setData({ wordDifficulty, wordProblems: [] })
  },

  toggleOperation(event: { currentTarget: { dataset: { operation: OperationCode } } }) {
    const code = event.currentTarget.dataset.operation as OperationCode
    const selected = this.data.selectedOperations.includes(code)
      ? this.data.selectedOperations.filter((item) => item !== code)
      : [...this.data.selectedOperations, code]
    const operations = this.data.operations.map((item) => ({ ...item, selected: selected.includes(item.code) }))
    this.setData({ selectedOperations: selected, operations, questions: [], hasQuestions: false })
  },

  onAnswerSheetChange(event: { detail: { value: boolean } }) {
    this.setData({ includeAnswerSheet: event.detail.value })
  },

  async generateQuestions() {
    if (this.data.selectedOperations.length === 0) {
      wx.showToast({ title: '请至少选择一种运算', icon: 'none' })
      return
    }
    const needsLeftAtLeastRight = this.data.selectedOperations.some(
      (operation) => operation === 'subtract' || operation === 'divide'
    )
    if (needsLeftAtLeastRight && this.data.leftDigits < this.data.rightDigits) {
      wx.showToast({ title: '减法、除法要求第一个数不少于第二个数', icon: 'none', duration: 2500 })
      return
    }
    this.setData({ loading: true })
    try {
      const result = await request<MathQuestion[] | { code: string; message: string }>(
        '/api/v1/math/generate',
        'POST',
        {
          grade: this.data.grade,
          operations: this.data.selectedOperations,
          count: this.data.questionCount,
          left_digits: this.data.leftDigits,
          right_digits: this.data.rightDigits,
          difficulty: 'basic',
          carry_borrow: 'mixed',
          add_carry: this.data.addCarryValues[this.data.addCarryIndex] || 'unlimited',
          subtract_borrow: this.data.subtractBorrowValues[this.data.subtractBorrowIndex] || 'unlimited',
          division_mode: 'integer_only',
          deduplicate: true
        }
      )
      if (!Array.isArray(result)) {
        throw new Error(result.message || '暂时无法按当前设置生成题目，请调整后重试。')
      }
      this.setData({ questions: result, hasQuestions: true })
      wx.showToast({ title: `已生成 ${result.length} 道题`, icon: 'success' })
    } catch (error) {
      wx.showModal({
        title: '生成失败',
        content: error instanceof Error ? error.message : '请检查本地服务是否已启动。',
        showCancel: false
      })
    } finally {
      this.setData({ loading: false })
    }
  },

  openOralPreview() {
    if (!this.data.questions.length) return
    const payload: PreviewPayload = {
      kind: 'math',
      title: '数学口算练习',
      paperTitle: `${this.data.gradeLabel} 数学口算练习`,
      badge: `口算 · 共 ${this.data.questions.length} 题`,
      gradeLabel: this.data.gradeLabel,
      includeAnswerSheet: this.data.includeAnswerSheet,
      items: this.data.questions,
      printPath: '/api/v1/prints',
      printData: {
        title: '数学口算练习',
        grade: this.data.gradeLabel,
        questions: this.data.questions.map(({ number, operation, left, right, answer, remainder }) => ({
          number,
          operation,
          left,
          right,
          answer,
          remainder
        })),
        include_name_date: true,
        include_answer_sheet: this.data.includeAnswerSheet,
        margin_mm: 12,
        layout: this.data.layout
      }
    }
    openPreview(payload)
  },

  async previewOral() {
    if (!this.data.questions.length) {
      await this.generateQuestions()
    }
    if (this.data.questions.length) {
      this.openOralPreview()
    }
  },

  async generateWordProblems() {
    this.setData({ wordLoading: true })
    try {
      const payload: Record<string, unknown> = {
        grade: this.data.grade,
        count: this.data.wordCount
      }
      if (this.data.wordDifficulty !== 'all') {
        payload.difficulty = this.data.wordDifficulty
      }
      if (this.data.semester) {
        payload.semester = this.data.semester
      }
      if (this.data.unitName) {
        payload.unit_name = this.data.unitName
      }
      const result = await request<{ items: WordProblem[]; total_available: number }>(
        '/api/v1/mini/math/word-problems/generate',
        'POST',
        payload
      )
      const items = result.items.map((item) =>
        withSourceInfo({
          ...item,
          difficulty_label: formatDifficulty(item.difficulty)
        })
      )
      this.setData({ wordProblems: items })
      if (!items.length) {
        wx.showModal({
          title: '当前筛选暂无可打印练习',
          content: '当前年级、册次、单元与难度条件下暂无已发布数学应用题，可切换条件后重试；平台不会用虚构题目填充。',
          showCancel: false
        })
      }
    } catch (error) {
      wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally {
      this.setData({ wordLoading: false })
    }
  },

  openWordPreview() {
    if (!this.data.wordProblems.length) return
    const payload: PreviewPayload = {
      kind: 'word',
      title: '数学应用题练习',
      paperTitle: `${this.data.gradeLabel} 数学应用题练习`,
      badge: `应用题 · 共 ${this.data.wordProblems.length} 题`,
      gradeLabel: this.data.gradeLabel,
      includeAnswerSheet: this.data.includeAnswerSheet,
      items: this.data.wordProblems,
      printPath: '/api/v1/mini/print-jobs',
      printData: {
        grade: this.data.grade,
        item_ids: this.data.wordProblems.map((item) => item.id),
        template_code: 'math_word_v11',
        template_mode: 'blank',
        include_answer_sheet: this.data.includeAnswerSheet
      }
    }
    openPreview(payload)
  },

  async previewWord() {
    await this.generateWordProblems()
    if (this.data.wordProblems.length) {
      this.openWordPreview()
    }
  },

  async createWordPdf() {
    if (!this.data.wordProblems.length) {
      wx.showToast({ title: '请先加载应用题', icon: 'none' })
      return
    }
    this.setData({ wordExporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/mini/print-jobs', 'POST', {
        grade: this.data.grade,
        item_ids: this.data.wordProblems.map((item) => item.id),
        template_code: 'math_word_v11',
        template_mode: 'blank',
        include_answer_sheet: this.data.includeAnswerSheet
      })
      const downloadUrl = result.download_url.startsWith('http') ? result.download_url : `${API_BASE_URL}${result.download_url}`
      const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => {
        wx.downloadFile({
          url: downloadUrl,
          success: (response) => response.statusCode === 200 && response.tempFilePath
            ? resolve({ tempFilePath: response.tempFilePath })
            : reject(new Error('应用题 PDF 下载失败，请重试。')),
          fail: () => reject(new Error('下载失败，请检查网络和服务状态。'))
        })
      })
      await new Promise<void>((resolve, reject) => {
        wx.openDocument({
          filePath: download.tempFilePath,
          fileType: 'pdf',
          showMenu: true,
          success: () => resolve(),
          fail: () => reject(new Error('无法打开 PDF 文件，请确认微信支持 PDF 预览。'))
        })
      })
    } catch (error) {
      wx.showModal({ title: '生成 PDF 失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally {
      this.setData({ wordExporting: false })
    }
  },

  async createPdf() {
    if (!this.data.questions.length) {
      wx.showToast({ title: '请先生成练习题', icon: 'none' })
      return
    }
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/prints', 'POST', {
        title: '数学口算练习',
        grade: this.data.gradeLabel,
        questions: this.data.questions.map(({ number, operation, left, right, answer, remainder }) => ({
          number, operation, left, right, answer, remainder
        })),
        include_name_date: true,
        include_answer_sheet: this.data.includeAnswerSheet,
        margin_mm: 12,
        layout: this.data.layout
      })
      const downloadUrl = result.download_url.startsWith('http')
        ? result.download_url
        : `${API_BASE_URL}${result.download_url}`
      const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => {
        wx.downloadFile({
          url: downloadUrl,
          success: (response) => {
            if (response.statusCode === 200 && response.tempFilePath) {
              resolve({ tempFilePath: response.tempFilePath })
            } else {
              reject(new Error('练习 PDF 下载失败，请重试。'))
            }
          },
          fail: () => reject(new Error('下载失败，请检查网络和服务状态。'))
        })
      })
      await new Promise<void>((resolve, reject) => {
        wx.openDocument({
          filePath: download.tempFilePath,
          fileType: 'pdf',
          showMenu: true,
          success: () => resolve(),
          fail: () => reject(new Error('无法打开 PDF 文件，请确认微信支持 PDF 预览。'))
        })
      })
    } catch (error) {
      wx.showModal({
        title: '生成 PDF 失败',
        content: error instanceof Error ? error.message : '请稍后重试。',
        showCancel: false
      })
    } finally {
      this.setData({ exporting: false })
    }
  }
})
