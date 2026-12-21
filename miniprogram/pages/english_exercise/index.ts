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

type Exercise = {
  id?: number
  exercise_type: string
  prompt: string
  answer: string
  explanation: string | null
  difficulty: string | null
  difficulty_label?: string
  semester?: string | null
  unit_name?: string | null
  source_note?: string | null
  rights_basis?: string | null
  source_label?: string
}

type SelectionResponse = {
  count: number
  requested_count: number
  exercise_types: string[]
  items: Exercise[]
}

const DEFAULT_COUNT = 4
const MAX_COUNT = 10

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
    count: DEFAULT_COUNT,
    maxCount: MAX_COUNT,
    exercises: [] as Exercise[],
    typeCount: 0,
    exercisedCount: 0,
    includeAnswerSheet: true,
    loading: false,
    exporting: false,
    emptyResult: false
  },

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
    this.refreshUnits().then(() => this.loadSelection())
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

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    const grade = gradeIndex + 1
    const gradeLabel = this.data.gradeOptions[gradeIndex]
    this.setData({ gradeIndex, grade, gradeLabel })
    rememberGrade(grade, gradeLabel)
    this.refreshUnits().then(() => this.loadSelection())
  },

  onSemesterChange(event: { detail: { value: string } }) {
    const semesterIndex = Number(event.detail.value)
    const semester = SEMESTER_VALUES[semesterIndex] || ''
    this.setData({ semesterIndex, semester })
    if (semester) rememberSemester(semester)
    this.refreshUnits().then(() => this.loadSelection())
  },

  onUnitChange(event: { detail: { value: string } }) {
    const unitIndex = Number(event.detail.value)
    const unitName = this.data.unitCodes[unitIndex] || ''
    this.setData({ unitIndex, unitName })
    if (unitName) rememberUnit(unitName)
    this.loadSelection()
  },

  changeCount(event: { currentTarget: { dataset: { delta: number | string } } }) {
    const delta = Number(event.currentTarget.dataset.delta)
    const count = Math.min(MAX_COUNT, Math.max(1, this.data.count + delta))
    if (count === this.data.count) return
    this.setData({ count })
    this.loadSelection()
  },

  onAnswerSheetChange(event: { detail: { value: boolean } }) {
    this.setData({ includeAnswerSheet: event.detail.value })
  },

  buildSelectionPayload(): Record<string, any> {
    const payload: Record<string, any> = {
      grade: this.data.grade,
      count: this.data.count
    }
    if (this.data.semester) payload.semester = this.data.semester
    if (this.data.unitName) payload.unit_name = this.data.unitName
    return payload
  },

  async loadSelection() {
    this.setData({ loading: true })
    try {
      const result = await request<SelectionResponse>(
        '/api/v1/mini/english/exercise-selection',
        'POST',
        this.buildSelectionPayload()
      )
      const exercises = (result.items || []).map((item) =>
        withSourceInfo({
          ...item,
          difficulty_label: formatDifficulty(item.difficulty)
        })
      )
      this.setData({
        exercises,
        typeCount: (result.exercise_types || []).length,
        exercisedCount: result.count || exercises.length,
        emptyResult: exercises.length === 0
      })
    } catch (error) {
      this.setData({ exercises: [], typeCount: 0, exercisedCount: 0, emptyResult: true })
      wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally {
      this.setData({ loading: false })
    }
  },

  async previewPractice() {
    if (!this.data.exercises.length) {
      await this.loadSelection()
    }
    if (!this.data.exercises.length) {
      wx.showToast({ title: '当前条件下暂无已发布英语练习', icon: 'none' })
      return
    }
    const payload: PreviewPayload = {
      kind: 'exercise',
      title: '句型与语法',
      paperTitle: `${this.data.gradeLabel} 英语句型与语法练习`,
      badge: `共 ${this.data.exercises.length} 题 · ${this.data.typeCount} 种题型 · ${this.data.includeAnswerSheet ? '附参考答案' : '不含答案'}`,
      gradeLabel: this.data.gradeLabel,
      includeAnswerSheet: this.data.includeAnswerSheet,
      items: this.data.exercises,
      printPath: '/api/v1/mini/english/prints',
      printData: {
        ...this.buildSelectionPayload(),
        include_answer_sheet: this.data.includeAnswerSheet
      }
    }
    openPreview(payload)
  },

  async createPdf() {
    if (!this.data.exercises.length) {
      wx.showToast({ title: '当前条件下暂无已发布英语练习', icon: 'none' })
      return
    }
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/mini/english/prints', 'POST', {
        ...this.buildSelectionPayload(),
        include_answer_sheet: this.data.includeAnswerSheet
      })
      const url = result.download_url.startsWith('http') ? result.download_url : `${API_BASE_URL}${result.download_url}`
      const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => wx.downloadFile({ url, success: response => response.statusCode === 200 && response.tempFilePath ? resolve({ tempFilePath: response.tempFilePath }) : reject(new Error('PDF 下载失败')), fail: () => reject(new Error('下载失败')) }))
      await new Promise<void>((resolve, reject) => wx.openDocument({ filePath: download.tempFilePath, fileType: 'pdf', showMenu: true, success: () => resolve(), fail: () => reject(new Error('无法打开 PDF')) }))
    } catch (error) {
      wx.showModal({ title: '生成失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally {
      this.setData({ exporting: false })
    }
  },

  goBack() {
    wx.navigateBack({ delta: 1 })
  }
})
