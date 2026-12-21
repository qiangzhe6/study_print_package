import { API_BASE_URL, request } from '../../utils/api'
import {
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

type EnglishType = 'word' | 'phrase' | 'sentence'
type EnglishItem = {
  id: number
  item_type: EnglishType
  english_text: string
  chinese_meaning: string | null
  phonetic: string | null
  part_of_speech: string | null
  example_sentence?: string | null
  plural_form?: string | null
  past_form?: string | null
  semester?: string | null
  unit_name?: string | null
  source_note?: string | null
  rights_basis?: string | null
  source_label?: string
}
type GenerateResponse = {
  grade: number
  item_type: EnglishType
  requested_count: number
  total_available: number
  items: EnglishItem[]
}
type EnglishPageData = {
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
  types: { code: EnglishType; label: string }[]
  typeOptions: string[]
  typeIndex: number
  selectedType: EnglishType
  repetitions: number
  maxRepetitions: number
  items: EnglishItem[]
  hasItems: boolean
  emptyResult: boolean
  totalAvailable: number
  loading: boolean
  exporting: boolean
  includeAnswerSheet: boolean
  serviceStatus: string
  serviceAvailable: boolean
}

const REPETITION_DEFAULT = 2
const REPETITION_MAX = 10

Page({
  data: {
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
    types: [
      { code: 'word', label: '单词' },
      { code: 'phrase', label: '短语' },
      { code: 'sentence', label: '句子' }
    ],
    typeOptions: ['单词', '短语', '句子'],
    typeIndex: 0,
    selectedType: 'word',
    repetitions: REPETITION_DEFAULT,
    maxRepetitions: REPETITION_MAX,
    items: [],
    hasItems: false,
    emptyResult: false,
    totalAvailable: 0,
    loading: false,
    exporting: false,
    includeAnswerSheet: true,
    serviceStatus: '正在检查本地服务…',
    serviceAvailable: false
  } as EnglishPageData,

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
    this.checkBackend()
    this.refreshUnits()
  },

  async refreshUnits() {
    const options = await loadUnitOptions('english', this.data.grade, this.data.semester)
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

  clearItems() {
    this.setData({ items: [], hasItems: false, emptyResult: false, totalAvailable: 0 })
  },

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    const grade = gradeIndex + 1
    const gradeLabel = this.data.gradeOptions[gradeIndex]
    this.setData({ gradeIndex, grade, gradeLabel })
    rememberGrade(grade, gradeLabel)
    this.clearItems()
    this.refreshUnits()
  },

  onSemesterChange(event: { detail: { value: string } }) {
    const semesterIndex = Number(event.detail.value)
    const semester = SEMESTER_VALUES[semesterIndex] || ''
    this.setData({ semesterIndex, semester })
    if (semester) rememberSemester(semester)
    this.clearItems()
    this.refreshUnits()
  },

  onUnitChange(event: { detail: { value: string } }) {
    const unitIndex = Number(event.detail.value)
    const unitName = this.data.unitCodes[unitIndex] || ''
    this.setData({ unitIndex, unitName })
    if (unitName) rememberUnit(unitName)
    this.clearItems()
  },

  onTypeChange(event: { detail: { value: string } }) {
    const typeIndex = Number(event.detail.value)
    this.setData({ typeIndex, selectedType: this.data.types[typeIndex].code })
    this.clearItems()
  },

  selectTypeChip(event: { currentTarget: { dataset: { code: EnglishType } } }) {
    const code = event.currentTarget.dataset.code
    if (code === this.data.selectedType) return
    const typeIndex = this.data.types.findIndex((item) => item.code === code)
    if (typeIndex < 0) return
    this.setData({ typeIndex, selectedType: code })
    this.clearItems()
  },

  changeRepetitions(event: { currentTarget: { dataset: { delta: number | string } } }) {
    const delta = Number(event.currentTarget.dataset.delta)
    const repetitions = Math.min(REPETITION_MAX, Math.max(1, this.data.repetitions + delta))
    this.setData({ repetitions })
  },

  onAnswerSheetChange(event: { detail: { value: boolean } }) {
    this.setData({ includeAnswerSheet: event.detail.value })
  },

  async generatePractice() {
    this.setData({ loading: true })
    try {
      const payload: Record<string, any> = {
        grade: this.data.grade,
        item_type: this.data.selectedType,
        count: 50
      }
      if (this.data.semester) {
        payload.semester = this.data.semester
      }
      if (this.data.unitName) {
        payload.unit_name = this.data.unitName
      }
      const result = await request<GenerateResponse>('/api/v1/english/generate', 'POST', payload)
      const items = result.items.map((item) => withSourceInfo(item))
      this.setData({
        items,
        hasItems: items.length > 0,
        emptyResult: items.length === 0,
        totalAvailable: result.total_available
      })
      if (items.length) {
        wx.showToast({ title: `已读取 ${items.length} 条已发布资料`, icon: 'success' })
      }
    } catch (error) {
      wx.showModal({
        title: '加载失败',
        content: error instanceof Error ? error.message : '请检查本地服务是否已启动。',
        showCancel: false
      })
    } finally {
      this.setData({ loading: false })
    }
  },

  async previewPractice() {
    if (!this.data.items.length) {
      await this.generatePractice()
    }
    if (!this.data.items.length) return
    const typeLabel = this.data.typeOptions[this.data.typeIndex] || '英语练习'
    const payload: PreviewPayload = {
      kind: 'english',
      title: '英语练习',
      paperTitle: `${this.data.gradeLabel} 英语${typeLabel}练习`,
      badge: `${typeLabel} · 共 ${this.data.items.length} 条 · 每个书写 ${this.data.repetitions} 遍`,
      gradeLabel: this.data.gradeLabel,
      includeAnswerSheet: this.data.includeAnswerSheet,
      items: this.data.items,
      printPath: '/api/v1/english/prints',
      printData: {
        grade: this.data.grade,
        item_ids: this.data.items.map((item) => item.id),
        include_answer_sheet: this.data.includeAnswerSheet,
        repetitions: this.data.repetitions
      }
    }
    openPreview(payload)
  },

  async createPdf() {
    if (!this.data.items.length) {
      wx.showToast({ title: '请先加载已发布资料', icon: 'none' })
      return
    }
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/english/prints', 'POST', {
        grade: this.data.grade,
        item_ids: this.data.items.map((item) => item.id),
        include_answer_sheet: this.data.includeAnswerSheet,
        repetitions: this.data.repetitions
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
              reject(new Error('英语练习 PDF 下载失败，请重试。'))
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
  },

  openEnglishExercise() {
    wx.navigateTo({ url: '/pages/english_exercise/index' })
  },

  openReading() {
    wx.navigateTo({ url: '/pages/english_reading/index' })
  },

  openWriting() {
    wx.navigateTo({ url: '/pages/english_writing/index' })
  },

  openChinese() {
    wx.navigateTo({ url: '/pages/chinese/index' })
  },

  goBack() {
    wx.navigateBack({ delta: 1 })
  }
})
