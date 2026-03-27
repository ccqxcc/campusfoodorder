// miniprogram/pages/myOrders/myOrders.js
const api = require('../../utils/api.js');
const OrderService = require('../../services/OrderService');
const util = require('../../utils/util.js'); // 假设有一个日期格式化工具

Page({
  _wsInited: false,
  _socketConnected: false,
  _wsReconnectTimer: null,
  _wsShouldRun: false,

  data: {
    currentTab: 'all', // 默认tab
    orders: [],
    isLoading: false,
    page: 1,
    per_page: 10,
    hasMoreData: true,

    // 用于映射 WXML 的 tab 到 API 请求参数
    // 后端订单 status：0 待付款，1 待接单，2 已接单(待配送)，3 已配送(配送中)，4 已完成，5 已取消
    tabToApiParams: {
      'all': {},
      'grouping': { type: 'user_pending_groups' },
      'pending_accept': { status: 1 },
      'pending_delivery': { status: 2 },
      'delivering': { status: 3 },
      'awaiting_rating': { pending_rating: 1 },
      // 已取消：个人取消、商家取消、系统/团长取消、拼单超时等，统一 status=5
      'cancelled': { status: 5 }
    }
  },
  
  onLoad: function (options) {
    let initialTab = 'all';
    let tab = options.tab;
    // 兼容旧入口：原「待配送」含待接单，现拆成待接单 / 待配送
    if (tab === 'undelivered') tab = 'pending_accept';
    if (tab === 'unpaid') tab = 'all';
    if (tab === 'completed') tab = 'cancelled';
    if (tab && this.data.tabToApiParams[tab]) {
      initialTab = tab;
    }
    this.setData({
      currentTab: initialTab,
      page: 1,
      orders: [],
      hasMoreData: true
    });
    this.loadOrders(true);

    // 启用下拉刷新
    wx.enablePullDownRefresh();
  },
  
  onShow: function () {
    this.connectUserSocket();
    // 检查是否需要刷新数据
    const pages = getCurrentPages();
    const currentPage = pages[pages.length - 1];
    if (currentPage.data.needRefresh) {
      this.refreshOrders();
      // 重置标志
      currentPage.setData({ needRefresh: false });
    }
  },

  onHide: function () {
    this.closeUserSocket();
  },

  onUnload: function () {
    this.closeUserSocket();
  },
  
  // 切换选项卡
  switchTab: function (e) {
    const newTab = e.currentTarget.dataset.tab;
    if (newTab === this.data.currentTab) {
      return;
    }
    this.setData({
      currentTab: newTab,
      page: 1,
      orders: [],
      hasMoreData: true
    });
    this.loadOrders(true);

    // 记录用户选择的 tab 以便下次打开页面时恢复
    wx.setStorageSync('orders_last_tab', newTab);
  },
  
  // 刷新订单列表
  refreshOrders: function() {
    this.setData({ 
      page: 1,
      orders: [],
      hasMoreData: true
    });
    this.loadOrders(true);
  },
  
  // 加载订单数据
  loadOrders: function (refresh = false) {
    if (this.data.isLoading || (!refresh && !this.data.hasMoreData)) {
      return;
    }
    
    this.setData({ isLoading: true });
    if (refresh) {
      wx.showLoading({ title: '加载中...' });
    }

    let apiParams = {
      page: this.data.page,
      per_page: this.data.per_page
    };

    // 添加对应 tab 的筛选参数
    const tabParams = this.data.tabToApiParams[this.data.currentTab] || {};

    if (tabParams.pending_rating === 1) {
      apiParams.pending_rating = 1;
    } else if (tabParams.rated_only === 1) {
      apiParams.rated_only = 1;
    } else if (tabParams.status instanceof Array) {
      apiParams.status = tabParams.status.join(',');
    } else if (tabParams.status !== undefined) {
      apiParams.status = tabParams.status;
    }

    // 如果是拼单中tab，则调用特定的API（未来实现）
    if (this.data.currentTab === 'grouping') {
      // TODO: 调用新的API获取用户相关的未成团的拼单列表
      // 使用 OrderService.listUserPendingGroups → GroupOrderService.listMyPending
      // 目前暂时返回空数据或提示
      // console.log("当前为 '拼单中' tab，等待后端API实现获取未成团列表。");
      // this.setData({
      //   orders: refresh ? [] : this.data.orders, // 如果是刷新，清空
      //   isLoading: false,
      //   hasMoreData: false // 假设当前没有数据
      // });
      // if (refresh) {
      //   wx.hideLoading();
      //   wx.showToast({ title: '“拼单中”列表功能开发中', icon: 'none' });
      // }
      // return; // 结束执行，不调用下面的 getOrders
      OrderService.listUserPendingGroups(apiParams).then(res => {
        if (refresh) {
          wx.hideLoading();
        }
        this.setData({ isLoading: false });
        if (res.code === 200 && res.data && res.data.group_orders) {
          // 注意：API返回的是 group_orders 字段
          const fetchedOrders = this.processOrderData(res.data.group_orders, true);
          this.setData({
            orders: refresh ? fetchedOrders : this.data.orders.concat(fetchedOrders),
            page: this.data.page + 1,
            hasMoreData: fetchedOrders.length >= this.data.per_page
          });
        } else {
          if (refresh) this.setData({ orders: [] });
          this.setData({ hasMoreData: false });
          if (res.code !== 200) {
            wx.showToast({ title: res.message || '加载失败', icon: 'none' });
          }
        }
      }).catch(err => {
        if (refresh) wx.hideLoading();
        this.setData({ isLoading: false, hasMoreData: false });
        if (refresh) this.setData({ orders: [] });
        wx.showToast({ title: '加载“拼单中”数据失败', icon: 'none' });
        console.error("加载“拼单中”数据失败", err);
      });
      return; // 确保不执行下面的常规订单加载
    }

    // 调用订单列表接口 (常规订单)
    OrderService.list(apiParams).then(res => {
      if (refresh) {
        wx.hideLoading();
      }
      
      this.setData({ isLoading: false });
      
      if (res.code === 200 && res.data && res.data.orders) {
        const fetchedOrders = this.processOrderData(res.data.orders);
        
        this.setData({
          orders: refresh ? fetchedOrders : this.data.orders.concat(fetchedOrders),
          page: this.data.page + 1,
          hasMoreData: fetchedOrders.length >= this.data.per_page
        });
      } else {
        if (refresh) this.setData({ orders: [] });
        this.setData({ hasMoreData: false });
        
        if (res.code !== 200) {
          wx.showToast({ 
            title: res.message || '加载失败', 
            icon: 'none' 
          });
        }
      }
    }).catch(err => {
      if (refresh) {
        wx.hideLoading();
      }
      
      this.setData({ 
        isLoading: false,
        hasMoreData: false
      });
      
      if (refresh) {
        this.setData({ orders: [] });
      }
      
      wx.showToast({ 
        title: '加载订单数据失败', 
        icon: 'none' 
      });
      
      console.error("加载订单数据失败", err);
    });
  },
  
  // 处理订单数据
  processOrderData: function(orders, isFromPendingGroupsApi = false) {
    return orders.map(order => {
      // 获取主要商品信息
      let mainProduct = order.items && order.items.length > 0 ? order.items[0] : {};
      
      let groupInfo = {};
      let orderId = order.id; // 默认使用订单ID
      let orderNo = order.order_no;
      let createdAt = order.created_at;
      let effectiveStatus = order.status; // 用于决定状态文本的status

      if (isFromPendingGroupsApi) {
        // 处理来自 /user/group_orders/pending 的数据
        mainProduct = order.items && order.items.length > 0 ? order.items[0] : {};
        groupInfo = {
          isGroupOrder: true,
          isPendingGroup: true, // 标记为未成团
          groupOrderId: order.id, // 拼单ID
          groupSize: order.required_persons || '?',
          currentGroupSize: order.current_persons || '?',
          creatorNickname: order.creator ? order.creator.nickname : '发起人',
          deadlineFormatted: order.deadline ? util.formatTime(new Date(order.deadline), 'MM-dd hh:mm截止') : ''
          // userRoleInGroup: order.user_role_in_group // 如果需要，可以添加
        };
        orderId = order.id; // 拼单列表项的ID就是拼单ID
        orderNo = null; // 未成团拼单通常没有常规订单号
        createdAt = order.created_at;
        // effectiveStatus 使用拼单本身的 status 来生成特有的状态文本
        // effectiveStatus = order.status; // 这个status是拼单活动的状态 (e.g., 0 for pending)
      } else {
        // 处理来自 /orders 的常规订单数据
        if (order.is_group_order && order.group_order_info) { 
          groupInfo = {
            isGroupOrder: true,
            groupOrderId: order.group_order_info.id,
            groupSize: order.group_order_info.required_persons || '?',
            currentGroupSize: order.group_order_info.current_persons || '?',
            groupStatusText: this.getGroupOrderStatusText(order.group_order_info.status)
          };
        }
      }
      
      return {
        // ...order, // 保留原始订单信息，但下面会显式选择字段
        id: orderId,
        order_no: orderNo,
        status: order.status, // 保留原始status, order.status是订单本身的，或拼单活动本身的
        merchantName: order.merchant ? order.merchant.name : '未知店铺',
        productImage: mainProduct.food_image || mainProduct.image_url || mainProduct.pic_url || mainProduct.image || 'https://img.yzcdn.cn/vant/cat.jpeg', // 兼容多种可能的图片字段名
        productName: mainProduct.food_name || mainProduct.name || '商品信息缺失',
        price: mainProduct.price || 0, 
        quantity: mainProduct.quantity || (order.items_count || 1), // items_count用于常规订单
        totalPrice: order.total_price || (isFromPendingGroupsApi ? (mainProduct.price * mainProduct.quantity) : 0), // 未成团拼单可能没有total_price，简单计算
        statusText: this.getOrderStatusText(order, isFromPendingGroupsApi), 
        orderType: groupInfo.isGroupOrder ? 'group' : 'normal',
        created_at_formatted: createdAt ? util.formatTime(new Date(createdAt), 'yyyy-MM-dd hh:mm') : (groupInfo.deadlineFormatted || ''),
        is_rated: !!order.is_rated,
        group_order_id: order.group_order_id,
        // 传递原始对象的部分，方便调试或特定逻辑使用
        originalOrderData: order, 
        ...groupInfo
      };
    });
  },
  
  // 获取拼单本身的成团状态文本 (用于已成团的拼单的 group_order_info.status)
  getGroupOrderStatusText: function(groupStatus) {
    // 与后端 GroupOrder：0 拼单中 1 已满员 2 已完成 3 已取消
    switch (groupStatus) {
      case 0: return '（拼单中）';
      case 1: return '（已满员）';
      case 2: return '（已成单）';
      case 3: return '（已取消）';
      default: return '（状态未知）';
    }
  },
  
  // 获取订单状态文本 (针对列表中的每个订单项，它可能是普通订单，也可能是已成团拼单的个人订单部分)
  getOrderStatusText: function(order, isFromPendingGroupsApi = false) {
    // 如果是专门的"拼单中"（未成团）的tab，并且数据是直接的拼单列表
    // if (this.data.currentTab === 'grouping' && order.is_pending_group_order) { 
    //   return '差' + (order.required_persons - order.current_persons) + '人成团';
    // }
    if (isFromPendingGroupsApi) {
      if (order.status === 0) { // 假设 0 是进行中/未成团
        const needed = (order.required_persons || 0) - (order.current_persons || 0);
        // 人数已满但仍出现在「拼单中」多为后端尚未完成转单，引导下拉刷新
        return needed > 0 ? `差${needed}人成团` : '已满员，正在生成订单…';
      } else {
        return order.status_text || '状态异常'; // 使用后端提供的status_text
      }
    }

    // 对于 /orders 接口返回的订单 (status: 0:待支付, 1:待接单, 2:已接单, 3:已配送, 4:已完成, 5:已取消)
    // order.group_order_info.status 是拼单活动本身的状态
    if (order.is_group_order && order.group_order_info) {
      if (order.group_order_info.status === 3) return '拼单已取消';
      // 拼单活动已完成(2)时个人单仍走下方订单 status 文案
    }
    
    // 与商家端：待接单(1)→已接单(2)→已配送(3)→用户确认后已完成(4)
    switch (order.status) {
      case 0: return '待付款';
      case 1: return '待接单';
      case 2: return '待配送';
      case 3: return '配送中';
      case 4: return order.is_rated ? '已完成' : '待评价';
      case 5: return '已取消';
      default: return '状态未知';
    }
  },
  
  // 上拉加载更多
  onReachBottom: function () {
    if (this.data.hasMoreData && !this.data.isLoading) {
      this.loadOrders();
    }
  },
  
  // 下拉刷新
  onPullDownRefresh: function () {
    this.refreshOrders();
    wx.stopPullDownRefresh();
  },
  
  // 跳转到订单详情
  navigateToOrderDetail: function (e) {
    const orderId = e.currentTarget.dataset.orderId;
    const orderType = e.currentTarget.dataset.orderType;
    const groupOrderId = e.currentTarget.dataset.groupOrderId;
    
    let url = '';
    
    // 根据订单类型跳转到不同页面
    if (orderType === 'group' && groupOrderId) {
      url = `/pages/groupOrderDetail/groupOrderDetail?id=${groupOrderId}`;
    } else {
      // 跳转普通订单详情页
      url = `/pages/orderDetail/orderDetail?id=${orderId}`; 
      // 需要创建订单详情页
    }
    
    wx.navigateTo({ url });
  },
  
  // 跳转到支付页面
  navigateToPayment: function(e) {
    const orderId = e.currentTarget.dataset.orderId;
    const order = this.data.orders.find(o => o.id === orderId);
    
    if (order) {
      wx.navigateTo({ 
        url: `/pages/payment/payment?orderId=${orderId}&amount=${order.totalPrice}` 
      });
    } else {
      wx.showToast({ 
        title: '订单信息错误', 
        icon: 'none' 
      });
    }
  },

  // 用户确认收到（已配送 -> 已完成）
  confirmReceive: function(e) {
    const orderId = e.currentTarget.dataset.orderId;
    wx.showModal({
      title: '确认收到',
      content: '确认已收到该订单吗？确认后订单将变为“已完成”。',
      confirmColor: '#07c160',
      success: (res) => {
        if (!res.confirm) return;
        wx.showLoading({ title: '提交中...' });
        OrderService.confirm(orderId).then(resp => {
          wx.hideLoading();
          if (resp && resp.code === 200) {
            wx.showToast({ title: '已确认收到', icon: 'success' });
            this.refreshOrders();
          } else {
            wx.showToast({
              title: (resp && resp.message) ? resp.message : '确认失败',
              icon: 'none'
            });
          }
        }).catch(err => {
          wx.hideLoading();
          wx.showToast({ title: '确认失败，请重试', icon: 'none' });
          console.error('确认收到失败', err);
        });
      }
    });
  },
  
  // 分享拼单订单
  shareOrder: function(e) {
    const orderId = e.currentTarget.dataset.orderId;
    const order = this.data.orders.find(o => o.id === orderId);
    
    if (order && order.is_group_order) {
      wx.showShareMenu({
        withShareTicket: true,
        menus: ['shareAppMessage']
      });
    } else {
      wx.showToast({ 
        title: '分享失败，订单信息有误', 
        icon: 'none' 
      });
    }
  },
  
  // 评价订单
  rateOrder: function(e) {
    const orderId = e.currentTarget.dataset.orderId;
    
    // 如果有评价页面，跳转到评价页面
    // wx.navigateTo({ url: `/pages/rateOrder/rateOrder?orderId=${orderId}` });
    
    // 暂时显示提示
    wx.showToast({ 
      title: '评价功能开发中', 
      icon: 'none' 
    });
  },

  // 删除订单（仅限已取消的订单）
  deleteOrder: function(e) {
    const orderId = e.currentTarget.dataset.orderId;
    
    wx.showModal({
      title: '确认删除',
      content: '确定要删除该订单记录吗？删除后无法恢复',
      confirmColor: '#07c160',
      success: (res) => {
        if (res.confirm) {
          // 调用删除订单API
          OrderService.removeRecord(orderId).then(res => {
            if (res.code === 200) {
              // 更新列表，移除已删除订单
              this.setData({
                orders: this.data.orders.filter(order => order.id !== orderId)
              });
              
              wx.showToast({
                title: '删除成功',
                icon: 'success'
              });
            } else {
              wx.showToast({
                title: res.message || '删除失败',
                icon: 'none'
              });
            }
          }).catch(err => {
            wx.showToast({
              title: '删除订单失败',
              icon: 'none'
            });
            console.error('删除订单失败', err);
          });
        }
      }
    });
  },
  
  // 跳转到首页
  navigateToHome: function() {
    wx.switchTab({ url: '/pages/home/home' });
  },
  
  // 分享
  onShareAppMessage: function (res) {
    if (res.from === 'button') { 
      const orderId = res.target.dataset.orderId;
      const orderToShare = this.data.orders.find(o => o.id === orderId);
      
      if (orderToShare && orderToShare.is_group_order) {
        // 获取分享图片，优先使用商品图片
        const imageUrl = orderToShare.productImage || '/images/share-default.png';
        
        return {
          title: `来和我一起拼购${orderToShare.merchantName}的美食吧！`,
          path: `/pages/groupOrderDetail/groupOrderDetail?id=${orderToShare.group_order_id}&share=1`,
          imageUrl: imageUrl
        };
      }
    }
    
    // 默认分享
    return {
      title: '我的订单',
      path: '/pages/myOrders/myOrders'
    };
  },

  // ========= 用户端 WebSocket 订阅 =========
  connectUserSocket: function () {
    if (this._wsInited && this._socketConnected) return;

    const token = wx.getStorageSync('token');
    if (!token) return;

    // 从 api BASE_URL 推导 ws 地址（去掉末尾 /api）
    const baseUrl = (api.getBaseUrl && api.getBaseUrl()) || '';
    if (!baseUrl) return;
    let wsBaseUrl = baseUrl.replace(/\/api\/?$/, '');
    wsBaseUrl = wsBaseUrl.replace(/^https/, 'wss').replace(/^http/, 'ws').replace(/\/$/, '');
    const url = `${wsBaseUrl}/ws/user?token=${encodeURIComponent(token)}`;

    this._wsShouldRun = true;
    this._wsInited = true;

    try {
      wx.connectSocket({ url });
    } catch (e) {
      this._wsInited = false;
      return;
    }

    wx.onSocketOpen(() => {
      this._socketConnected = true;
    });

    wx.onSocketMessage((msg) => {
      try {
        const payload = typeof msg.data === 'string' ? JSON.parse(msg.data) : msg.data;
        const event = payload && payload.event;
        const data = payload && payload.data;
        if (event === 'group_order_expired') {
          wx.showToast({
            title: (data && data.message) ? String(data.message).slice(0, 36) : '拼单已超时取消',
            icon: 'none',
            duration: 3000
          });
          this.refreshOrders();
          return;
        }
        if (event !== 'order_status_changed' || !data || data.order_id == null) return;

        const targetId = String(data.order_id);
        const nextOrders = (this.data.orders || []).map(o => {
          if (String(o.id) !== targetId) return o;
          return {
            ...o,
            status: data.status,
            statusText: data.status_text || this.getOrderStatusText({ ...o, status: data.status })
          };
        });
        this.setData({ orders: nextOrders });
      } catch (e) {
        // ignore parse/format errors
      }
    });

    wx.onSocketClose(() => {
      this._socketConnected = false;
      this._wsInited = false;
      if (!this._wsShouldRun) return;
      if (this._wsReconnectTimer) clearTimeout(this._wsReconnectTimer);
      this._wsReconnectTimer = setTimeout(() => {
        this.connectUserSocket();
      }, 3000);
    });

    wx.onSocketError(() => {
      this._socketConnected = false;
      this._wsInited = false;
      try { wx.closeSocket(); } catch (e) {}
    });
  },

  closeUserSocket: function () {
    this._wsShouldRun = false;
    if (this._wsReconnectTimer) {
      clearTimeout(this._wsReconnectTimer);
      this._wsReconnectTimer = null;
    }
    this._socketConnected = false;
    this._wsInited = false;
    try { wx.closeSocket(); } catch (e) {}
  }
})