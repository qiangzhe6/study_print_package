// 本地匿名标识与可选用户资料。V1.0 不接入微信登录，仅用随机 client_id 统计使用情况。
const CLIENT_KEY = 'studyPrintClientId'
const USER_PROFILE_KEY = 'studyPrintUserProfile'

export type UserGender = '男' | '女' | '保密' | ''

export type LocalUserProfile = {
  gender: UserGender
  age: string
  region: string
}

const DEFAULT_USER_PROFILE: LocalUserProfile = {
  gender: '',
  age: '',
  region: ''
}

let memoryClientId = ''

function randomHex(length: number): string {
  let output = ''
  while (output.length < length) {
    output += Math.floor(Math.random() * 0x100000000).toString(16).padStart(8, '0')
  }
  return output.slice(0, length)
}

export function getClientId(): string {
  try {
    const stored = String(wx.getStorageSync(CLIENT_KEY) || '').trim()
    if (stored.length >= 8) return stored
    const generated = `sp_${Date.now().toString(36)}_${randomHex(24)}`
    wx.setStorageSync(CLIENT_KEY, generated)
    return generated
  } catch {
    if (!memoryClientId) {
      memoryClientId = `sp_${Date.now().toString(36)}_${randomHex(24)}`
    }
    return memoryClientId
  }
}

export function getDeviceModel(): string {
  try {
    const info: any = typeof wx.getDeviceInfo === 'function' ? wx.getDeviceInfo() : wx.getSystemInfoSync()
    const model = String(info && info.model ? info.model : '').trim()
    const brand = String(info && info.brand ? info.brand : '').trim()
    if (model && brand && model.toLowerCase().indexOf(brand.toLowerCase()) < 0) {
      return `${brand} ${model}`.slice(0, 120)
    }
    return (model || brand || '').slice(0, 120)
  } catch {
    return ''
  }
}

export function getLocalUserProfile(): LocalUserProfile {
  try {
    const stored = wx.getStorageSync(USER_PROFILE_KEY)
    const raw = stored && typeof stored === 'object' ? stored : {}
    const gender = raw.gender === '男' || raw.gender === '女' || raw.gender === '保密' ? raw.gender : ''
    const ageNumber = Number(raw.age)
    const age = Number.isFinite(ageNumber) && ageNumber >= 1 && ageNumber <= 120 ? String(Math.floor(ageNumber)) : ''
    const region = String(raw.region || '').trim().slice(0, 40)
    return { gender, age, region }
  } catch {
    return { ...DEFAULT_USER_PROFILE }
  }
}

export function saveLocalUserProfile(patch: Partial<LocalUserProfile>): LocalUserProfile {
  const current = getLocalUserProfile()
  const next: LocalUserProfile = { ...current, ...patch }
  if (next.gender !== '男' && next.gender !== '女' && next.gender !== '保密') {
    next.gender = ''
  }
  const ageNumber = Number(next.age)
  next.age = Number.isFinite(ageNumber) && ageNumber >= 1 && ageNumber <= 120 ? String(Math.floor(ageNumber)) : ''
  next.region = String(next.region || '').trim().slice(0, 40)
  try {
    wx.setStorageSync(USER_PROFILE_KEY, next)
  } catch {
    // 本地资料保存失败不影响使用
  }
  return next
}
