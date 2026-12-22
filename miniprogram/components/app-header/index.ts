import { getNavMetrics, navigateBackOrHome } from '../../utils/nav'

Component({
  options: {
    multipleSlots: true
  },
  properties: {
    title: {
      type: String,
      value: ''
    },
    back: {
      type: Boolean,
      value: true
    }
  },
  data: {
    statusBarHeight: 20,
    navBarHeight: 44
  },
  lifetimes: {
    attached() {
      this.setData(getNavMetrics())
    }
  },
  methods: {
    goBack() {
      navigateBackOrHome()
    }
  }
})
