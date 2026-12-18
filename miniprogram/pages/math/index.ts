import { API_BASE_URL, request } from '../../utils/api'

type OperationCode = 'add' | 'subtract' | 'multiply' | 'divide'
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
  options_json: unknown | null
  knowledge_tags: string[]
}
type MathPageData = {
  grade: number
  gradeLabel: string
  gradeOptions: string[]
  gradeIndex: number
  countOptions: string[]
  countIndex: number
  questionCount: number
  operations: OperationOption[]
  selectedOperations: OperationCode[]
  questions: MathQuestion[]
  hasQuestions: boolean
  loading: boolean
  exporting: boolean
  includeAnswerSheet: boolean
  serviceStatus: string
  serviceAvailable: boolean
  wordTemplateOptions: string[]
  wordTemplateValues: string[]
  wordTemplateIndex: number
  wordTemplateMode: string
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
    grade: 3,
    gradeLabel: '三年级',
    gradeOptions: ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级'],
    gradeIndex: 2,
    countOptions: countOptions.map((count) => `${count} 道`),
    countIndex: 1,
    questionCount: 20,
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
    wordTemplateOptions: ['标准留白', '大留白', '试卷模式', '选择题'],
    wordTemplateValues: ['standard', 'blank', 'exam', 'choice'],
    wordTemplateIndex: 0,
    wordTemplateMode: 'standard',
    wordProblems: [],
    wordLoading: false,
    wordExporting: false
  } as MathPageData,

  onLoad() {
    this.checkBackend()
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

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    this.setData({ gradeIndex, grade: gradeIndex + 1, gradeLabel: this.data.gradeOptions[gradeIndex] })
  },

  onCountChange(event: { detail: { value: string } }) {
    const countIndex = Number(event.detail.value)
    this.setData({ countIndex, questionCount: countOptions[countIndex], questions: [], hasQuestions: false })
  },

  toggleOperation(event: { currentTarget: { dataset: { operation: OperationCode } } }) {
    const code = event.currentTarget.dataset.operation as OperationCode
    const selected = this.data.selectedOperations.includes(code)
      ? this.data.selectedOperations.filter((item) => item !== code)
      : [...this.data.selectedOperations, code]
    const operations = this.data.operations.map((item) => ({ ...item, selected: selected.includes(item.code) }))
    this.setData({ selectedOperations: selected, operations, questions: [], hasQuestions: false })
  },

  onWordTemplateChange(event: { detail: { value: string } }) {
    const wordTemplateIndex = Number(event.detail.value)
    this.setData({
      wordTemplateIndex,
      wordTemplateMode: this.data.wordTemplateValues[wordTemplateIndex]
    })
  },

  onAnswerSheetChange(event: { detail: { value: boolean } }) {
    this.setData({ includeAnswerSheet: event.detail.value })
  },

  async generateQuestions() {
    if (this.data.selectedOperations.length === 0) {
      wx.showToast({ title: '请至少选择一种运算', icon: 'none' })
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
          difficulty: 'basic',
          carry_borrow: 'mixed',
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

  async generateWordProblems() {
    this.setData({ wordLoading: true })
    try {
      const result = await request<{ items: WordProblem[]; total_available: number }>(
        '/api/v1/mini/math/word-problems/generate',
        'POST',
        { grade: this.data.grade, count: this.data.questionCount }
      )
      this.setData({ wordProblems: result.items })
      if (!result.items.length) {
        wx.showModal({ title: '暂无已发布应用题', content: '请在管理后台导入、审核并发布数学应用题。', showCancel: false })
      }
    } catch (error) {
      wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally {
      this.setData({ wordLoading: false })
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
        template_mode: this.data.wordTemplateMode,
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
        margin_mm: 12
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
