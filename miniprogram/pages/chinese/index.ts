import { API_BASE_URL, request } from '../../utils/api'

type ChineseType = 'character' | 'word' | 'poem' | 'article' | 'dictation'
type ChineseItem = {
  id: number
  item_type: ChineseType
  title: string | null
  lesson_name: string | null
  content: string
  pinyin: string | null
  annotation: string | null
}
type GenerateResponse = {
  grade: number
  item_type: ChineseType
  requested_count: number
  total_available: number
  items: ChineseItem[]
}
type ChinesePageData = {
  grade: number
  gradeLabel: string
  gradeOptions: string[]
  gradeIndex: number
  types: { code: ChineseType; label: string }[]
  typeOptions: string[]
  typeIndex: number
  selectedType: ChineseType
  countOptions: string[]
  countValues: number[]
  countIndex: number
  questionCount: number
  items: ChineseItem[]
  hasItems: boolean
  emptyResult: boolean
  totalAvailable: number
  loading: boolean
  exporting: boolean
  includeAnswerSheet: boolean
  serviceStatus: string
  serviceAvailable: boolean
}

const countValues = [10, 20, 30, 40, 50]

Page({
  data: {
    grade: 3,
    gradeLabel: '三年级',
    gradeOptions: ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级'],
    gradeIndex: 2,
    types: [
      { code: 'character', label: '生字' },
      { code: 'word', label: '词语' },
      { code: 'dictation', label: '听写' },
      { code: 'poem', label: '古诗文' },
      { code: 'article', label: '课文' }
    ],
    typeOptions: ['生字', '词语', '听写', '古诗文', '课文'],
    typeIndex: 0,
    selectedType: 'character',
    countOptions: countValues.map((count) => `${count} 条`),
    countValues,
    countIndex: 1,
    questionCount: 20,
    items: [],
    hasItems: false,
    emptyResult: false,
    totalAvailable: 0,
    loading: false,
    exporting: false,
    includeAnswerSheet: true,
    serviceStatus: '正在检查本地服务…',
    serviceAvailable: false
  } as ChinesePageData,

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

  clearItems() {
    this.setData({ items: [], hasItems: false, emptyResult: false, totalAvailable: 0 })
  },

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    this.setData({ gradeIndex, grade: gradeIndex + 1, gradeLabel: this.data.gradeOptions[gradeIndex] })
    this.clearItems()
  },

  onTypeChange(event: { detail: { value: string } }) {
    const typeIndex = Number(event.detail.value)
    this.setData({ typeIndex, selectedType: this.data.types[typeIndex].code })
    this.clearItems()
  },

  onCountChange(event: { detail: { value: string } }) {
    const countIndex = Number(event.detail.value)
    this.setData({ countIndex, questionCount: this.data.countValues[countIndex] })
    this.clearItems()
  },

  onAnswerSheetChange(event: { detail: { value: boolean } }) {
    this.setData({ includeAnswerSheet: event.detail.value })
  },

  async generatePractice() {
    this.setData({ loading: true })
    try {
      const result = await request<GenerateResponse>('/api/v1/chinese/generate', 'POST', {
        grade: this.data.grade,
        item_type: this.data.selectedType,
        count: this.data.questionCount
      })
      this.setData({
        items: result.items,
        hasItems: result.items.length > 0,
        emptyResult: result.items.length === 0,
        totalAvailable: result.total_available
      })
      if (result.items.length) {
        wx.showToast({ title: `已选取 ${result.items.length} 条已发布资料`, icon: 'success' })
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

  async createPdf() {
    if (!this.data.items.length) {
      wx.showToast({ title: '请先加载已发布资料', icon: 'none' })
      return
    }
    this.setData({ exporting: true })
    try {
      const result = await request<{ download_url: string }>('/api/v1/chinese/prints', 'POST', {
        grade: this.data.grade,
        item_ids: this.data.items.map((item) => item.id),
        include_answer_sheet: this.data.includeAnswerSheet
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
              reject(new Error('语文练习 PDF 下载失败，请重试。'))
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

  openReading() {
    wx.navigateTo({ url: '/pages/reading/index' })
  },

  openWriting() {
    wx.navigateTo({ url: '/pages/writing/index' })
  },

  openMath() {
    wx.navigateTo({ url: '/pages/math/index' })
  },

  goBack() {
    wx.navigateBack({ delta: 1 })
  }
})
