import { request } from '../../utils/api'
import { navigateBackOrHome } from '../../utils/nav'
import { addPrintHistory, downloadPdfToTemp, openTempPdf } from '../../utils/print'
import { formatDifficulty, formatSourceLabel, getPreviewPayload, PreviewKind, PreviewPayload, PreviewSection } from '../../utils/preview'

type ViewItem = Record<string, any> & { _key: string }

type ViewSection = {
  _key: string
  kind: PreviewKind
  title: string
  badge: string
  itemCount: number
  items: ViewItem[]
  printPath: string
  printData: Record<string, any>
}

type PrintJob = {
  label: string
  itemCount: number
  printPath: string
  printData: Record<string, any>
}

type StyleTab = {
  code: string
  label: string
  fontLabel: string
}

type StyleConfig = {
  tabs: StyleTab[]
  defaultCode: string
  mode: 'math' | 'template' | 'fixed'
  note: string
  pilot: boolean
}

const CHINESE_TYPE_LABELS: Record<string, string> = {
  character: '生字',
  word: '词语',
  dictation: '听写',
  poem: '古诗文',
  article: '课文'
}

const ENGLISH_TYPE_LABELS: Record<string, string> = {
  word: '单词',
  phrase: '短语',
  sentence: '句子'
}

const CHINESE_CATEGORY_LABELS: Record<string, string> = {
  category_1: '一类字',
  category_2: '二类字',
  '一类字': '一类字',
  '二类字': '二类字'
}

const MATH_STYLE_TABS: StyleTab[] = [
  { code: 'standard', label: '标准版', fontLabel: '14号' },
  { code: 'brief', label: '简洁版', fontLabel: '12号' },
  { code: 'practice', label: '练习版', fontLabel: '13号' }
]

const TEMPLATE_MODE_BY_STYLE: Record<string, string> = {
  standard: 'standard',
  brief: 'exam',
  practice: 'blank'
}

const STYLE_BY_TEMPLATE_MODE: Record<string, string> = {
  standard: 'standard',
  exam: 'brief',
  blank: 'practice',
  choice: 'standard'
}

const TIANZIGE_TAB: StyleTab = { code: 'tianzige', label: '田字格', fontLabel: '田字格' }
const PINYIN_WORDS_TAB: StyleTab = { code: 'pinyin_words', label: '看拼音写词', fontLabel: '拼音田字格' }
const POEM_EXAM_TAB: StyleTab = { code: 'poem_exam', label: '试卷版', fontLabel: '试卷体' }
const ARTICLE_TAB: StyleTab = { code: 'article_sheet', label: '积累单', fontLabel: '积累单' }
const CHINESE_STANDARD_TAB: StyleTab = { code: 'standard', label: '通用版', fontLabel: '通用' }
const FOUR_LINE_TAB: StyleTab = { code: 'four_line', label: '四线三格', fontLabel: '四线三格' }
const ENGLISH_EXAM_TAB: StyleTab = { code: 'exam', label: '检测卷', fontLabel: '检测卷' }
const ENGLISH_STANDARD_TAB: StyleTab = { code: 'standard', label: '通用版', fontLabel: '通用' }

const MARGIN_OPTIONS = [
  { label: '默认', mm: 12, pickerLabel: '默认（12mm）' },
  { label: '窄', mm: 10, pickerLabel: '窄（10mm）' },
  { label: '宽', mm: 15, pickerLabel: '宽（15mm）' }
]

