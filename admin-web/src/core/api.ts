export type AdminProfile = {
  admin_id: number
  username: string
  display_name: string | null
  role_code: string
  permissions?: string[]
}

export type SubjectCode = 'math' | 'chinese' | 'english'

export type OverviewTotals = {
  content_count: number
  published_content_count: number
  user_count: number
  print_count: number
  today_visits: number
  today_prints: number
}

export type TrendPoint = {
  date: string
  label: string
  visits: number
  prints: number
  registrations: number
}

export type SubjectUsage = {
  subject: SubjectCode
  label: string
  count: number
  percent: number
}

export type AdminOverview = {
  totals: OverviewTotals
  trends: {
    days: number
    points: TrendPoint[]
  }
  subject_usage: SubjectUsage[]
  generated_at: string | null
}

export type ContentTypeOption = {
  code: string
  label: string
}

export type ContentStatsRow = {
  grade: number
  grade_label: string
  counts: Record<string, number>
  total: number
}

export type ContentStatsSubject = {
  subject: SubjectCode
  label: string
  types: ContentTypeOption[]
  rows: ContentStatsRow[]
  totals: {
    counts: Record<string, number>
    total: number
  }
  total: number
}

export type ContentStats = {
  total: number
  subjects: Record<SubjectCode, ContentStatsSubject>
  grades: Array<{ grade: number; label: string }>
  provenance: string[]
}

export type ContentItem = {
  id: number
  subject: SubjectCode
  subject_label: string
  content_type: string
  type_label: string
  title: string
  summary: string
  grade: number | null
  grade_label: string
  semester: string | null
  unit_name: string | null
  status: string | null
  source_note: string | null
  rights_basis: string | null
  created_at: string | null
  updated_at: string | null
  fields: Record<string, unknown>
}

export type ReadingQuestion = {
  id?: number
  question_no: number
  question_type: string
  question_text: string
  options_json: unknown
  answer: string | null
  explanation: string | null
  points: number | null
}

export type ContentDetail = ContentItem & {
  questions?: ReadingQuestion[]
}

export type ContentListResponse = {
  items: ContentItem[]
  total: number
  page: number
  page_size: number
  pages: number
  filters: {
    subject: SubjectCode
    content_type: string
    grade: number
    semester: string
  }
}

export type AdminUserItem = {
  id: number
  user_label: string
  nickname: string | null
  gender: string
  age: number | null
  region: string
  device_model: string
  visit_count: number
  print_count: number
  last_active_at: string | null
  created_at: string | null
}

export type AdminUserListResponse = {
  items: AdminUserItem[]
  total: number
  page: number
  page_size: number
  pages: number
  sort_by: string
  sort_order: 'asc' | 'desc'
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

export function fetchOverview(days: 7 | 30 | 90): Promise<AdminOverview> {
  return apiRequest<AdminOverview>(`/api/v1/admin/overview?days=${days}`)
}

export function fetchContentStats(): Promise<ContentStats> {
  return apiRequest<ContentStats>('/api/v1/admin/content/stats')
}

export function fetchContentList(params: {
  subject: SubjectCode
  content_type: string
  grade: number
  semester: string
  keyword?: string
  status?: string
  page: number
  page_size: number
}): Promise<ContentListResponse> {
  const query = new URLSearchParams()
  query.set('subject', params.subject)
  query.set('content_type', params.content_type)
  query.set('grade', String(params.grade))
  query.set('semester', params.semester)
  query.set('page', String(params.page))
  query.set('page_size', String(params.page_size))
  if (params.keyword?.trim()) query.set('keyword', params.keyword.trim())
  if (params.status && params.status !== 'all') query.set('status', params.status)
  return apiRequest<ContentListResponse>(`/api/v1/admin/content?${query.toString()}`)
}

export function fetchContentDetail(
  subject: SubjectCode,
  contentType: string,
  id: number
): Promise<ContentDetail> {
  return apiRequest<ContentDetail>(`/api/v1/admin/content/${subject}/${contentType}/${id}`)
}

export function updateContent(
  subject: SubjectCode,
  contentType: string,
  id: number,
  payload: { fields: Record<string, unknown>; questions?: unknown[] }
): Promise<ContentDetail> {
  return apiRequest<ContentDetail>(`/api/v1/admin/content/${subject}/${contentType}/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  })
}

export function deleteContent(
  subject: SubjectCode,
  contentType: string,
  id: number
): Promise<{ id: number; deleted: boolean; message: string }> {
  return apiRequest(`/api/v1/admin/content/${subject}/${contentType}/${id}`, {
    method: 'DELETE'
  })
}

export function fetchUsers(params: {
  page: number
  page_size: number
  sort_by: string
  sort_order: 'asc' | 'desc'
  keyword?: string
}): Promise<AdminUserListResponse> {
  const query = new URLSearchParams()
  query.set('page', String(params.page))
  query.set('page_size', String(params.page_size))
  query.set('sort_by', params.sort_by)
  query.set('sort_order', params.sort_order)
  if (params.keyword?.trim()) query.set('keyword', params.keyword.trim())
  return apiRequest<AdminUserListResponse>(`/api/v1/admin/users?${query.toString()}`)
}
