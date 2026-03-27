const { request } = require('../../utils/request')

Page({
  data: {
    statistics: {},
    popularByAmount: [],
    popularByQuantity: [],
    period: 'all',
    periodIndex: 0,
    periodOptions: [
      { value: 'all', name: '全部' },
      { value: 'day', name: '按日' },
      { value: 'week', name: '按周' },
      { value: 'month', name: '按月' },
      { value: 'year', name: '按年' }
    ],
    dateStart: '',
    dateEnd: '',
    loading: false,
    error: ''
  },

  onLoad() {
    this.setData({ period: 'all', periodIndex: 0, dateStart: '', dateEnd: '' })
    this.refreshAll()
  },

  formatDate(date) {
    const year = date.getFullYear()
    const month = (date.getMonth() + 1).toString().padStart(2, '0')
    const day = date.getDate().toString().padStart(2, '0')
    return `${year}-${month}-${day}`
  },

  _defaultDateRangeLast7Days() {
    const now = new Date()
    const today = this.formatDate(now)
    const sevenDaysAgo = new Date()
    sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 6)
    const start = this.formatDate(sevenDaysAgo)
    return { dateStart: start, dateEnd: today }
  },

  onPeriodChange(e) {
    const idx = parseInt(e.detail.value, 10)
    const opt = this.data.periodOptions[idx]
    if (!opt) return
    const next = { period: opt.value, periodIndex: idx }
    if (opt.value !== 'all' && !this.data.dateStart) {
      Object.assign(next, this._defaultDateRangeLast7Days())
    }
    if (opt.value === 'all') {
      next.dateStart = ''
      next.dateEnd = ''
    }
    this.setData(next)
    this.refreshAll()
  },

  onDateStartChange(e) {
    this.setData({ dateStart: e.detail.value })
    this.refreshAll()
  },

  onDateEndChange(e) {
    this.setData({ dateEnd: e.detail.value })
    this.refreshAll()
  },

  _salesQueryParams() {
    const p = { period: this.data.period }
    if (this.data.period === 'all') {
      if (this.data.dateStart && this.data.dateEnd) {
        p.start_date = this.data.dateStart
        p.end_date = this.data.dateEnd
      }
      return p
    }
    p.start_date = this.data.dateStart
    p.end_date = this.data.dateEnd
    return p
  },

  refreshAll() {
    this.getStatistics()
    this.getPopularItems()
  },

  getStatistics() {
    this.setData({ loading: true, error: '' })

    request({
      url: '/merchant/statistics/sales',
      method: 'GET',
      data: this._salesQueryParams()
    })
      .then(response => {
        if (!response || response.code !== 200 || !response.data) {
          throw new Error((response && response.message) || '获取统计数据失败')
        }
        this.setData({
          statistics: response.data,
          loading: false
        })
      })
      .catch(err => {
        this.setData({
          error: (err && err.message) ? err.message : '获取统计数据失败',
          loading: false
        })
      })
  },

  getPopularItems() {
    request({
      url: '/merchant/statistics/hot_items',
      method: 'GET',
      data: {
        ...this._salesQueryParams(),
        limit: 3
      }
    })
      .then(response => {
        if (!response || response.code !== 200 || !response.data) {
          throw new Error((response && response.message) || '获取热门菜品失败')
        }
        const d = response.data
        this.setData({
          popularByAmount: d.top_by_amount || [],
          popularByQuantity: d.top_by_quantity || []
        })
      })
      .catch(err => {
        console.error('获取热门菜品失败', err)
        this.setData({ popularByAmount: [], popularByQuantity: [] })
      })
  },

  goToDashboard() {
    wx.reLaunch({ url: '/pages/merchant_dashboard/merchant_dashboard' })
  }
})