function buildStyleConfig(payload: PreviewPayload, sections: ViewSection[]): StyleConfig {
  const repeat = Math.max(1, Math.min(10, Number(payload.printData && payload.printData.repetitions) || 1))
  const repeatNote = repeat > 1 ? `当前设置为每个字词书写 ${repeat} 遍，预览与 PDF 均按此重复排版。` : ''

  if (payload.assembly) {
    return {
      tabs: [],
      defaultCode: 'standard',
      mode: 'fixed',
      note: '智能组卷会按照所选题型与数量合并为一份 A4 试卷：各题型使用对应版式并连续排版，不按题型单独分页；卷头与页码统一，答案统一附在卷后（如开启）。',
      pilot: true
    }
  }

  if (payload.kind === 'chinese') {
    const types = new Set<string>()
    sections.forEach((section) => {
      if (section.kind !== 'chinese') return
      section.items.forEach((item) => {
        if (item.item_type) types.add(String(item.item_type))
      })
    })
    const onlyCharacters = types.size > 0 && Array.from(types).every((type) => type === 'character')
    const onlyWords = types.size > 0 && Array.from(types).every((type) => type === 'word' || type === 'dictation')
    const onlyPoems = types.size > 0 && Array.from(types).every((type) => type === 'poem')
    const onlyArticles = types.size > 0 && Array.from(types).every((type) => type === 'article')
    const wordStudyOnly = types.size > 0 && Array.from(types).every((type) => type === 'character' || type === 'word' || type === 'dictation')
    if (onlyCharacters) {
      return {
        tabs: [TIANZIGE_TAB, PINYIN_WORDS_TAB, CHINESE_STANDARD_TAB],
        defaultCode: 'tianzige',
        mode: 'template',
        note: `切换版式会应用到语文 PDF：田字格字帖（大例字 + 拼音笔画组词）、看拼音写生字或通用练习。${repeatNote}`,
        pilot: true
      }
    }
    if (onlyWords) {
      return {
        tabs: [PINYIN_WORDS_TAB, TIANZIGE_TAB, CHINESE_STANDARD_TAB],
        defaultCode: 'pinyin_words',
        mode: 'template',
        note: `切换版式会应用到语文 PDF：看拼音写词语（拼音 + 田字格，答案另页）、田字格描红或通用练习。${repeatNote}`,
        pilot: true
      }
    }
    if (wordStudyOnly) {
      return {
        tabs: [TIANZIGE_TAB, PINYIN_WORDS_TAB, CHINESE_STANDARD_TAB],
        defaultCode: types.has('character') ? 'tianzige' : 'pinyin_words',
        mode: 'template',
        note: `切换版式会应用到语文 PDF：田字格字帖、看拼音写词语或通用练习。${repeatNote}`,
        pilot: true
      }
    }
    if (onlyPoems) {
      return {
        tabs: [POEM_EXAM_TAB, CHINESE_STANDARD_TAB],
        defaultCode: 'poem_exam',
        mode: 'template',
        note: '切换版式会应用到语文 PDF：古诗文试卷（默写、字词释义、译文）或通用练习。',
        pilot: true
      }
    }
    if (onlyArticles) {
      return {
        tabs: [ARTICLE_TAB, CHINESE_STANDARD_TAB],
        defaultCode: 'article_sheet',
        mode: 'template',
        note: '切换版式会应用到语文 PDF：课文积累与默写单或通用练习。',
        pilot: true
      }
    }
    return {
      tabs: [CHINESE_STANDARD_TAB],
      defaultCode: 'standard',
      mode: 'template',
      note: '混合题型将由服务端按通用语文版式排版。',
      pilot: true
    }
  }

    if (payload.kind === 'english') {
      return {
        tabs: [FOUR_LINE_TAB, ENGLISH_EXAM_TAB, ENGLISH_STANDARD_TAB],
        defaultCode: 'four_line',
        mode: 'template',
        note: `四线三格：单词含英文、中文释义、音标与三行书写格；短语和句子交替“看英文写中文 / 看中文写英文”。检测卷与通用版按旧版式输出。${repeatNote}`,
        pilot: true
      }
    }

  if (payload.kind === 'word' || sections.every((section) => section.kind === 'word')) {
    return {
      tabs: [],
      defaultCode: 'standard',
      mode: 'fixed',
      note: '应用题按“题目 + 空白作答区”版式生成 PDF，答案与解析可按需另附页。',
      pilot: true
    }
  }

  if (payload.kind === 'reading') {
    return {
      tabs: [],
      defaultCode: 'standard',
      mode: 'fixed',
      note: '阅读理解由服务端按试卷版式排版：短文、题目选项、答题线与参考答案另页。',
      pilot: false
    }
  }

  if (payload.kind === 'writing') {
    const isEnglish = sections.some((section) =>
      section.items.some((item) => String(item.subject_code || '').toLowerCase() === 'english')
    )
    return {
      tabs: [],
      defaultCode: 'standard',
      mode: 'fixed',
      note: isEnglish
        ? '英语写作由服务端生成四线三格书写纸，题目与要求排在每页页首。'
        : '语文作文由服务端生成方格稿纸，题目、要求与看图提示排在稿纸前。',
      pilot: false
    }
  }

  return {
    tabs: [],
    defaultCode: 'standard',
    mode: 'fixed',
    note: '当前资料由服务端固定模板排版。',
    pilot: false
  }
}

