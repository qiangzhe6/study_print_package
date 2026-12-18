import { API_BASE_URL, request } from '../../utils/api'

type Passage = { id: number; passage_code: string; title: string; genre: string | null; difficulty: string | null }

Page({
  data: { grade: 3, gradeLabel: '三年级', gradeOptions: ['一年级','二年级','三年级','四年级','五年级','六年级'], gradeIndex: 2, passages: [] as Passage[], includeAnswerSheet: true, loading: false, exporting: false },
  onLoad() { this.loadPassages() },
  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    this.setData({ gradeIndex, grade: gradeIndex + 1, gradeLabel: this.data.gradeOptions[gradeIndex] })
    this.loadPassages()
  },
  onAnswerSheetChange(event: { detail: { value: boolean } }) { this.setData({ includeAnswerSheet: event.detail.value }) },
  async loadPassages() {
    this.setData({ loading: true })
    try {
      const result = await request<{ items: Passage[] }>(`/api/v1/mini/reading/passages?grade=${this.data.grade}`)
      this.setData({ passages: result.items })
      if (!result.items.length) wx.showModal({ title: '暂无已发布阅读文章', content: '请在管理后台导入、审核并发布阅读文章。', showCancel: false })
    } catch (error) {
      wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally { this.setData({ loading: false }) }
  },
  async createPdf(event: { currentTarget: { dataset: { id: number } } }) {
    const passageId = Number(event.currentTarget.dataset.id)
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/mini/reading/prints', 'POST', { grade: this.data.grade, passage_id: passageId, include_answer_sheet: this.data.includeAnswerSheet })
      const url = result.download_url.startsWith('http') ? result.download_url : `${API_BASE_URL}${result.download_url}`
      const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => wx.downloadFile({ url, success: response => response.statusCode === 200 && response.tempFilePath ? resolve({ tempFilePath: response.tempFilePath }) : reject(new Error('PDF 下载失败')), fail: () => reject(new Error('下载失败')) }))
      await new Promise<void>((resolve, reject) => wx.openDocument({ filePath: download.tempFilePath, fileType: 'pdf', showMenu: true, success: () => resolve(), fail: () => reject(new Error('无法打开 PDF')) }))
    } catch (error) {
      wx.showModal({ title: '生成失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally { this.setData({ exporting: false }) }
  },
  goBack() { wx.navigateBack({ delta: 1 }) }
})
