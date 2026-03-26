const app = getApp()
const OrderService = require('../../services/OrderService')

Page({
  data: {
    loading: true,
    error: null,
    orderList: [],
    // 缓存：一次拉取“所有状态”的订单，用于本页状态 Tab 的本地筛选
    orderListAll: [],
    activeStatus: '', // 空为全部, 1:待接单, 2:已接单, 3:已配送, 4:已完成, 5:已取消
    statusOptions: [
      { value: '', text: '全部' },
      { value: '1', text: '待接单' }, // 后端: 1=待接单
      { value: '2', text: '已接单' }, // 后端: 2=已接单
      { value: '3', text: '已配送' }, // 后端: 3=已配送
      { value: '4', text: '已完成' }, // 后端: 4=已完成
      { value: '5', text: '已取消' }  // 后端: 5=已取消
    ],
    dateStart: '',
    dateEnd: '',
    page: 1,
    perPage: 10,
    totalOrders: 0, // Changed from total to totalOrders for clarity
    hasMore: false,
    loadingMore: false,
    /** 从首页「处理」带入：高亮并滚动到该订单 */
    focusOrderId: null,
    scrollIntoView: '',
    /** 仅在为 true 时绑定 scroll-top，避免普通浏览时锁死滚动位置 */
    listScrollControlled: false,
    listScrollTop: 0,
    /** 首屏拉取加大 per_page，便于一次加载到目标订单 */
    _pendingFocusBoost: false
  },

  // WebSocket：商家端订阅订单状态变化
  _wsInited: false,
  _socketConnected: false,
  _wsReconnectTimer: null,
  // 用于区分“页面关闭导致的主动断开” vs “异常导致的断开”
  _wsShouldRun: false,
  _wsListenerId: null,
  _loadingCount: 0,
  /** 列表当前 scrollTop，供 scroll-top 微调时避免同值不生效 */
  _ordersScrollTop: 0,

  onLoad: function (options) {
    const now = new Date();
    const end = this.formatDate(now);
    const start = new Date();
    start.setDate(start.getDate() - 7); // Default to last 7 days
    const weekAgo = this.formatDate(start);

    const patch = {
      dateStart: weekAgo,
      dateEnd: end
    };
    if (options.status !== undefined && options.status !== null && String(options.status) !== '') {
      patch.activeStatus = String(options.status);
    }
    if (options.focusOrderId) {
      const fid = parseInt(options.focusOrderId, 10);
      patch.focusOrderId = Number.isNaN(fid) ? options.focusOrderId : fid;
      patch._pendingFocusBoost = true;
    }

    this._scrollFocusAttempts = 0;
    this.setData(patch);
    this.loadOrders();
  },

  onShow: function () {
    this.connectMerchantSocket();
    if (wx.getStorageSync('token')) {
      this.loadOrders(false);
    }
  },

  onHide: function () {
    this.clearAllLoading();
    this.closeMerchantSocket();
  },

  onUnload: function () {
    this.clearAllLoading();
    this.closeMerchantSocket();
  },
  
  formatDate(date) {
    const year = date.getFullYear();
    const month = (date.getMonth() + 1).toString().padStart(2, '0');
    const day = date.getDate().toString().padStart(2, '0');
    return `${year}-${month}-${day}`;
  },

  loadOrders: function (isLoadMore = false) {
    if (isLoadMore) {
      if (this.data.loadingMore || !this.data.hasMore) return; // Prevent multiple loads
      this.setData({ loadingMore: true });
    } else {
      // 重置 totalOrders，避免切换 Tab 时短暂沿用上一筛选的总数造成误解
      this.setData({
        loading: true,
        error: null,
        page: 1,
        orderListAll: [],
        orderList: [],
        totalOrders: 0,
        hasMore: false
      });
    }
    
    const currentPage = isLoadMore ? this.data.page + 1 : 1;

    let requestPerPage = this.data.perPage;
    if (!isLoadMore && this.data.focusOrderId && this.data._pendingFocusBoost) {
      requestPerPage = Math.max(this.data.perPage, 200);
      this.setData({ _pendingFocusBoost: false });
    } else if (isLoadMore && this.data.focusOrderId) {
      // 定位模式下加大每页，减少「连点加载」次数
      requestPerPage = Math.max(this.data.perPage, 80);
    }

    const params = {
      page: currentPage,
      per_page: requestPerPage
    };

    // 状态 Tab：必须带 status 请求后端分页，不能再只拉「最新一页全部订单」再本地筛选。
    // 否则「待接单」等状态若不在当前页 10 条内，会与首页概览/最新订单数量不一致（显示空列表）。
    const tab = this.data.activeStatus;
    if (tab !== '' && tab !== undefined && tab !== null) {
      const s = parseInt(tab, 10);
      if (!isNaN(s)) {
        params.status = s;
      }
    }

    // start_date/end_date：后端若未实现则忽略；保留参数便于后续扩展
    if (this.data.dateStart) {
      params.start_date = this.data.dateStart; // Changed to snake_case if backend prefers
    }
    if (this.data.dateEnd) {
      params.end_date = this.data.dateEnd;   // Changed to snake_case if backend prefers
    }
    
    OrderService.list(params)
    .then(response => { // Assuming request.js resolves with { code, message, data }
      if (response && response.code === 200 && response.data) {
        const apiData = response.data; // This is { orders, total, page, per_page }
        const newOrders = apiData.orders || [];
        
        const nextAll = isLoadMore
          ? [...(this.data.orderListAll || []), ...newOrders]
          : newOrders;

        const total = apiData.total || 0;
        const hasMore = nextAll.length < total;

        this.setData({
          orderListAll: nextAll,
          orderList: nextAll,
          page: currentPage, // API response might have its own page, but we track request page
          totalOrders: total,
          hasMore,
          loading: false,
          loadingMore: false
        }, () => this._afterOrdersLoadedTryFocus());
      } else {
        throw new Error((response && response.message) || '加载订单数据格式错误');
      }
    })
    .catch(err => {
      this.setData({
        error: (err && err.message) ? err.message : '加载订单失败',
        loading: false,
        loadingMore: false,
        // 避免失败后仍展示上一轮缓存的 orderList
        orderList: isLoadMore ? this.data.orderList : [],
        orderListAll: isLoadMore ? this.data.orderListAll : [],
        hasMore: false
      });
      console.error('加载订单失败', err);
    });
  },

  filterByStatus: function (e) {
    const status = e.currentTarget.dataset.status;
    this.setData({
      activeStatus: status,
      focusOrderId: null,
      scrollIntoView: '',
      listScrollControlled: false,
      listScrollTop: 0
    }, () => {
      this.loadOrders(false);
    });
  },
  
  onDateStartChange(e) {
    this.setData({
      dateStart: e.detail.value,
      focusOrderId: null,
      scrollIntoView: '',
      listScrollControlled: false,
      listScrollTop: 0
    }, () => {
      this.loadOrders();
    });
  },
  
  onDateEndChange(e) {
    this.setData({
      dateEnd: e.detail.value,
      focusOrderId: null,
      scrollIntoView: '',
      listScrollControlled: false,
      listScrollTop: 0
    }, () => {
      this.loadOrders();
    });
  },

  onOrderListScroll: function (e) {
    if (e && e.detail && typeof e.detail.scrollTop === 'number') {
      this._ordersScrollTop = e.detail.scrollTop;
    }
  },

  /**
   * 将目标订单滚入可视区域：先 scroll-into-view，再以节点位置计算 scroll-top 兜底（避免靠后项未滚入可视区）。
   */
  _scrollToFocusOrder: function (fid) {
    if (fid == null || fid === '') return;
    const anchor = `order-${fid}`;
    setTimeout(() => {
      this.setData({ scrollIntoView: '' });
      wx.nextTick(() => this.setData({ scrollIntoView: anchor }));
    }, 80);

    const applyScrollTop = () => {
      this.setData({ scrollIntoView: '', listScrollControlled: true });
      const q = wx.createSelectorQuery().in(this);
      q.select(`#${anchor}`).boundingClientRect();
      q.select('.orders-scroll-area').boundingClientRect();
      q.select('.orders-scroll-area').scrollOffset();
      q.exec((res) => {
        if (!res || !res[0] || !res[1]) return;
        const el = res[0];
        const wrap = res[1];
        const off = res[2] || {};
        if (!el || el.height == null || el.width == null) return;
        const st = typeof off.scrollTop === 'number' ? off.scrollTop : this._ordersScrollTop || 0;
        const delta = el.top - wrap.top;
        let next = Math.round(st + delta - 16);
        if (next < 0) next = 0;
        const prev = this._ordersScrollTop || 0;
        this.setData({ listScrollTop: prev === next ? next + 0.01 : next });
        setTimeout(() => this.setData({ listScrollTop: next }), 50);
      });
    };
    setTimeout(applyScrollTop, 320);
    setTimeout(applyScrollTop, 620);
  },

  /** 列表加载完成后：滚动到 focusOrderId；未命中则自动继续分页直至找到或无更多 */
  _afterOrdersLoadedTryFocus: function () {
    const fid = this.data.focusOrderId;
    if (fid == null || fid === '') return;

    const nextAll = this.data.orderListAll || [];
    const found = nextAll.some(o => String(o.id) === String(fid));
    if (found) {
      wx.nextTick(() => this._scrollToFocusOrder(fid));
      return;
    }
    const maxAttempts = 25;
    if (this.data.hasMore && !this.data.loadingMore && (this._scrollFocusAttempts || 0) < maxAttempts) {
      this._scrollFocusAttempts = (this._scrollFocusAttempts || 0) + 1;
      this.loadOrders(true);
    }
  },

  onScrollToLower: function() { // For WXML: bindscrolltolower="onScrollToLower"
    if (this.data.hasMore && !this.data.loadingMore) {
      console.log('Scroll to lower, loading more orders...');
      this.loadOrders(true);
    }
  },

  // Helper to get status text based on API status codes
  getStatusText: function(status) {
    switch (parseInt(status, 10)) {
      case 0: return '待支付';
      case 1: return '待接单';
      case 2: return '已接单';
      case 3: return '已配送';
      case 4: return '已完成';
      case 5: return '已取消';
      default: return '未知状态';
    }
  },

  // 本地根据 activeStatus 更新 orderList（不请求后端）
  applyLocalStatusFilter: function () {
    const all = this.data.orderListAll || [];
    const status = this.data.activeStatus;

    if (status === '') {
      this.setData({ orderList: all });
      return;
    }

    const statusInt = parseInt(status, 10);
    const filtered = all.filter(o => parseInt(o.status, 10) === statusInt);
    this.setData({ orderList: filtered });
  },

  // Modified action handlers to update status_text
  beginLoading: function(title = '处理中...') {
    this._loadingCount = (this._loadingCount || 0) + 1;
    wx.showLoading({ title, mask: true });
  },

  endLoading: function() {
    this._loadingCount = Math.max((this._loadingCount || 1) - 1, 0);
    if (this._loadingCount === 0) {
      try { wx.hideLoading(); } catch (e) {}
    }
  },

  clearAllLoading: function() {
    this._loadingCount = 0;
    try { wx.hideLoading(); } catch (e) {}
  },

  acceptOrder: function (e) {
    const orderId = e.currentTarget.dataset.id;
    this.beginLoading('处理中...');
    OrderService.accept(orderId)
    .then(response => { // Expect {code, message, data: {order_id, status, status_text}}
      if (response && response.code === 200 && response.data) {
        wx.showToast({ title: '接单成功', icon: 'success' });
        // 通知商家主页 onShow 刷新今日概览/最新订单
        const appInstance = getApp && getApp()
        if (appInstance && appInstance.globalData) {
          appInstance.globalData.needRefresh = true
        }
        const updatedOrderData = response.data;
        const nextAll = (this.data.orderListAll || []).map(order => {
          if (String(order.id) === String(orderId)) {
            return {
              ...order,
              status: updatedOrderData.status,
              status_text: updatedOrderData.status_text || this.getStatusText(updatedOrderData.status)
            };
          }
          return order;
        });
        this.setData({ orderListAll: nextAll }, () => this.applyLocalStatusFilter());
      } else {
        throw new Error((response && response.message) || '接单操作失败');
      }
    })
    .catch(err => {
      wx.showToast({ title: (err && err.message) ? err.message : '接单失败', icon: 'none' });
    })
    .finally(() => {
      this.endLoading();
    });
  },
  
  completeOrder: function (e) {
    const orderId = e.currentTarget.dataset.id;
    this.beginLoading('处理中...');
    OrderService.complete(orderId)
    .then(response => {
      if (response && response.code === 200 && response.data) {
        wx.showToast({ title: '已标记配送', icon: 'success' });
        // 通知商家主页 onShow 刷新今日概览/最新订单
        const appInstance = getApp && getApp()
        if (appInstance && appInstance.globalData) {
          appInstance.globalData.needRefresh = true
        }
        const updatedOrderData = response.data;
        const nextAll = (this.data.orderListAll || []).map(order => {
          if (String(order.id) === String(orderId)) {
            return {
              ...order,
              status: updatedOrderData.status,
              status_text: updatedOrderData.status_text || this.getStatusText(updatedOrderData.status)
            };
          }
          return order;
        });
        this.setData({ orderListAll: nextAll }, () => this.applyLocalStatusFilter());
      } else {
        throw new Error((response && response.message) || '完成订单操作失败');
      }
    })
    .catch(err => {
      wx.showToast({ title: (err && err.message) ? err.message : '操作失败', icon: 'none' });
    })
    .finally(() => {
      this.endLoading();
    });
  },
  
  rejectOrderWithReason: function(orderId, reason) {
    this.beginLoading('提交中...');
    OrderService.reject(orderId, reason)
    .then(response => {
      if (response && response.code === 200 && response.data) {
        wx.showToast({ title: '订单已拒绝', icon: 'success' });
        // 通知商家主页 onShow 刷新今日概览/最新订单
        const appInstance = getApp && getApp()
        if (appInstance && appInstance.globalData) {
          appInstance.globalData.needRefresh = true
        }
        const updatedOrderData = response.data;
        const nextAll = (this.data.orderListAll || []).map(order => {
          if (String(order.id) === String(orderId)) {
            return {
              ...order,
              status: updatedOrderData.status,
              status_text: updatedOrderData.status_text || this.getStatusText(updatedOrderData.status),
              reason: updatedOrderData.reason // if backend returns it
            };
          }
          return order;
        });
        this.setData({ orderListAll: nextAll }, () => this.applyLocalStatusFilter());
      } else {
        throw new Error((response && response.message) || '拒绝订单操作失败');
      }
    })
    .catch(err => {
      wx.showToast({ title: (err && err.message) ? err.message : '操作失败', icon: 'none' });
    })
    .finally(() => {
      this.endLoading();
    });
  },

  rejectOrder: function (e) {
    const orderId = e.currentTarget.dataset.id;
    wx.showModal({
      title: '拒绝订单',
      editable: true,
      placeholderText: '请输入拒绝原因 (可选)',
      success: (res) => {
        if (res.confirm) {
          this.rejectOrderWithReason(orderId, res.content);
        }
      }
    });
  },

  viewOrderDetail: function (e) {
    const orderId = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/order_detail/order_detail?id=${orderId}`
    });
  },

  // ======================
  // WebSocket 推送：只更新本地缓存字段
  // ======================
  connectMerchantSocket: function () {
    const appInstance = getApp && getApp()
    if (!appInstance || !appInstance.ensureMerchantWsConnected) return

    if (!this._wsListenerId) {
      this._wsListenerId = appInstance.addMerchantWsListener((payload) => {
        const event = payload && payload.event
        const data = payload && payload.data

        if (event === 'order_status_changed' && data && data.order_id != null) {
          const updatedId = String(data.order_id)
          const updatedStatus = data.status
          const updatedStatusText = data.status_text

          const nextAll = (this.data.orderListAll || []).map(order => {
            if (String(order.id) === updatedId) {
              return {
                ...order,
                status: updatedStatus,
                status_text: updatedStatusText || this.getStatusText(updatedStatus)
              }
            }
            return order
          })

          this.setData({ orderListAll: nextAll }, () => this.applyLocalStatusFilter())
          return
        }

        if (event === 'order_created' && data) {
          const incomingOrder = data.order || data
          if (incomingOrder && incomingOrder.id != null) {
            const newId = String(incomingOrder.id)

            const normalized = {
              ...incomingOrder,
              id: incomingOrder.id,
              status: incomingOrder.status,
              status_text: incomingOrder.status_text || this.getStatusText(incomingOrder.status),
              user_info: incomingOrder.user_info || { nickname: '未知用户', phone: '' },
              created_at: incomingOrder.created_at || incomingOrder.create_time || '',
              total_price: incomingOrder.total_price,
            }

            const exists = (this.data.orderListAll || []).some(o => String(o.id) === newId)
            let nextAll
            if (exists) {
              nextAll = (this.data.orderListAll || []).map(o => {
                if (String(o.id) === newId) return normalized
                return o
              })
            } else {
              nextAll = [normalized, ...(this.data.orderListAll || [])]
            }

            this.setData({ orderListAll: nextAll }, () => this.applyLocalStatusFilter())
          }
        }

        // 拼单成团 finalize 后会推 order_stats_changed；与列表字段不完全一致时，直接拉接口最稳
        if (event === 'order_stats_changed') {
          this.loadOrders(false)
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
  }
})