function buildViewSections(payload: PreviewPayload): ViewSection[] {
  const raw: PreviewSection[] = payload.sections && payload.sections.length
    ? payload.sections
    : [{
        kind: payload.kind,
        title: payload.title,
        badge: payload.badge,
        items: payload.items || [],
        printPath: payload.printPath,
        printData: payload.printData || {}
      }]

  return raw.map((section, sectionIndex) => {
    let sourceItems: any[] = section.items || []
    const repeat = Math.max(1, Math.min(10, Number(section.printData && section.printData.repetitions) || 1))
    if (repeat > 1 && section.kind === 'english') {
      const expanded: any[] = []
      sourceItems.forEach((item) => {
        for (let times = 0; times < repeat; times += 1) expanded.push(item)
      })
      sourceItems = expanded
    } else if (repeat > 1 && section.kind === 'chinese') {
      const expanded: any[] = []
      sourceItems.forEach((item) => {
        const repeatable = ['character', 'word', 'dictation'].indexOf(String(item && item.item_type)) >= 0
        const times = repeatable ? repeat : 1
        for (let count = 0; count < times; count += 1) expanded.push(item)
      })
      sourceItems = expanded
    }
    const items: ViewItem[] = sourceItems.map((rawItem: any, index: number) => {
      const base = rawItem && typeof rawItem === 'object' ? { ...rawItem } : {}
      const sourceLabel = base.source_label || formatSourceLabel(base.rights_basis)
      if (sourceLabel) base.source_label = sourceLabel
      switch (section.kind) {
        case 'math':
          return {
            ...base,
            _key: `q-${index}-${base.number ?? ''}`,
            display_expression: String(base.expression || '').replace(/\s*=\s*_+\s*$/, '')
          }
        case 'word':
          return {
            ...base,
            _key: `w-${index}-${base.id ?? ''}`,
            difficulty_label: base.difficulty_label || formatDifficulty(base.difficulty)
          }
        case 'chinese':
          return {
            ...base,
            _key: `c-${index}-${base.id ?? ''}`,
            display_title: base.title || base.lesson_name || CHINESE_TYPE_LABELS[base.item_type] || '语文',
            type_label: CHINESE_TYPE_LABELS[base.item_type] || '语文',
            character_category_label: CHINESE_CATEGORY_LABELS[base.character_category] || base.character_category || '',
            words_text: Array.isArray(base.words_json) ? base.words_json.join('、') : ''
          }
        case 'english':
          return {
            ...base,
            _key: `e-${index}-${base.id ?? ''}`,
            type_label: ENGLISH_TYPE_LABELS[base.item_type] || '英语'
          }
        case 'exercise':
          return {
            ...base,
            _key: `x-${index}-${base.id ?? ''}`,
            type_label: base.exercise_type || '英语练习',
            difficulty_label: base.difficulty_label || formatDifficulty(base.difficulty)
          }
        case 'reading':
          return {
            ...base,
            _key: `r-${index}-${base.id ?? ''}`,
            difficulty_label: base.difficulty_label || formatDifficulty(base.difficulty)
          }
        case 'writing':
          return { ...base, _key: `wr-${index}-${base.id ?? ''}` }
        default:
          return { ...base, _key: `i-${index}` }
      }
    })

    return {
      _key: `s-${sectionIndex}-${section.kind}`,
      kind: section.kind,
      title: section.title,
      badge: section.badge,
      itemCount: items.length,
      items,
      printPath: section.printPath,
      printData: section.printData || {}
    }
  })
}

