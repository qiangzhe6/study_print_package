import { reportVisit } from './utils/tracking'

App({
  globalData: {
    previewPayload: null as unknown
  },
  onLaunch() {
    console.log('study print assistant started')
    reportVisit()
  }
})
