export type PreviewKind = 'math' | 'word' | 'chinese' | 'english' | 'reading' | 'writing' | 'exercise'

export type PreviewSection = {
  kind: PreviewKind
  title: string
  badge: string
  items: any[]
  printPath: string
  printData: Record<string, any>
}

export type PreviewPayload = {
  kind: PreviewKind
  title: string
  paperTitle: string
  badge: string
  gradeLabel: string
  includeAnswerSheet: boolean
  items: any[]
  printPath: string
  printData: Record<string, any>
  sections?: PreviewSection[]
  assembly?: boolean
}

const PREVIEW_KEY = 'studyPrintPreviewPayload'
const GRADE_KEY = 'studyPrintLastGrade'
const GRADE_LABEL_KEY = 'studyPrintLastGradeLabel'
const PROFILE_KEY = 'studyPrintProfile'
const GRADE_LABELS = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级']
const SEMESTER_VALUES = ['上册', '下册'] as const

export type ProfileSettings = {
  grade: number
  gradeLabel: string
  semester: string
  unitName: string
}

const DEFAULT_PROFILE: ProfileSettings = {
  grade: 1,
  gradeLabel: '一年级',
  semester: '上册',
  unitName: '第一单元'
}

export function getProfileSettings(): ProfileSettings {
  try {
    const stored = wx.getStorageSync(PROFILE_KEY)
    const raw = stored && typeof stored === 'object' ? stored : {}
    const grade = Math.min(6, Math.max(1, Number(raw.grade) || DEFAULT_PROFILE.grade))
    const gradeLabel = String(raw.gradeLabel || GRADE_LABELS[grade - 1])
    const semester = SEMESTER_VALUES.indexOf(raw.semester) >= 0 ? String(raw.semester) : DEFAULT_PROFILE.semester
    const unitName = String(raw.unitName || DEFAULT_PROFILE.unitName).trim() || DEFAULT_PROFILE.unitName
    return { grade, gradeLabel, semester, unitName }
  } catch {
    return { ...DEFAULT_PROFILE }
  }
}

export function saveProfileSettings(patch: Partial<ProfileSettings>): ProfileSettings {
  const current = getProfileSettings()
  const next: ProfileSettings = { ...current, ...patch }
  next.grade = Math.min(6, Math.max(1, Number(next.grade) || 1))
  next.gradeLabel = next.gradeLabel || GRADE_LABELS[next.grade - 1]
  if (SEMESTER_VALUES.indexOf(next.semester as any) < 0) next.semester = '上册'
  next.unitName = String(next.unitName || '第一单元').trim() || '第一单元'
  try {
    wx.setStorageSync(PROFILE_KEY, next)
    wx.setStorageSync(GRADE_KEY, next.grade)
    wx.setStorageSync(GRADE_LABEL_KEY, next.gradeLabel)
  } catch {
    // 偏好记录失败不影响练习
  }
  return next
}

export function setPreviewPayload(payload: PreviewPayload): void {
  try {
    const app = getApp() as any
    if (app && app.globalData) {
      app.globalData.previewPayload = payload
    }
  } catch {
    // 忽略全局数据写入失败，仍使用本地缓存
  }
  try {
    wx.setStorageSync(PREVIEW_KEY, payload)
  } catch {
    // 缓存仅作为刷新兜底
  }
}

export function getPreviewPayload(): PreviewPayload | null {
  try {
    const app = getApp() as any
    if (app && app.globalData && app.globalData.previewPayload) {
      return app.globalData.previewPayload as PreviewPayload
    }
  } catch {
    // 回退本地缓存
  }
  try {
    const stored = wx.getStorageSync(PREVIEW_KEY)
    return stored && typeof stored === 'object' ? (stored as PreviewPayload) : null
  } catch {
    return null
  }
}

export function openPreview(payload: PreviewPayload): void {
  setPreviewPayload(payload)
  wx.navigateTo({ url: '/pages/preview/index' })
}

export function rememberGrade(grade: number, gradeLabel: string): void {
  saveProfileSettings({ grade, gradeLabel })
}

export function getRememberedGrade(): { grade: number; gradeLabel: string } {
  const profile = getProfileSettings()
  return { grade: profile.grade, gradeLabel: profile.gradeLabel }
}

export function getRememberedGradeState(): { grade: number; gradeLabel: string; gradeIndex: number } {
  const { grade, gradeLabel } = getRememberedGrade()
  const safeGrade = Math.min(6, Math.max(1, grade))
  const gradeIndex = safeGrade - 1
  return {
    grade: safeGrade,
    gradeLabel: gradeLabel || GRADE_LABELS[gradeIndex],
    gradeIndex
  }
}

export function rememberSemester(semester: string): void {
  saveProfileSettings({ semester: semester === '下册' ? '下册' : '上册' })
}

export function rememberUnit(unitName: string): void {
  if (unitName) saveProfileSettings({ unitName })
}

export function semesterIndexOf(semester: string): number {
  return semester === '下册' ? 2 : 1
}

export function semesterValueAt(semesterIndex: number): string {
  return semesterIndex === 2 ? '下册' : '上册'
}

export function formatDifficulty(value?: string | null): string {
  if (!value) return '基础'
  const labels: Record<string, string> = {
    basic: '基础',
    intermediate: '提高',
    advanced: '拓展'
  }
  return labels[value] || value
}

export function formatSourceLabel(rightsBasis?: string | null): string {
  const text = String(rightsBasis || '').trim()
  if (!text) return ''
  if (text.indexOf('用户') >= 0) return '用户提供'
  if (text.indexOf('网上') >= 0 || text.indexOf('搜索') >= 0) return '网上搜索'
  if (text.indexOf('原创') >= 0 || text.indexOf('生成') >= 0) return '原创生成'
  return text
}

export function withSourceInfo<T extends { rights_basis?: string | null; source_note?: string | null }>(
  item: T
): T & { source_label: string } {
  return {
    ...item,
    source_label: formatSourceLabel(item.rights_basis)
  }
}
