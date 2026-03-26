const { request } = require('../../utils/request')

Page({
  data: {
    statistics: {},
    popularItems: [],
    period: 'day',
    periodOptions: [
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
    // 设置默认的日期范围为最近7天
    const now = new Date();
    const today = this.formatDate(now);
    
    const sevenDaysAgo = new Date();
    sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);
    const weekAgo = this.formatDate(sevenDaysAgo);
    
    this.setData({
      dateStart: weekAgo,
      dateEnd: today
    });
    
    this.getStatistics();
    this.getPopularItems();
  },
  
  formatDate(date) {
    const year = date.getFullYear();
    const month = (date.getMonth() + 1).toString().padStart(2, '0');
    const day = date.getDate().toString().padStart(2, '0');
    return `${year}-${month}-${day}`;
  },
  
  onPeriodChange(e) {
    this.setData({
      period: e.detail.value
    });
    this.getStatistics();
  },
  
  onDateStartChange(e) {
    this.setData({
      dateStart: e.detail.value
    });
    this.getStatistics();
  },
  
  onDateEndChange(e) {
    this.setData({
      dateEnd: e.detail.value
    });
    this.getStatistics();
  },
  
  getStatistics() {
    this.setData({ loading: true, error: '' });
    
    request({
      url: '/merchant/statistics/sales',
      method: 'GET',
      data: {
        period: this.data.period,
        start_date: this.data.dateStart,
        end_date: this.data.dateEnd
      }
    })
    .then(response => {
      if (!response || response.code !== 200 || !response.data) {
        throw new Error((response && response.message) || '获取统计数据失败');
      }
      this.setData({
        statistics: response.data,
        loading: false
      });
    })
    .catch(err => {
      this.setData({ 
        error: (err && err.message) ? err.message : '获取统计数据失败',
        loading: false
      });
    });
  },
  
  getPopularItems() {
    request({
      url: '/merchant/statistics/hot_items',
      method: 'GET',
      data: {
        period: this.data.period,
        limit: 10
      }
    })
    .then(response => {
      if (!response || response.code !== 200 || !response.data) {
        throw new Error((response && response.message) || '获取热门菜品失败');
      }
      this.setData({ 
        popularItems: response.data.items || []
      });
    })
    .catch(err => {
      console.error('获取热门菜品失败', err);
    });
  },
  
  goToDashboard() {
    wx.reLaunch({ url: '/pages/merchant_dashboard/merchant_dashboard' });
  }
});