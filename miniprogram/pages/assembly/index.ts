import { request } from '../../utils/api'
import { loadUnitOptions, resolveUnitIndex, SEMESTER_LABELS, SEMESTER_VALUES, unitLabels } from '../../utils/curriculum'
import {
  formatDifficulty,
  getProfileSettings,
  getRememberedGradeState,
  openPreview,
  PreviewKind,
  PreviewPayload,
  PreviewSection,
  rememberGrade,
  rememberSemester,
  rememberUnit,
  semesterIndexOf,
  withSourceInfo
} from '../../utils/preview'

type Subject = 'math' | 'chinese' | 'english'
type AssemblyRow = {
  code: string
  label: string
  desc: string
  glyph: string
  kind: PreviewKind
  count: number
}
type RowConfig = Omit<AssemblyRow, 'count'>

type MathQuestion = {
  number: number
  operation: string
  left: number
  right: number
  answer: number
  remainder: number
  expression: string
  answer_text: string
}
type WordProblem = {
  id: number
  stem: string
  answer: string
  explanation: string | null
  difficulty: string | null
  difficulty_label?: string
  options_json: unknown | null
  knowledge_tags: string[]
}
type ChineseItem = {
  id: number
  item_type: string
  title: string | null
  lesson_name: string | null
  content: string
  pinyin: string | null
  annotation: string | null
}
type EnglishItem = {
  id: number
  item_type: string
  english_text: string
  chinese_meaning: string | null
  phonetic: string | null
  part_of_speech: string | null
}
type ExerciseItem = {
  id: number
  exercise_type: string
  prompt: string
  answer: string
  explanation: string | null
  difficulty: string | null
  difficulty_label?: string
}

const SUBJECT_ROWS: Record<Subject, RowConfig[]> = {
  math: [
    { code: 'oral', label: '口算', desc: '加减乘除 · 按年级默认位数', glyph: '算', kind: 'math' },
    { code: 'word', label: '应用题', desc: '应用题与思维题 · 已发布资料', glyph: '用', kind: 'word' }
  ],
  chinese: [
    { code: 'character', label: '生字', desc: '生字默写 / 抄写', glyph: '字', kind: 'chinese' },
    { code: 'word', label: '词语', desc: '词语默写 / 抄写', glyph: '词', kind: 'chinese' },
    { code: 'dictation', label: '听写', desc: '听写练习', glyph: '听', kind: 'chinese' },
    { code: 'poem', label: '古诗文', desc: '古诗默写', glyph: '诗', kind: 'chinese' },
    { code: 'article', label: '课文', desc: '课文抄写', glyph: '文', kind: 'chinese' },
    { code: 'reading', label: '阅读理解', desc: '短文阅读 · 已发布文章', glyph: '读', kind: 'reading' },
    { code: 'writing', label: '作文', desc: '作文 / 看图写话 · 已发布任务', glyph: '写', kind: 'writing' }
  ],
  english: [
    { code: 'word', label: '单词', desc: '单词默写 / 抄写', glyph: 'A', kind: 'english' },
    { code: 'phrase', label: '短语', desc: '短语默写', glyph: 'P', kind: 'english' },
    { code: 'sentence', label: '句子', desc: '句子默写', glyph: 'S', kind: 'english' },
    { code: 'exercise', label: '语法句型', desc: '语法 · 句型（已发布练习）', glyph: '法', kind: 'exercise' },
    { code: 'reading', label: '阅读理解', desc: '英语短文阅读 · 已发布文章', glyph: 'R', kind: 'reading' },
    { code: 'writing', label: '作文', desc: '英语写作 / 书面表达 · 已发布任务', glyph: 'W', kind: 'writing' }
  ]
}

const SUBJECT_LABELS: Record<Subject, string> = {
  math: '数学',
  chinese: '语文',
  english: '英语'
}

