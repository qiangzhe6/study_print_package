import { API_BASE_URL, request } from '../../utils/api'

type WritingTask = { id: number; genre: string; title_or_prompt: string; requirements: string | null; writing_lines: number | null }

Page({
  data: { grade: 3, gradeLabel: '三年级', gradeOptions: ['一年级','二年级','三年级','四年级','五年级','六年级'], gradeIndex: 2, tasks: [] as WritingTask[], loading: false, exporting: false },
  onLoad() { this.loadTasks() },
  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    this.setData({ gradeIndex, grade: gradeIndex + 1, gradeLabel: this.data.gradeOptions[gradeIndex] })
    this.loadTasks()
  },
  async loadTasks() {
    this.setData({ loading: true })
    try {
      const result = await request<{ items: WritingTask[] }>(`/api/v1/mini/content?subject=chinese&grade=${this.data.grade}&content_type=writing&limit=50`)
      this.setData({ tasks: result.items })
      if (!result.items.length) wx.showModal({ title: '暂无已发布作文任务', content: '请在管理后台导入、审核并发布作文任务。', showCancel: false })
    } catch (error) {
      wx.showModal({ title: '加载失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally { this.setData({ loading: false }) }
  },
  async createPdf(event: { currentTarget: { dataset: { id: number } } }) {
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/mini/writing/prints', 'POST', { grade: this.data.grade, task_id: Number(event.currentTarget.dataset.id) })
      const url = result.download_url.startsWith('http') ? result.download_url : `${API_BASE_URL}${result.download_url}`
      const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => wx.downloadFile({ url, success: response => response.statusCode === 200 && response.tempFilePath ? resolve({ tempFilePath: response.tempFilePath }) : reject(new Error('PDF 下载失败')), fail: () => reject(new Error('下载失败')) }))
      await new Promise<void>((resolve, reject) => wx.openDocument({ filePath: download.tempFilePath, fileType: 'pdf', showMenu: true, success: () => resolve(), fail: () => reject(new Error('无法打开 PDF')) }))
    } catch (error) {
      wx.showModal({ title: '生成失败', content: error instanceof Error ? error.message : '请稍后重试。', showCancel: false })
    } finally { this.setData({ exporting: false }) }
  },
  goBack() { wx.navigateBack({ delta: 1 }) }
})
