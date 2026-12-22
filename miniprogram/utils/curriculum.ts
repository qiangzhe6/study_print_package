import { request } from './api'

export type SemesterCode = '' | '上册' | '下册'
export type UnitOption = { code: string; label: string }

export const SEMESTER_LABELS = ['全册', '上册', '下册']
export const SEMESTER_VALUES: SemesterCode[] = ['', '上册', '下册']

export function unitLabels(options: UnitOption[]): string[] {
  return options.length ? options.map((item) => item.label) : ['全部']
}

const CN_UNIT_NUMBERS = ['一', '二', '三', '四', '五', '六', '七', '八']

export function unitNumberOf(text: string): number {
  const source = String(text || '')
  const enMatch = source.match(/Unit\s*(\d+)/i)
  if (enMatch) return Number(enMatch[1])
  const cnIndex = CN_UNIT_NUMBERS.findIndex((ch) => source.indexOf(`第${ch}单元`) >= 0)
  if (cnIndex >= 0) return cnIndex + 1
  const numMatch = source.match(/第\s*(\d+)\s*单元/)
  if (numMatch) return Number(numMatch[1])
  return 0
}

export function resolveUnitIndex(options: UnitOption[], savedUnit: string): number {
  if (!options || options.length <= 1) return 0
  const saved = String(savedUnit || '').trim()
  if (saved) {
    const exact = options.findIndex((item) => item.code === saved || item.label === saved)
    if (exact > 0) return exact
    const savedNo = unitNumberOf(saved)
    if (savedNo > 0) {
      const byNo = options.findIndex((item) => unitNumberOf(`${item.label} ${item.code}`) === savedNo)
      if (byNo > 0) return byNo
    }
    const partial = options.findIndex((item) => item.code && (item.label.indexOf(saved) >= 0 || saved.indexOf(item.code) >= 0))
    if (partial > 0) return partial
  }
  // 默认选中第一单元（第一个真实单元，而非“全部”）
  return 1
}

export async function loadUnitOptions(subject: string, grade: number, semester: string): Promise<UnitOption[]> {
  const params = [`subject=${encodeURIComponent(subject)}`, `grade=${grade}`]
  if (semester) {
    params.push(`semester=${encodeURIComponent(semester)}`)
  }
  try {
    const result = await request<{ items: { unit_name: string; unit_no?: number | null }[] }>(
      `/api/v1/mini/curriculum/units?${params.join('&')}`
    )
    const seen: Record<string, boolean> = {}
    const options: UnitOption[] = [{ code: '', label: '全部' }]
    ;(result.items || []).forEach((item) => {
      const name = String(item.unit_name || '').trim()
      const unitNo = Number(item.unit_no || 0)
      if (!name || seen[name]) return
      seen[name] = true
      const hasNumber = /^第.+单元/.test(name) || /^Unit\s*\d+/i.test(name)
      const numbered = unitNo > 0 && !hasNumber ? `第${unitNo}单元 ${name}` : name
      options.push({ code: name, label: numbered })
    })
    return options
  } catch {
    return [{ code: '', label: '全部' }]
  }
}
