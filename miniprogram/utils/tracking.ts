import { request } from './api'
import {
  getClientId,
  getDeviceModel,
  getLocalUserProfile,
  saveLocalUserProfile,
  UserGender
} from './client'

export type MiniProfileResponse = {
  client_id: string
  gender: UserGender | null
  age: number | null
  region: string | null
  device_model: string | null
  visit_count: number
  print_count: number
}

export function reportVisit(): Promise<MiniProfileResponse | null> {
  return request<MiniProfileResponse>('/api/v1/mini/users/visit', 'POST', {
    client_id: getClientId(),
    device_model: getDeviceModel() || null
  }).catch(() => null)
}

export function saveUserProfile(patch: {
  gender?: UserGender
  age?: string
  region?: string
}): Promise<MiniProfileResponse | null> {
  const profile = saveLocalUserProfile(patch)
  const ageNumber = profile.age ? Number(profile.age) : null
  return request<MiniProfileResponse>('/api/v1/mini/users/profile', 'POST', {
    client_id: getClientId(),
    device_model: getDeviceModel() || null,
    gender: profile.gender || null,
    age: ageNumber && ageNumber >= 1 && ageNumber <= 120 ? ageNumber : null,
    region: profile.region || null
  }).catch(() => null)
}

export function fetchUserProfile(): Promise<MiniProfileResponse | null> {
  const clientId = encodeURIComponent(getClientId())
  return request<MiniProfileResponse>(`/api/v1/mini/users/profile?client_id=${clientId}`).catch(() => null)
}
