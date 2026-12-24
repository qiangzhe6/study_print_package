import { clearPrintHistory, getPrintHistory, PrintHistoryItem } from '../../utils/print'
import { getProfileSettings, saveProfileSettings } from '../../utils/preview'
import { getLocalUserProfile, saveLocalUserProfile, UserGender } from '../../utils/client'
import { fetchUserProfile, saveUserProfile } from '../../utils/tracking'

type HistoryViewItem = PrintHistoryItem & { _key: string }

const UNIT_LABELS = ['第一单元', '第二单元', '第三单元', '第四单元', '第五单元', '第六单元', '第七单元', '第八单元']
const GRADE_LABELS = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级']
const SEMESTER_LABELS = ['上册', '下册']
const GENDER_OPTIONS = ['未设置', '男', '女', '保密']
const GENDER_VALUES: UserGender[] = ['', '男', '女', '保密']

function unitIndexOf(unitName: string): number {
  const exact = UNIT_LABELS.indexOf(unitName)
  if (exact >= 0) return exact
  const match = String(unitName || '').match(/(\d+)/)
  if (match) {
    const num = Number(match[1])
    if (num >= 1 && num <= UNIT_LABELS.length) return num - 1
  }
  const cn = ['一', '二', '三', '四', '五', '六', '七', '八']
  const cnIndex = cn.findIndex((ch) => String(unitName || '').indexOf(`第${ch}单元`) >= 0)
  return cnIndex >= 0 ? cnIndex : 0
}

