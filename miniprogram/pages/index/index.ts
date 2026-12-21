import { getNavMetrics } from '../../utils/nav'

Page({
  data: {
    statusBarHeight: 20,
    navBarHeight: 44
  },

  onLoad() {
    this.setData(getNavMetrics())
  },

  openMath() {
    wx.navigateTo({ url: '/pages/math/index' })
  },

  openChinese() {
    wx.navigateTo({ url: '/pages/chinese/index' })
  },

  openEnglish() {
    wx.navigateTo({ url: '/pages/english/index' })
  },

  openAssembly() {
    wx.reLaunch({ url: '/pages/assembly/index' })
  },

  openProfile() {
    wx.reLaunch({ url: '/pages/profile/index' })
  }
})
