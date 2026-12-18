export type AdminProfile = {
  admin_id: number
  username: string
  display_name: string | null
  role_code: string
}

export type ImportRecord = {
  id: number
  row_no: number
  raw_payload: Record<string, unknown>
  normalized_payload: Record<string, unknown>
  validation_errors: Array<string | { field?: string; message?: string }>
  review_status: 'pending' | 'approved' | 'rejected' | 'published'
}

export type ImportJob = {
  id: number
  status: string
  total_rows: number
  valid_rows: number
  error_rows: number
  content_type: string
  subject: 'math' | 'chinese' | 'english' | null
  grade: number | null
  filename: string | null
  created_at: string | null
  records?: ImportRecord[]
}

export type ImportCreated = ImportJob & { records: ImportRecord[] }

type LoginResponse = AdminProfile & {
  access_token: string
  token_type: string
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const TOKEN_KEY = 'study-print-admin-token'
const PROFILE_KEY = 'study-print-admin-profile'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function getProfile(): AdminProfile | null {
  const value = sessionStorage.getItem(PROFILE_KEY)
  if (!value) return null
  try {
    return JSON.parse(value) as AdminProfile
  } catch {
    return null
  }
}

export function saveSession(response: LoginResponse): AdminProfile {
  const { access_token, ...profile } = response
  sessionStorage.setItem(TOKEN_KEY, access_token)
  sessionStorage.setItem(PROFILE_KEY, JSON.stringify(profile))
  return profile
}

export function clearSession(): void {
  sessionStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(PROFILE_KEY)
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(`无法连接后端服务（${API_BASE_URL}），请确认后端已启动。`, 0)
  }

  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const body = await response.json() as { detail?: string | Array<{ msg?: string }> }
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((item) => item.msg).filter(Boolean).join('；') || message
    } catch {
      // Keep the HTTP status message when the response is not JSON.
    }
    throw new ApiError(message, response.status)
  }

  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export async function login(username: string, password: string): Promise<AdminProfile> {
  const response = await apiRequest<LoginResponse>('/api/v1/admin/login', {
    method: 'POST',
    body: JSON.stringify({ username, password })
  })
  return saveSession(response)
}
