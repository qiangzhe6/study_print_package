export type NavMetrics = {
  statusBarHeight: number
  navBarHeight: number
}

export function getNavMetrics(): NavMetrics {
  let statusBarHeight = 20
  try {
    const info = typeof wx.getWindowInfo === 'function' ? wx.getWindowInfo() : wx.getSystemInfoSync()
    statusBarHeight = info.statusBarHeight || 20
  } catch {
    statusBarHeight = 20
  }

  let navBarHeight = 44
  try {
    const menu = wx.getMenuButtonBoundingClientRect()
    if (menu && menu.top && menu.height) {
      navBarHeight = Math.max(40, (menu.top - statusBarHeight) * 2 + menu.height)
    }
  } catch {
    navBarHeight = 44
  }

  return { statusBarHeight, navBarHeight }
}

export function navigateBackOrHome(): void {
  const pages = getCurrentPages()
  if (pages.length > 1) {
    wx.navigateBack({ delta: 1 })
    return
  }
  wx.reLaunch({ url: '/pages/index/index' })
}
