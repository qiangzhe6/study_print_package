import { API_BASE_URL } from './api'

export type PrintHistoryItem = {
  title: string
  subtitle: string
  gradeLabel: string
  time: string
}

const HISTORY_KEY = 'studyPrintHistory'

export function resolveDownloadUrl(downloadUrl: string): string {
  return downloadUrl.startsWith('http') ? downloadUrl : `${API_BASE_URL}${downloadUrl}`
}

export async function downloadPdfToTemp(downloadUrl: string, failureMessage = 'PDF 下载失败，请重试。'): Promise<string> {
  const url = resolveDownloadUrl(downloadUrl)
  const download = await new Promise<{ tempFilePath: string }>((resolve, reject) => {
    wx.downloadFile({
      url,
      success: (response) => {
        if (response.statusCode === 200 && response.tempFilePath) {
          resolve({ tempFilePath: response.tempFilePath })
        } else {
          reject(new Error(failureMessage))
        }
      },
      fail: () => reject(new Error('下载失败，请检查网络和服务状态。'))
    })
  })
  return download.tempFilePath
}

export async function openTempPdf(tempFilePath: string): Promise<void> {
  await new Promise<void>((resolve, reject) => {
    wx.openDocument({
      filePath: tempFilePath,
      fileType: 'pdf',
      showMenu: true,
      success: () => resolve(),
      fail: () => reject(new Error('无法打开 PDF 文件，请确认微信支持 PDF 预览。'))
    })
  })
}

export async function openPdfFromUrl(downloadUrl: string, failureMessage = 'PDF 下载失败，请重试。'): Promise<void> {
  const tempFilePath = await downloadPdfToTemp(downloadUrl, failureMessage)
  await openTempPdf(tempFilePath)
}

export function getPrintHistory(): PrintHistoryItem[] {
  try {
    const stored = wx.getStorageSync(HISTORY_KEY)
    return Array.isArray(stored) ? (stored as PrintHistoryItem[]) : []
  } catch {
    return []
  }
}

export function addPrintHistory(item: Omit<PrintHistoryItem, 'time'>): void {
  try {
    const now = new Date()
    const pad = (value: number) => String(value).padStart(2, '0')
    const time = `${now.getMonth() + 1}月${now.getDate()}日 ${pad(now.getHours())}:${pad(now.getMinutes())}`
    const next = [{ ...item, time }, ...getPrintHistory()].slice(0, 20)
    wx.setStorageSync(HISTORY_KEY, next)
  } catch {
    // 本地记录失败不影响打印流程
  }
}

export function clearPrintHistory(): void {
  try {
    wx.removeStorageSync(HISTORY_KEY)
  } catch {
    // 忽略清理失败
  }
}
