Component({
  properties: {
    active: {
      type: String,
      value: 'home'
    }
  },
  methods: {
    switchTab(event: { currentTarget: { dataset: { key: string } } }) {
      const key = event.currentTarget.dataset.key
      if (key === this.data.active) return
      const routes: Record<string, string> = {
        home: '/pages/index/index',
        assembly: '/pages/assembly/index',
        profile: '/pages/profile/index'
      }
      const url = routes[key]
      if (url) {
        wx.reLaunch({ url })
      }
    }
  }
})
