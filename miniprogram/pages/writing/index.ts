import { API_BASE_URL, request } from '../../utils/api'
import {
  getProfileSettings,
  getRememberedGradeState,
  openPreview,
  PreviewPayload,
  rememberGrade,
  rememberSemester,
  semesterIndexOf,
  withSourceInfo
} from '../../utils/preview'
import { SEMESTER_LABELS, SEMESTER_VALUES } from '../../utils/curriculum'

type WritingTask = {
  id: number
  genre: string
  title_or_prompt: string
  requirements: string | null
  writing_lines: number | null
  picture_prompt?: string | null
  subject_code?: string | null
  semester?: string | null
  unit_name?: string | null
  source_note?: string | null
  rights_basis?: string | null
  source_label?: string
}

const DEFAULT_COUNT = 2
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
    count: DEFAULT_COUNT,
    maxCount: MAX_COUNT,
    tasks: [] as WritingTask[],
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
    this.loadTasks()
  },

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    const grade = gradeIndex + 1
    const gradeLabel = this.data.gradeOptions[gradeIndex]
    this.setData({ gradeIndex, grade, gradeLabel })
    rememberGrade(grade, gradeLabel)
    this.loadTasks()
  },

  onSemesterChange(event: { detail: { value: string } }) {
    const semesterIndex = Number(event.detail.value)
    const semester = SEMESTER_VALUES[semesterIndex] || ''
    this.setData({ semesterIndex, semester })
    if (semester) rememberSemester(semester)
    this.loadTasks()
  },

  changeCount(event: { currentTarget: { dataset: { delta: number | string } } }) {
    const delta = Number(event.currentTarget.dataset.delta)
    const count = Math.min(MAX_COUNT, Math.max(1, this.data.count + delta))
    if (count === this.data.count) return
    this.setData({ count })
    this.loadTasks()
  },

  async loadTasks() {
    this.setData({ loading: true })
    try {
      const params = [`grade=${this.data.grade}`, 'subject=chinese', `limit=${this.data.count}`]
      if (this.data.semester) {
        params.push(`semester=${encodeURIComponent(this.data.semester)}`)
      }
      const result = await request<{ items: WritingTask[] }>(
        `/api/v1/mini/writing/tasks?${params.join('&')}`
      )
      const tasks = (result.items || []).map((item) =>
        withSourceInfo({
          ...item,
          subject_code: 'chinese'
        })
      )
      this.setData({ tasks, emptyResult: tasks.length === 0 })
    } catch (error) {
      this.setData({ tasks: [], emptyResult: true })
      wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally {
      this.setData({ loading: false })
    }
  },

  async previewPractice() {
    if (!this.data.tasks.length) {
      await this.loadTasks()
    }
    if (!this.data.tasks.length) {
      wx.showToast({ title: '当前条件下暂无已发布写作任务', icon: 'none' })
      return
    }
    const printData: Record<string, any> = {
      grade: this.data.grade,
      subject: 'chinese',
      count: this.data.count
    }
    if (this.data.semester) printData.semester = this.data.semester
    const payload: PreviewPayload = {
      kind: 'writing',
      title: '语文作文',
      paperTitle: `${this.data.gradeLabel} 语文作文练习`,
      badge: `语文作文 · 共 ${this.data.tasks.length} 题 · A4 方格稿纸`,
      gradeLabel: this.data.gradeLabel,
      includeAnswerSheet: false,
      items: this.data.tasks,
      printPath: '/api/v1/mini/writing/prints',
      printData
    }
    openPreview(payload)
  },

  async createPdf() {
    if (!this.data.tasks.length) {
      wx.showToast({ title: '当前条件下暂无已发布写作任务', icon: 'none' })
      return
    }
    this.setData({ exporting: true })
    try {
      const printData: Record<string, any> = {
        grade: this.data.grade,
        subject: 'chinese',
        count: this.data.count
      }
      if (this.data.semester) printData.semester = this.data.semester
      const result = await request<{ download_url: string }>('/api/v1/mini/writing/prints', 'POST', printData)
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
