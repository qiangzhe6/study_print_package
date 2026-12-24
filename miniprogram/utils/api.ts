import { getClientId } from './client'

// 本地联调用电脑的局域网 IPv4，保证开发者工具模拟器和同一 Wi-Fi 下的真机都能访问。
// 电脑 IP 变化时请同步修改；正式环境必须使用已备案的 HTTPS 域名。
export const API_BASE_URL = 'http://192.168.3.29:8000'
// export const API_BASE_URL = 'http://117.78.3.165:8000'
type ApiResponse<T> = {
  data: T
  statusCode: number
}

export function request<T>(path: string, method: 'GET' | 'POST' = 'GET', data?: unknown): Promise<T> {
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${API_BASE_URL}${path}`,
      method,
      data,
      header: {
        'X-Client-Id': getClientId()
      },
      timeout: 30000,
      success: (response: ApiResponse<T>) => {
        if (response.statusCode >= 200 && response.statusCode < 300) {
          resolve(response.data)
          return
        }
        const body = response.data as { detail?: string; message?: string }
        reject(new Error(body?.detail || body?.message || `请求失败（${response.statusCode}）`))
      },
      fail: (error: { errMsg?: string }) => reject(new Error(`无法连接后端 ${API_BASE_URL}。${error.errMsg || '请检查服务和网络。'}`))
    })
  })
}
