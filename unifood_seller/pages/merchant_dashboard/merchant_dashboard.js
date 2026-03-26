const app = getApp()
const MerchantService = require('../../services/MerchantService')
const OrderService = require('../../services/OrderService')

Page({
  data: {
    merchantInfo: {},
    todayOrders: 0,
    todaySales: 0,
    pendingOrders: 0,
    deliveringOrders: 0,
    latestOrders: [],
    loading: true
  },

  // 轮询定时器（页面级变量，不放到 data 里避免频繁触发渲染）
  _pollingTimer: null,
  _pollingInFlight: false,
  // 轮询频率：不要太高，避免后端日志与请求压力
  _pollingIntervalMs: 60000,

  onLoad: function (options) {
    this.loadMerchantInfo()
    this.loadTodayOverview()
    this.loadLatestOrders()
  },

  onShow: function () {
    // WebSocket 推送：不再依赖定时轮询
    this.connectMerchantSocket()
    // 从订单管理等页返回时主动刷新，避免仅依赖推送导致「今日概览 / 最新订单」仍显示旧数据
    this.loadTodayOverview(true)
    this.loadLatestOrders(true)
    // 开发/联调时 Flask 多进程或 WS 丢消息时，轻量轮询兜底（约 12s）
    this._startDashboardRefreshTimer()
  },

  onHide: function () {
    this.closeMerchantSocket()
    this._stopDashboardRefreshTimer()
  },

  onUnload: function () {
    this.closeMerchantSocket()
    this._stopDashboardRefreshTimer()
  },

  _dashboardRefreshTimer: null,
  _startDashboardRefreshTimer: function () {
    this._stopDashboardRefreshTimer()
    this._dashboardRefreshTimer = setInterval(() => {
      const token = wx.getStorageSync('token')
      if (!token) return
      this.loadTodayOverview(true)
      this.loadLatestOrders(true)
    }, 12000)
  },
  _stopDashboardRefreshTimer: function () {
    if (this._dashboardRefreshTimer) {
      clearInterval(this._dashboardRefreshTimer)
      this._dashboardRefreshTimer = null
    }
  },

  // WebSocket：商家端订阅订单变更
  _wsInited: false,
  _socketConnected: false,
  _wsReconnectTimer: null,
  // 用于区分“页面关闭导致的主动断开” vs “异常导致的断开”
  _wsShouldRun: false,
  _wsListenerId: null,

  connectMerchantSocket: function () {
    const appInstance = getApp && getApp()
    if (!appInstance || !appInstance.ensureMerchantWsConnected) return

    // 注册页面级监听（底层 wx.onSocketMessage 在 app.js 单例里处理）
    if (!this._wsListenerId) {
      this._wsListenerId = appInstance.addMerchantWsListener((payload) => {
        const event = payload && payload.event
        if (event && typeof event === 'string' && event.startsWith('order_')) {
          this.loadTodayOverview()
          this.loadLatestOrders()
        }
      })
    }

    appInstance.ensureMerchantWsConnected()
  },

  closeMerchantSocket: function () {
    const appInstance = getApp && getApp()
    if (appInstance && this._wsListenerId && appInstance.removeMerchantWsListener) {
      appInstance.removeMerchantWsListener(this._wsListenerId)
    }
    this._wsListenerId = null
  },

  startPolling: function () {
    // 已存在定时器先清理，避免重复
    if (this._pollingTimer) {
      clearInterval(this._pollingTimer)
      this._pollingTimer = null
    }

    // 立即刷新一次
    this.refreshDashboardOnce()

    // 定时轮询
    this._pollingTimer = setInterval(() => {
      this.refreshDashboardOnce()
    }, this._pollingIntervalMs)
  },

  stopPolling: function () {
    if (this._pollingTimer) {
      clearInterval(this._pollingTimer)
      this._pollingTimer = null
    }
    this._pollingInFlight = false
  },

  refreshDashboardOnce: function () {
    // 避免并发请求
    if (this._pollingInFlight) return

    // 没 token 就不用轮询（可减少无意义请求）
    const token = wx.getStorageSync('token')
    if (!token) return

    this._pollingInFlight = true
    Promise.all([this.loadTodayOverview(true), this.loadLatestOrders(true)])
      .catch(() => {
        // 轮询失败不做弹窗打扰，避免影响用户体验
      })
      .finally(() => {
        this._pollingInFlight = false
      })
  },

  // 加载商家基本信息
  loadMerchantInfo: function () {
    // 先从本地存储获取基本信息
    const merchantInfo = wx.getStorageSync('merchantInfo') || {}

    // 归一化（避免旧缓存里的 logo 是相对路径导致 500/图片请求失败）
    const appInstance = getApp && getApp()
    const apiBaseUrl = (appInstance && appInstance.globalData && appInstance.globalData.apiBaseUrl) || wx.getStorageSync('apiBaseUrl') || ''
    if (merchantInfo && merchantInfo.logo && typeof merchantInfo.logo === 'string') {
      let logoUrl = merchantInfo.logo
      if (logoUrl.startsWith('/') && apiBaseUrl) {
        logoUrl = apiBaseUrl.replace(/\/$/, '') + logoUrl
      }
      // 小程序端 <image> 不建议 http；这里先置空避免渲染阶段触发失败请求
      if (logoUrl.startsWith('http://')) {
        merchantInfo.logo = ''
      } else {
        merchantInfo.logo = logoUrl
      }
    }
    this.setData({ merchantInfo })
    
    // 然后从服务器获取最新信息
    MerchantService.getInfo()
    .then(response => {
      // 检查 response 是否是期望的结构，并且 code 是否为 200
      if (response && response.code === 200 && response.data) {
        const merchantData = response.data; // 获取实际的商家数据

        // 小程序端 <image> 不再支持 http 图片地址：统一处理 logo
        let logoUrl = merchantData && merchantData.logo
        if (logoUrl && typeof logoUrl === 'string') {
          if (logoUrl.startsWith('/') && apiBaseUrl) {
            logoUrl = apiBaseUrl.replace(/\/$/, '') + logoUrl
          }

          if (logoUrl.startsWith('http://')) {
            wx.downloadFile({
              url: logoUrl,
              success: (dlRes) => {
                if (dlRes && dlRes.statusCode === 200 && dlRes.tempFilePath) {
                  merchantData.logo = dlRes.tempFilePath
                } else {
                  merchantData.logo = ''
                }
                wx.setStorageSync('merchantInfo', merchantData);
                this.setData({
                  merchantInfo: merchantData,
                  loading: false
                });
              },
              fail: () => {
                merchantData.logo = ''
                wx.setStorageSync('merchantInfo', merchantData);
                this.setData({
                  merchantInfo: merchantData,
                  loading: false
                });
              }
            })
            return
          }

          merchantData.logo = logoUrl
        }

        wx.setStorageSync('merchantInfo', merchantData);
        this.setData({
          merchantInfo: merchantData,
          loading: false
        });
      } else {
        // API 返回非预期或错误
        console.warn('/merchant/info API response error or unexpected structure:', response);
        // 可以选择保留从缓存加载的旧数据，或者显示错误提示
        // 如果需要，这里可以添加错误处理逻辑，例如使用 app.js 中存储的 globalData.merchantInfo
        const appInstance = getApp();
        if (appInstance.globalData.merchantInfo && appInstance.globalData.merchantInfo.name) {
          this.setData({ merchantInfo: appInstance.globalData.merchantInfo, loading: false });
        } else {
          // 最后的备用，如果全局也没有
          this.setData({ loading: false }); // merchantInfo 会使用 WXML 中的默认值
        }
      }
    })
    .catch(err => {
      console.error('获取商家信息失败', err)
      // 如果是API连接错误，提示用户更新API地址
      if (err.errMsg && err.errMsg.includes('fail')) {
        this.showApiErrorTip()
      }
    })
  },

  // 加载今日概览数据
  loadTodayOverview: function (silent = false) {
    MerchantService.getTodayOverview()
    .then(response => {
      // request.js resolve 的是 { code, message, data }
      if (!response || response.code !== 200 || !response.data) {
        throw new Error((response && response.message) || '今日概览数据格式错误');
      }
      const data = response.data;
      this.setData({
        todayOrders: data.total_orders_today || 0,
        todaySales: Number(data.total_sales_today || 0).toFixed(2),
        pendingOrders: data.pending_orders_count || 0,
        deliveringOrders: data.delivering_orders_count || 0,
        loading: silent ? this.data.loading : false
      });
    })
    .catch(err => {
      console.error('获取今日概览失败', err);
      if (!silent) {
        this.setData({ 
        todayOrders: 'Err', // 出错时显示 Err
        todaySales: 'Err', 
        pendingOrders: 'Err', 
        deliveringOrders: 'Err', 
        loading: false 
        });
      }
    });
  },

  // 加载最新订单
  loadLatestOrders: function (silent = false) {
    OrderService.list({
      page: 1,
      // 略增大条数，避免老店订单极多时新单被挤出首页（排序已按 paid_at 修正，此条为兜底）
      per_page: 15,
    })
    .then(response => {
      if (!response || response.code !== 200 || !response.data) {
        throw new Error((response && response.message) || '最新订单数据格式错误');
      }
      const apiData = response.data;
      // 主页“最新订单”需要与“订单管理”保持一致：
      // 只排除已取消订单(status=5)，不再因订单项为空(total_item_count=0)隐藏订单
      // 否则会出现“订单管理能看到，新页面最新订单看不到”的不同步问题。
      const orderList = (apiData.orders || []).filter(o => o.status !== 5);
      const latestOrders = orderList.map(order => {
        let itemsDesc = '无商品信息'; // 默认提示
        if (order.first_item_name) {
          itemsDesc = order.first_item_name;
          if (order.total_item_count > 1) {
            itemsDesc += ` 等${order.total_item_count}件商品`;
          }
        } else if (order.total_item_count === 0) {
          itemsDesc = '订单无商品';
        }

        return {
          ...order,
          items_desc: itemsDesc
        };
      });
      
      this.setData({ latestOrders });
    })
    .catch(err => {
      console.error('获取最新订单失败', err)
      // 轮询失败不提示弹窗
      if (!silent) {
        this.setData({ latestOrders: [] })
      }
    })
  },

  // 切换商家营业状态
  toggleStatus: function (e) {
    const newStatus = e.detail.value ? 1 : 0 // 开关打开为1(营业中)，关闭为0(休息中)
    
    wx.showLoading({ title: '更新中...' })
    
    MerchantService.updateInfo({ status: newStatus })
    .then(data => {
      wx.hideLoading()
      // 更新本地商家信息
      const merchantInfo = {
        ...this.data.merchantInfo,
        status: newStatus
      }
      
      wx.setStorageSync('merchantInfo', merchantInfo)
      this.setData({ merchantInfo })
      
      wx.showToast({
        title: newStatus === 1 ? '已开启营业' : '已暂停营业',
        icon: 'success'
      })
    })
    .catch(err => {
      wx.hideLoading()
      // 更新失败，恢复开关状态
      const merchantInfo = this.data.merchantInfo
      this.setData({ merchantInfo })
      
      wx.showToast({
        title: err.message || '状态更新失败',
        icon: 'none'
      })
      console.error('更新商家状态失败', err)
    })
  },

  // 点击最新订单：进入订单管理对应状态 Tab 并定位到该单（接单/配送等）
  openLatestOrderInManage: function (e) {
    const orderId = e.currentTarget.dataset.id
    const status = Number(e.currentTarget.dataset.status)
    let tab = ''
    if (status === 1) tab = '1'
    else if (status === 2) tab = '2'
    else if (status === 3) tab = '3'
    else if (status === 4) tab = '4'
    else if (status === 5) tab = '5'
    // status===0 待支付等：无独立 Tab，用「全部」+ focusOrderId
    const qs = tab !== '' ? `status=${tab}&` : ''
    wx.navigateTo({
      url: `/pages/order_manage/order_manage?${qs}focusOrderId=${orderId}`
    })
  },

  // 刷新数据
  refreshData: function () {
    wx.showLoading({ title: '刷新中...' })
    
    // 同时请求多个接口
    Promise.all([
      this.loadMerchantInfo(),
      this.loadTodayOverview(),
      this.loadLatestOrders()
    ]).then(() => {
      wx.hideLoading()
      wx.showToast({
        title: '刷新成功',
        icon: 'success'
      })
    }).catch(err => {
      wx.hideLoading()
      wx.showToast({
        title: '刷新部分数据失败',
        icon: 'none'
      })
    })
  },

  // 页面跳转函数
  goProfile: function () {
    wx.navigateTo({
      url: '/pages/merchant_profile/merchant_profile',
    })
  },
  
  goFood: function () {
    wx.navigateTo({
      url: '/pages/dish_manage/dish_manage',
    })
  },
  
  goOrder: function () {
    wx.navigateTo({
      url: '/pages/order_manage/order_manage',
    })
  },
  
  goStatistics: function () {
    wx.navigateTo({
      url: '/pages/sales_statistics/sales_statistics',
    })
  },
  
  // 退出登录
  logout: function () {
    wx.showModal({
      title: '确认退出',
      content: '确定要退出登录吗？',
      success: (res) => {
        if (res.confirm) {
          // 清除登录信息并跳转到登录页
          app.clearLoginInfo()
        }
      }
    })
  },

  // 显示API错误提示
  showApiErrorTip: function() {
    wx.showModal({
      title: 'API连接问题',
      content: '连接服务器失败，ngrok地址可能已过期，是否更新API地址？',
      confirmText: '更新地址',
      cancelText: '稍后再说',
      success: (res) => {
        if (res.confirm) {
          // 显示API配置对话框
          app.showApiConfigDialog();
        }
      }
    });
  },
  
  // 配置API地址
  configApiUrl: function() {
    app.showApiConfigDialog();
  }
})