Page({
  data: {
    grade: 1,
    gradeLabel: '一年级',
    gradeOptions: GRADE_LABELS,
    gradeIndex: 0,
    semesterLabels: SEMESTER_LABELS,
    semester: '上册',
    semesterIndex: 0,
    unitLabels: UNIT_LABELS,
    unitName: '第一单元',
    unitIndex: 0,
    profileMeta: '一年级 · 上册 · 第一单元',
    genderOptions: GENDER_OPTIONS,
    genderIndex: 0,
    age: '',
    region: '',
    visitCount: 0,
    printCount: 0,
    savingProfile: false,
    history: [] as HistoryViewItem[],
    historyCount: 0,
    showHistory: false
  },

  onShow() {
    this.refreshProfile()
    this.loadRemoteProfile()
  },

  loadRemoteProfile() {
    fetchUserProfile().then((remote) => {
      if (!remote) return
      const local = getLocalUserProfile()
      const patch: { gender?: UserGender; age?: string; region?: string } = {}
      if (!local.gender && remote.gender) patch.gender = remote.gender
      if (!local.age && remote.age) patch.age = String(remote.age)
      if (!local.region && remote.region) patch.region = remote.region
      const profile = Object.keys(patch).length ? saveLocalUserProfile(patch) : local
      const genderIndex = GENDER_VALUES.indexOf(profile.gender)
      this.setData({
        genderIndex: genderIndex >= 0 ? genderIndex : 0,
        age: profile.age,
        region: profile.region,
        visitCount: Number(remote.visit_count) || 0,
        printCount: Number(remote.print_count) || 0
      })
    })
  },

  refreshProfile() {
    const profile = getProfileSettings()
    const gradeIndex = Math.min(5, Math.max(0, profile.grade - 1))
    const gradeLabel = GRADE_LABELS[gradeIndex]
    const semesterIndex = profile.semester === '下册' ? 1 : 0
    const unitIndex = unitIndexOf(profile.unitName)
    const history = getPrintHistory().map((item, index) => ({
      ...item,
      _key: `${item.time}-${index}`
    }))
    const userProfile = getLocalUserProfile()
    const genderIndex = GENDER_VALUES.indexOf(userProfile.gender)
    this.setData({
      grade: gradeIndex + 1,
      gradeLabel,
      gradeIndex,
      semester: SEMESTER_LABELS[semesterIndex],
      semesterIndex,
      unitName: UNIT_LABELS[unitIndex],
      unitIndex,
      profileMeta: `${gradeLabel} · ${SEMESTER_LABELS[semesterIndex]} · ${UNIT_LABELS[unitIndex]}`,
      genderIndex: genderIndex >= 0 ? genderIndex : 0,
      age: userProfile.age,
      region: userProfile.region,
      history,
      historyCount: history.length
    })
  },

  onGenderChange(event: { detail: { value: string } }) {
    const genderIndex = Number(event.detail.value)
    this.setData({ genderIndex: genderIndex >= 0 && genderIndex < GENDER_OPTIONS.length ? genderIndex : 0 })
  },

  onAgeInput(event: { detail: { value: string } }) {
    this.setData({ age: String(event.detail.value || '').replace(/[^\d]/g, '').slice(0, 3) })
  },

  onRegionInput(event: { detail: { value: string } }) {
    this.setData({ region: String(event.detail.value || '').slice(0, 40) })
  },

  onSaveProfile() {
    if (this.data.savingProfile) return
    const ageText = String(this.data.age || '').trim()
    if (ageText && (!/^\d+$/.test(ageText) || Number(ageText) < 1 || Number(ageText) > 120)) {
      wx.showToast({ title: '年龄请填写 1-120 的整数', icon: 'none' })
      return
    }
    const gender = GENDER_VALUES[this.data.genderIndex] || ''
    this.setData({ savingProfile: true })
    saveUserProfile({
      gender,
      age: ageText,
      region: String(this.data.region || '').trim()
    }).then((remote) => {
      this.setData({ savingProfile: false })
      if (remote) {
        this.setData({
          visitCount: Number(remote.visit_count) || 0,
          printCount: Number(remote.print_count) || 0
        })
        wx.showToast({ title: '资料已保存', icon: 'none' })
      } else {
        wx.showToast({ title: '已保存到本机，联网后自动同步', icon: 'none' })
      }
    })
  },

  onGradeChange(event: { detail: { value: string } }) {
    const gradeIndex = Number(event.detail.value)
    const grade = gradeIndex + 1
    const gradeLabel = GRADE_LABELS[gradeIndex]
    const saved = saveProfileSettings({ grade, gradeLabel })
    this.setData({
      grade,
      gradeLabel,
      gradeIndex,
      profileMeta: `${saved.gradeLabel} · ${saved.semester} · ${saved.unitName}`
    })
  },

  onSemesterChange(event: { detail: { value: string } }) {
    const semesterIndex = Number(event.detail.value)
    const semester = SEMESTER_LABELS[semesterIndex]
    const saved = saveProfileSettings({ semester })
    this.setData({
      semester,
      semesterIndex,
      profileMeta: `${saved.gradeLabel} · ${saved.semester} · ${saved.unitName}`
    })
  },

  onUnitChange(event: { detail: { value: string } }) {
    const unitIndex = Number(event.detail.value)
    const unitName = UNIT_LABELS[unitIndex]
    const saved = saveProfileSettings({ unitName })
    this.setData({
      unitName,
      unitIndex,
      profileMeta: `${saved.gradeLabel} · ${saved.semester} · ${saved.unitName}`
    })
  },

  openFavorites() {
    wx.showModal({
      title: '我的收藏',
      content: '当前版本暂未开通收藏功能，已发布的练习题可在各科练习页直接生成并预览打印。',
      showCancel: false,
      confirmText: '知道了'
    })
  },

  toggleHistory() {
    this.setData({ showHistory: !this.data.showHistory })
  },

  clearHistory() {
    if (!this.data.history.length) {
      wx.showToast({ title: '暂无打印记录', icon: 'none' })
      return
    }
    wx.showModal({
      title: '清空打印记录',
      content: '仅清除本机保存的打印记录，不影响已导出的 PDF 文件。',
      confirmText: '清空',
      success: (res) => {
        if (!res.confirm) return
        clearPrintHistory()
        this.setData({ history: [], historyCount: 0, showHistory: false })
        wx.showToast({ title: '已清空本地记录', icon: 'none' })
      }
    })
  },

  openFeedback() {
    wx.showModal({
      title: '意见反馈',
      content: '当前版本未接入在线反馈服务，请将使用中遇到的问题反馈给老师或资料管理员，我们会结合已发布资料持续改进。',
      showCancel: false,
      confirmText: '知道了'
    })
  },

  openAbout() {
    wx.showModal({
      title: '关于我们',
      content: '小学学习打印助手 V1.0\n面向小学一至六年级的练习与打印工具，仅使用已审核发布的资料，支持 A4 排版与答案页另页打印。',
      showCancel: false,
      confirmText: '知道了'
    })
  },

  logout() {
    wx.showModal({
      title: '退出登录',
      content: '当前版本为本地免登录使用，无需退出登录。是否清除本机保存的打印记录和上次预览缓存？',
      confirmText: '清除记录',
      cancelText: '取消',
      success: (res) => {
        if (!res.confirm) return
        clearPrintHistory()
        try {
          wx.removeStorageSync('studyPrintPreviewPayload')
          const app = getApp() as any
          if (app && app.globalData) {
            app.globalData.previewPayload = null
          }
        } catch {
          // 忽略缓存清理失败
        }
        this.setData({ history: [], historyCount: 0, showHistory: false })
        wx.showToast({ title: '已清除本地记录', icon: 'none' })
      }
    })
  }
})