Page({
  data: {
    grade: 1,
    gradeLabel: '一年级',
    gradeOptions: ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级'],
    gradeIndex: 0,
    semesterLabels: SEMESTER_LABELS,
    semesterIndex: 1,
    semester: '上册',
    unitLabels: ['全部'],
    unitCodes: [''],
    unitIndex: 0,
    unitName: '',
    subject: 'math' as Subject,
    subjectTabs: [
      { code: 'math', label: '数学' },
      { code: 'chinese', label: '语文' },
      { code: 'english', label: '英语' }
    ],
    rows: [] as AssemblyRow[],
    counts: {
      math: [20, 10],
      chinese: [20, 10, 0, 0, 0, 0, 0],
      english: [20, 10, 0, 0, 0, 0, 0]
    } as Record<Subject, number[]>,
    deduplicate: true,
    includeAnswerSheet: true,
    loading: false
  },

  onLoad() {
    const remembered = getRememberedGradeState()
    const profile = getProfileSettings()
    this.setData({
      grade: remembered.grade,
      gradeLabel: remembered.gradeLabel,
      gradeIndex: remembered.gradeIndex,
      semester: profile.semester,
      semesterIndex: semesterIndexOf(profile.semester),
      rows: this.buildRows(this.data.subject)
    })
    this.refreshUnits()
  },

  buildRows(subject: Subject): AssemblyRow[] {
    const counts = this.data.counts[subject] || []
    return SUBJECT_ROWS[subject].map((row, index) => ({
      ...row,
      count: counts[index] ?? 0
    }))
  },

  switchSubject(event: { currentTarget: { dataset: { code: Subject } } }) {
    const code = event.currentTarget.dataset.code
    if (!code || code === this.data.subject || !SUBJECT_ROWS[code]) return
    this.setData({ subject: code, rows: this.buildRows(code) })
    this.refreshUnits()
  },

  async refreshUnits() {
    const options = await loadUnitOptions(this.data.subject, this.data.grade, this.data.semester)
    const profile = getProfileSettings()
    const unitIndex = resolveUnitIndex(options, profile.unitName)
    this.setData({
      unitLabels: unitLabels(options),
      unitCodes: options.map((item) => item.code),
      unitIndex,
      unitName: options[unitIndex] ? options[unitIndex].code : ''
    })
  },

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    const grade = gradeIndex + 1
    const gradeLabel = this.data.gradeOptions[gradeIndex]
    this.setData({ gradeIndex, grade, gradeLabel })
    rememberGrade(grade, gradeLabel)
    this.refreshUnits()
  },

  onSemesterChange(event: { detail: { value: string } }) {
    const semesterIndex = Number(event.detail.value)
    const semester = SEMESTER_VALUES[semesterIndex] || ''
    this.setData({ semesterIndex, semester })
    if (semester) rememberSemester(semester)
    this.refreshUnits()
  },

  onUnitChange(event: { detail: { value: string } }) {
    const unitIndex = Number(event.detail.value)
    const unitName = this.data.unitCodes[unitIndex] || ''
    this.setData({ unitIndex, unitName })
    if (unitName) {
      const unitLabel = this.data.unitLabels[unitIndex] || ''
      const match = unitLabel.match(/第\s*(\d+)\s*单元/)
      rememberUnit(match ? `第${match[1]}单元` : unitName)
    }
  },

  changeCount(event: { currentTarget: { dataset: { index: number | string; delta: number | string } } }) {
    const index = Number(event.currentTarget.dataset.index)
    const delta = Number(event.currentTarget.dataset.delta)
    const row = this.data.rows[index]
    if (!row) return
    const count = Math.min(50, Math.max(0, row.count + delta))
    if (count === row.count) return
    const subject = this.data.subject
    const nextCounts = this.data.counts[subject].map((value, i) => (i === index ? count : value))
    const rows = this.data.rows.map((item, i) => (i === index ? { ...item, count } : item))
    this.setData({
      rows,
      counts: { ...this.data.counts, [subject]: nextCounts }
    })
  },

  toggleDeduplicate() {
    this.setData({ deduplicate: !this.data.deduplicate })
  },

  toggleAnswerSheet() {
    this.setData({ includeAnswerSheet: !this.data.includeAnswerSheet })
  },

  async startAssembly() {
    if (this.data.loading) return
    const selected = this.data.rows.filter((row) => row.count > 0)
    if (!selected.length) {
      wx.showToast({ title: '请至少为一种题型设置数量（1-50）', icon: 'none' })
      return
    }
    const subject = this.data.subject
    const grade = this.data.grade
    const gradeLabel = this.data.gradeLabel
    const includeAnswerSheet = this.data.includeAnswerSheet
    const scope: Record<string, string> = {}
    if (this.data.semester) {
      scope.semester = this.data.semester
    }
    if (this.data.unitName) {
      scope.unit_name = this.data.unitName
    }
    this.setData({ loading: true })
    try {
      const sections: PreviewSection[] = []
      const printSections: Record<string, any>[] = []
      const notes: string[] = []
      const unifiedPrintPath = '/api/v1/mini/assembly/prints'

      const fetchLibrary = async (kind: 'reading' | 'writing', subjectCode: 'chinese' | 'english', count: number) => {
        const params = [`grade=${grade}`, `subject=${subjectCode}`, `limit=${Math.min(50, Math.max(1, count))}`]
        if (scope.semester) {
          params.push(`semester=${encodeURIComponent(scope.semester)}`)
        }
        const path = kind === 'reading'
          ? `/api/v1/mini/reading/passages?${params.join('&')}`
          : `/api/v1/mini/writing/tasks?${params.join('&')}`
        const result = await request<{ items: any[] }>(path, 'GET')
        return (result.items || []).slice(0, count).map((item) => {
          const base = withSourceInfo({ ...item, subject_code: subjectCode })
          return kind === 'reading'
            ? { ...base, difficulty_label: formatDifficulty(item.difficulty) }
            : base
        })
      }

      const appendLibrarySection = async (row: AssemblyRow, subjectCode: 'chinese' | 'english') => {
        const isReading = row.code === 'reading'
        let picked: any[] = []
        try {
          picked = await fetchLibrary(isReading ? 'reading' : 'writing', subjectCode, row.count)
        } catch {
          picked = []
        }
        if (!picked.length) {
          notes.push(`${row.label}：当前年级与筛选条件暂无已发布${isReading ? '文章' : '写作任务'}`)
          return
        }
        if (picked.length < row.count) {
          notes.push(`${row.label}：当前条件仅找到 ${picked.length} ${isReading ? '篇' : '题'}，少于设置的 ${row.count} ${isReading ? '篇' : '题'}`)
        }
        sections.push({
          kind: isReading ? 'reading' : 'writing',
          title: row.label,
          badge: isReading ? `共 ${picked.length} 篇` : `共 ${picked.length} 题`,
          items: picked,
          printPath: unifiedPrintPath,
          printData: {}
        })
        printSections.push({
          type: row.code,
          title: row.label,
          item_ids: picked.map((item) => item.id)
        })
      }

      if (subject === 'math') {
        for (const row of selected) {
          if (row.code === 'oral') {
            const result = await request<MathQuestion[] | { code?: string; message?: string }>(
              '/api/v1/math/generate',
              'POST',
              {
                grade,
                operations: ['add', 'subtract', 'multiply', 'divide'],
                count: row.count,
                difficulty: 'basic',
                carry_borrow: 'mixed',
                division_mode: 'integer_only',
                deduplicate: this.data.deduplicate
              }
            )
            if (!Array.isArray(result)) {
              notes.push(`口算：${result.message || '当前条件无法生成题目'}`)
              continue
            }
            if (!result.length) {
              notes.push('口算：当前条件暂无可用题目')
              continue
            }
            if (result.length < row.count) {
              notes.push(`口算：仅生成 ${result.length} 题，少于设置的 ${row.count} 题`)
            }
            sections.push({
              kind: 'math',
              title: '口算',
              badge: `共 ${result.length} 题`,
              items: result,
              printPath: unifiedPrintPath,
              printData: { layout: 'normal' }
            })
            printSections.push({
              type: 'oral',
              title: '口算',
              items: result.map(({ operation, left, right, answer, remainder }) => ({
                operation, left, right, answer, remainder
              }))
            })
          } else if (row.code === 'word') {
            const result = await request<{ items: WordProblem[]; total_available: number }>(
              '/api/v1/mini/math/word-problems/generate',
              'POST',
              { grade, count: row.count, ...scope }
            )
            const items = result.items.map((item) => ({
              ...item,
              difficulty_label: formatDifficulty(item.difficulty)
            }))
            if (!items.length) {
              notes.push('应用题：当前年级与筛选条件暂无已发布资料')
              continue
            }
            if (items.length < row.count) {
              notes.push(`应用题：当前条件仅找到 ${items.length} 题，少于设置的 ${row.count} 题`)
            }
            sections.push({
              kind: 'word',
              title: '应用题',
              badge: `共 ${items.length} 题`,
              items,
              printPath: unifiedPrintPath,
              printData: {}
            })
            printSections.push({
              type: 'word',
              title: '应用题',
              item_ids: items.map((item) => item.id)
            })
          }
        }
      } else if (subject === 'chinese') {
        for (const row of selected) {
          if (row.code === 'reading' || row.code === 'writing') {
            await appendLibrarySection(row, 'chinese')
            continue
          }
          const result = await request<{ items: ChineseItem[]; total_available: number }>(
            '/api/v1/chinese/generate',
            'POST',
            { grade, item_type: row.code, count: row.count, ...scope }
          )
          if (!result.items.length) {
            notes.push(`${row.label}：当前年级与筛选条件暂无已发布资料`)
            continue
          }
          const picked = result.items.slice(0, row.count)
          if (picked.length < row.count) {
            notes.push(`${row.label}：当前条件仅找到 ${picked.length} 条，少于设置的 ${row.count} 条`)
          }
          sections.push({
            kind: 'chinese',
            title: row.label,
            badge: `共 ${picked.length} 条`,
            items: picked,
            printPath: unifiedPrintPath,
            printData: {}
          })
          printSections.push({
            type: row.code,
            title: row.label,
            item_ids: picked.map((item) => item.id)
          })
        }
      } else {
        for (const row of selected) {
          if (row.code === 'reading' || row.code === 'writing') {
            await appendLibrarySection(row, 'english')
            continue
          }
          if (row.code === 'exercise') {
            let items: ExerciseItem[] = []
            try {
              const result = await request<{ items: ExerciseItem[] }>(
                '/api/v1/mini/english/exercise-selection',
                'POST',
                { grade, count: row.count, ...scope }
              )
              items = (result.items || []).slice(0, row.count).map((item) => ({
                ...item,
                difficulty_label: formatDifficulty(item.difficulty)
              }))
            } catch {
              items = []
            }
            if (!items.length) {
              notes.push('语法句型：当前年级与筛选条件暂无已发布练习')
              continue
            }
            if (items.length < row.count) {
              notes.push(`语法句型：当前条件仅找到 ${items.length} 题，少于设置的 ${row.count} 题`)
            }
            sections.push({
              kind: 'exercise',
              title: '语法句型',
              badge: `共 ${items.length} 题`,
              items,
              printPath: unifiedPrintPath,
              printData: {}
            })
            printSections.push({
              type: 'exercise',
              title: '语法句型',
              item_ids: items.map((item) => item.id)
            })
          } else {
            const result = await request<{ items: EnglishItem[] }>(
              '/api/v1/english/generate',
              'POST',
              { grade, item_type: row.code, count: row.count, ...scope }
            )
            if (!result.items.length) {
              notes.push(`${row.label}：当前年级与筛选条件暂无已发布资料`)
              continue
            }
            const picked = result.items.slice(0, row.count)
            if (picked.length < row.count) {
              notes.push(`${row.label}：当前条件仅找到 ${picked.length} 条，少于设置的 ${row.count} 条`)
            }
            sections.push({
              kind: 'english',
              title: row.label,
              badge: `共 ${picked.length} 条`,
              items: picked,
              printPath: unifiedPrintPath,
              printData: {}
            })
            printSections.push({
              type: row.code,
              title: row.label,
              item_ids: picked.map((item) => item.id)
            })
          }
        }
      }

      if (!sections.length || !printSections.length) {
        wx.showModal({
          title: '暂无可组卷资料',
          content: notes.join('；') || '当前年级暂无已审核发布的资料，请切换年级或在管理后台发布资料后再试。',
          showCancel: false
        })
        return
      }

      const total = sections.reduce((sum, section) => sum + section.items.length, 0)
      const first = sections[0]
      const paperTitle = `${gradeLabel} ${SUBJECT_LABELS[subject]}智能组卷`
      const printData: Record<string, any> = {
        grade,
        grade_label: gradeLabel,
        subject,
        title: paperTitle,
        include_answer_sheet: includeAnswerSheet,
        sections: printSections
      }
      if (scope.semester) printData.semester = scope.semester
      if (scope.unit_name) printData.unit_name = scope.unit_name
      const payload: PreviewPayload = {
        kind: first.kind,
        title: '智能组卷',
        paperTitle,
        badge: `${SUBJECT_LABELS[subject]} · 共 ${total} 题 · 合并为一份试卷`,
        gradeLabel,
        includeAnswerSheet,
        items: sections.reduce<any[]>((all, section) => all.concat(section.items), []),
        printPath: unifiedPrintPath,
        printData,
        sections,
        assembly: true
      }
      if (notes.length) {
        wx.showToast({ title: notes[0], icon: 'none', duration: 2500 })
      }
      openPreview(payload)
    } catch (error) {
      wx.showModal({
        title: '组卷失败',
        content: error instanceof Error ? error.message : '请稍后重试。',
        showCancel: false
      })
    } finally {
      this.setData({ loading: false })
    }
  }
})