Page({
  data: {
    payload: null as PreviewPayload | null,
    sections: [] as ViewSection[],
    styleTabs: [] as StyleTab[],
    styleMode: 'fixed' as 'math' | 'template' | 'fixed',
    styleCode: 'standard',
    styleTouched: false,
    styleFontLabel: '',
    styleNote: '',
    marginOptions: MARGIN_OPTIONS.map((item) => item.pickerLabel),
    marginIndex: 0,
    marginLabel: '默认',
    marginNote: '',
    printing: false
  },

  onLoad() {
    const payload = getPreviewPayload()
    if (!payload) {
      this.setData({ payload: null, sections: [] })
      return
    }

    const sections = buildViewSections(payload)
    const config = buildStyleConfig(payload, sections)
    const activeTab = config.tabs.find((tab) => tab.code === config.defaultCode) || config.tabs[0]
    const styleCode = activeTab ? activeTab.code : 'standard'

    this.setData({
      payload,
      sections,
      styleTabs: config.tabs,
      styleMode: config.mode,
      styleCode,
      styleTouched: false,
      styleFontLabel: activeTab ? activeTab.fontLabel : '',
      styleNote: config.note,
      marginLabel: MARGIN_OPTIONS[0].label,
      marginNote: this.buildMarginNote(sections)
    })
  },

  getFontLabel(styleCode: string): string {
    const tab = this.data.styleTabs.find((item) => item.code === styleCode)
    return tab ? tab.fontLabel : ''
  },

  buildMarginNote(sections: ViewSection[]): string {
    if (this.data.payload && this.data.payload.assembly) {
      return '智能组卷按 A4 统一版式合并为一份试卷，页边距由服务端模板固定。'
    }
    const hasMath = sections.some((section) => section.kind === 'math' && section.printPath === '/api/v1/prints')
    if (hasMath) return '页边距会应用到数学口算 PDF；其他题型由服务端模板固定。'
    return '当前资料的页边距由服务端 PDF 模板固定。'
  },

  selectStyle(event: { currentTarget: { dataset: { code: string } } }) {
    const styleCode = event.currentTarget.dataset.code
    if (!styleCode || styleCode === this.data.styleCode) return
    if (!this.data.styleTabs.some((item) => item.code === styleCode)) return
    this.setData({
      styleCode,
      styleTouched: true,
      styleFontLabel: this.getFontLabel(styleCode)
    })
  },

  pickMargin() {
    if (!this.data.payload) return
    if (this.data.payload.assembly) {
      wx.showToast({ title: '智能组卷页边距由服务端模板固定', icon: 'none', duration: 2200 })
      return
    }
    const sections = this.data.sections
    const hasMath = sections.some((section) => section.kind === 'math' && section.printPath === '/api/v1/prints')
    if (!hasMath) {
      wx.showToast({ title: '当前资料的页边距由服务端模板固定', icon: 'none', duration: 2200 })
      return
    }
    wx.showActionSheet({
      itemList: MARGIN_OPTIONS.map((item) => item.pickerLabel),
      success: (res) => {
        const option = MARGIN_OPTIONS[res.tapIndex]
        if (!option) return
        this.setData({
          marginIndex: res.tapIndex,
          marginLabel: option.label,
          marginNote: `数学口算 PDF 将按${option.label}页边距（${option.mm}mm）排版。`
        })
      }
    })
  },

  buildPrintJobs(): PrintJob[] {
    const payload = this.data.payload
    const sections = this.data.sections
    if (!payload || !sections.length) return []

    if (
      payload.assembly &&
      payload.printPath === '/api/v1/mini/assembly/prints' &&
      payload.printData &&
      Array.isArray(payload.printData.sections)
    ) {
      const total = sections.reduce((sum, section) => sum + (section.itemCount || 0), 0)
      return [{
        label: '智能组卷',
        itemCount: total,
        printPath: payload.printPath,
        printData: JSON.parse(JSON.stringify(payload.printData))
      }]
    }

    const styleCode = this.data.styleCode
    const marginIndex = this.data.marginIndex
    const jobs: PrintJob[] = []
    const mergedGroups = new Map<string, {
      label: string
      printPath: string
      baseData: Record<string, any>
      itemIds: number[]
    }>()

    for (const section of sections) {
      const printPath = section.printPath
      const printData: Record<string, any> = JSON.parse(JSON.stringify(section.printData || {}))
      const isWordSection = section.kind === 'word' || printPath === '/api/v1/mini/print-jobs'
      const isSubjectPrint = printPath === '/api/v1/chinese/prints' || printPath === '/api/v1/english/prints'

      if (isWordSection) {
        if (this.data.styleMode === 'math') {
          const originalMode = section.printData && typeof section.printData.template_mode === 'string'
            ? section.printData.template_mode
            : ''
          printData.template_mode = !this.data.styleTouched && originalMode
            ? originalMode
            : (TEMPLATE_MODE_BY_STYLE[styleCode] || 'standard')
        }
      } else if (isSubjectPrint && this.data.styleMode === 'template') {
        printData.template_mode = styleCode
      }
      if (printPath === '/api/v1/prints') {
        printData.margin_mm = MARGIN_OPTIONS[marginIndex]?.mm ?? 12
      }

      const mergeable = printPath === '/api/v1/chinese/prints' || printPath === '/api/v1/english/prints'
      if (mergeable && Array.isArray(printData.item_ids) && printData.item_ids.length) {
        const baseData: Record<string, any> = { ...printData }
        delete baseData.item_ids
        const mergeKey = `${printPath}|${JSON.stringify(baseData)}`
        let group = mergedGroups.get(mergeKey)
        if (!group) {
          group = {
            label: printPath === '/api/v1/chinese/prints' ? '语文练习' : '英语词句练习',
            printPath,
            baseData,
            itemIds: []
          }
          mergedGroups.set(mergeKey, group)
        }
        group.itemIds.push(...printData.item_ids)
      } else {
        jobs.push({
          label: section.title || payload.title,
          itemCount: section.itemCount || (Array.isArray(printData.item_ids) ? printData.item_ids.length : 1),
          printPath,
          printData
        })
      }
    }

    mergedGroups.forEach((group) => {
      const chunks: number[][] = []
      for (let index = 0; index < group.itemIds.length; index += 500) {
        chunks.push(group.itemIds.slice(index, index + 500))
      }
      chunks.forEach((chunk, index) => {
        jobs.push({
          label: chunks.length > 1 ? `${group.label}（${index + 1}/${chunks.length}）` : group.label,
          itemCount: chunk.length,
          printPath: group.printPath,
          printData: { ...group.baseData, item_ids: chunk }
        })
      })
    })

    return jobs
  },

  async printNow() {
    if (this.data.printing) return
    const payload = this.data.payload
    if (!payload) return
    const jobs = this.buildPrintJobs()
    if (!jobs.length) {
      wx.showToast({ title: '暂无可打印内容', icon: 'none' })
      return
    }

    this.setData({ printing: true })
    try {
      const files: { label: string; tempFilePath: string }[] = []
      for (const job of jobs) {
        const result = await request<{ download_url: string }>(job.printPath, 'POST', job.printData)
        if (!result || !result.download_url) {
          throw new Error(`${job.label} PDF 生成失败，请稍后重试。`)
        }
        const tempFilePath = await downloadPdfToTemp(result.download_url, `${job.label} PDF 下载失败，请重试。`)
        files.push({ label: job.label, tempFilePath })
        addPrintHistory({
          title: payload.title,
          subtitle: `${job.label} · ${job.itemCount} 题`,
          gradeLabel: payload.gradeLabel
        })
      }

      if (files.length === 1) {
        await openTempPdf(files[0].tempFilePath)
        return
      }

      await new Promise<void>((resolve) => {
        wx.showActionSheet({
          itemList: files.map((file) => `打开 ${file.label} PDF`),
          success: (res) => {
            const file = files[res.tapIndex]
            if (file) {
              openTempPdf(file.tempFilePath).catch((error) => {
                wx.showModal({
                  title: '打开失败',
                  content: error instanceof Error ? error.message : '请稍后重试。',
                  showCancel: false
                })
              })
            }
            resolve()
          },
          fail: () => {
            wx.showToast({ title: 'PDF 已生成，可再次点击“打印预览”并选择要打开的文件', icon: 'none', duration: 2600 })
            resolve()
          }
        })
      })
    } catch (error) {
      wx.showModal({
        title: '生成 PDF 失败',
        content: error instanceof Error ? error.message : '请稍后重试。',
        showCancel: false
      })
    } finally {
      this.setData({ printing: false })
    }
  },

  goReselect() {
    navigateBackOrHome()
  }
})
