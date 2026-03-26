const GroupOrderService = require('../../services/GroupOrderService');
const auth = require('../../utils/auth');

Page({
  data: {
    groupOrders: [],
    page: 1,
    per_page: 10,
    hasMoreData: true,
    isLoading: false, // 用于标记是否正在进行网络请求（包括初始加载和加载更多）
    isLoadingMore: false, // 专门用于标记是否正在加载更多
    isInitialLoading: true, // 专门用于标记是否是首次进入页面的加载
    filterParams: {}, // 预留筛选参数
  },

  onLoad: function (options) {
    this.loadGroupOrders(true); // 初始加载
  },

  loadGroupOrders: async function (isRefresh = false) {
    if (this.data.isLoading && !isRefresh) return; // 如果正在加载（非刷新），则不重复执行

    this.setData({
      isLoading: true,
      isLoadingMore: !isRefresh && this.data.page > 1, // 只有page>1且非刷新时才是加载更多
      isInitialLoading: isRefresh ? true : this.data.page === 1, // 刷新或第一页时是初始加载
    });

    if (isRefresh) {
      this.setData({ page: 1, groupOrders: [], hasMoreData: true });
      wx.showNavigationBarLoading();
    }

    const params = {
      page: this.data.page,
      per_page: this.data.per_page,
      ...this.data.filterParams,
      // status: 0, // 理论上 /group_orders/nearby 默认返回的是进行中的，但如果需要显式指定，可以加上
    };

    try {
      const res = await GroupOrderService.getNearby(params);
      if (res && res.code === 200 && res.data && res.data.group_orders) {
        const newOrders = res.data.group_orders.map(order => this.processGroupOrderItem(order));
        this.setData({
          groupOrders: isRefresh ? newOrders : this.data.groupOrders.concat(newOrders),
          page: this.data.page + 1,
          hasMoreData: newOrders.length >= this.data.per_page,
        });
      } else {
        this.setData({ hasMoreData: false });
        if (res.data && res.data.group_orders && res.data.group_orders.length === 0 && this.data.page === 1) {
          // 第一页就没数据
        } else if (res.code !== 200) {
          wx.showToast({ title: res.message || '加载失败', icon: 'none' });
        }
      }
    } catch (err) {
      console.error('加载拼单列表失败', err);
      wx.showToast({ title: '加载失败，请重试', icon: 'none' });
      this.setData({ hasMoreData: false }); // 出错时也认为没有更多数据，防止无限加载
    }

    this.setData({
      isLoading: false,
      isLoadingMore: false,
      isInitialLoading: false,
    });
    if (isRefresh) {
      wx.hideNavigationBarLoading();
      wx.stopPullDownRefresh();
    }
  },

  processGroupOrderItem: function(order) {
    let peopleNeededText = order.status_text || '';
    if (!peopleNeededText && order.required_persons && order.current_persons) {
      const needed = order.required_persons - order.current_persons;
      if (needed > 0) {
        peopleNeededText = `差${needed}人`;
      } else {
        peopleNeededText = `${order.current_persons}人已拼`;
      }
    }

    const canJoin = order.can_join === true;
    const st = order.status;
    const ctaLabel = canJoin ? '去拼单' : (st === 1 ? '查看（待全员支付）' : '查看拼单');
    return {
      id: order.id,
      productName: order.main_item ? order.main_item.name : (order.merchant ? order.merchant.name + '拼单' : '未知商品'),
      productImage: order.main_item ? order.main_item.image_url : (order.merchant ? order.merchant.logo : 'https://img.yzcdn.cn/vant/cat.jpeg'),
      merchantName: order.merchant ? order.merchant.name : '未知商家',
      groupPrice: order.main_item ? (order.main_item.price !== null ? parseFloat(order.main_item.price).toFixed(2) : 'N/A') : 'N/A',
      // originalPrice: order.main_item && order.main_item.original_price ? parseFloat(order.main_item.original_price).toFixed(2) : null, // 如果有原价
      peopleNeededText: peopleNeededText,
      timeLeft: order.remaining_time > 0 ? this.formatTimeLeft(order.remaining_time) : '已结束',
      creatorName: order.creator ? order.creator.nickname : '匿名用户',
      creatorAvatar: order.creator ? order.creator.avatar : '/images/default-avatar.png',
      currentPeople: order.current_persons,
      totalPeople: order.required_persons,
      paidPersons: order.paid_persons != null ? order.paid_persons : 0,
      rawStatus: st,
      canJoin,
      ctaLabel,
    };
  },

  formatTimeLeft: function(seconds) {
    if (seconds <= 0) return '已结束';
    const d = Math.floor(seconds / (3600 * 24));
    const h = Math.floor((seconds % (3600 * 24)) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    let timeLeftString = '';
    if (d > 0) timeLeftString += `${d}天`;
    if (h > 0) timeLeftString += `${h}小时`;
    if (m > 0 && d === 0) timeLeftString += `${m}分钟`;
    if (!timeLeftString && m <=0 && h <=0 && d <= 0 && seconds > 0) timeLeftString = '即将结束'; // 不足1分钟
    if (!timeLeftString && seconds <= 0) return '已结束';
    return timeLeftString;
  },

  onPullDownRefresh: function () {
    this.loadGroupOrders(true);
  },

  onReachBottom: function () {
    if (this.data.hasMoreData && !this.data.isLoading) {
      this.loadGroupOrders();
    }
  },

  _parseItemGroupId: function (e) {
    const raw = e && e.currentTarget && e.currentTarget.dataset
      ? e.currentTarget.dataset.id
      : undefined;
    if (raw === undefined || raw === null || raw === '') return NaN;
    const n = typeof raw === 'number' ? raw : parseInt(String(raw).trim(), 10);
    return Number.isFinite(n) && n > 0 ? n : NaN;
  },

  navigateToGroupDetail: function(e) {
    const id = this._parseItemGroupId(e);
    if (!Number.isFinite(id)) {
      wx.showToast({ title: '拼单数据异常，请刷新列表', icon: 'none' });
      return;
    }
    wx.navigateTo({
      url: `/pages/groupOrderDetail/groupOrderDetail?id=${id}`
    });
  },

  handleJoinGroupOrder: function(e) {
    const id = this._parseItemGroupId(e);
    if (!Number.isFinite(id)) {
      wx.showToast({ title: '拼单数据异常，请刷新列表', icon: 'none' });
      return;
    }
    if (!auth.getUserInfo()) {
      wx.showToast({
        title: '请先登录',
        icon: 'none',
        duration: 1500,
        complete: () => {
          setTimeout(() => {
            wx.navigateTo({ url: '/pages/login/login' });
          }, 1500);
        }
      });
      return;
    }
    const raw = e && e.currentTarget && e.currentTarget.dataset
      ? e.currentTarget.dataset.canJoin
      : undefined;
    const canJoin = raw === true || raw === 'true';
    if (!canJoin) {
      wx.navigateTo({
        url: `/pages/groupOrderDetail/groupOrderDetail?id=${id}`
      });
      return;
    }
    wx.navigateTo({
      url: `/pages/groupOrderDetail/groupOrderDetail?id=${id}`
    });
  },

  gotoHomePage: function() {
    wx.switchTab({
      url: '/pages/home/home'
    });
  }
}) 