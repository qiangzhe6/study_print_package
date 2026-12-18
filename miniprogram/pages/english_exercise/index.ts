import { API_BASE_URL, request } from '../../utils/api'

type Exercise = { id: number; exercise_type: string; prompt: string; answer: string; explanation: string | null; difficulty: string | null }

Page({
  data: { grade: 3, gradeLabel: '三年级', gradeOptions: ['一年级','二年级','三年级','四年级','五年级','六年级'], gradeIndex: 2, exercises: [] as Exercise[], includeAnswerSheet: true, loading: false, exporting: false },
  onLoad() { this.loadExercises() },
  onGradeChange(event: { detail: { value: string } }) { const gradeIndex = Number(event.detail.value); this.setData({ gradeIndex, grade: gradeIndex + 1, gradeLabel: this.data.gradeOptions[gradeIndex] }); this.loadExercises() },
  onAnswerSheetChange(event: { detail: { value: boolean } }) { this.setData({ includeAnswerSheet: event.detail.value }) },
  async loadExercises() {
    this.setData({ loading: true })
    try {
      const result = await request<{ items: Exercise[] }>(`/api/v1/mini/english/exercises?grade=${this.data.grade}`)
      this.setData({ exercises: result.items })
      if (!result.items.length) wx.showModal({ title: '暂无已发布英语练习', content: '请在管理后台导入、审核并发布英语练习。', showCancel: false })
    } catch (error) { wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false }) } finally { this.setData({ loading: false }) }
  },
  async createPdf(event: { currentTarget: { dataset: { id: number } } }) {
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/mini/english/prints', 'POST', { grade: this.data.grade, item_ids: [Number(event.currentTarget.dataset.id)], include_answer_sheet: this.data.includeAnswerSheet })
      const url = result.download_url.startsWith('http') ? result.download_url : `${API_BASE_URL}${result.download_url}`
      const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => wx.downloadFile({ url, success: response => response.statusCode === 200 && response.tempFilePath ? resolve({ tempFilePath: response.tempFilePath }) : reject(new Error('PDF 下载失败')), fail: () => reject(new Error('下载失败')) }))
      await new Promise<void>((resolve, reject) => wx.openDocument({ filePath: download.tempFilePath, fileType: 'pdf', showMenu: true, success: () => resolve(), fail: () => reject(new Error('无法打开 PDF')) }))
    } catch (error) { wx.showModal({ title: '生成失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false }) } finally { this.setData({ exporting: false }) }
  },
  goBack() { wx.navigateBack({ delta: 1 }) }
})
