// miniprogram/pages/home/home.js
const api = require('../../utils/api');
const auth = require('../../utils/auth');
const MerchantService = require('../../services/MerchantService');
const OrderService = require('../../services/OrderService');
const GroupOrderService = require('../../services/GroupOrderService');

Page({
  _homeWsInited: false,
  _homeSocketConnected: false,
  _homeWsReconnectTimer: null,
  _homeWsShouldRun: false,

  data: {
    // 轮播图数据
    banners: [],

    // 分类导航
    categories: [],

    // 推荐商家
    recommendMerchants: [],

    // 最近购买过的商家（最多 2 家，需登录）
    recentMerchants: [],

    // 热门拼单
    hotGroupOrders: [],

    // 加载状态
    isLoading: true,
    isRefreshing: false,

    // 返回顶部按钮显示状态
    showBackToTop: false,

    // 标记后端连接成功
    isBackendConnected: false,
    isUserLoggedIn: false, // 新增：用户登录状态
    lastLoginStatus: false, // 添加一个变量记录上次的登录状态
    orderCount: {
      grouping: 0,
      pending_accept: 0,
      pending_delivery: 0,
      delivering: 0,
      awaiting_rating: 0,
      cancelled: 0,
      unpaid: 0
    },

    // 自动刷新相关
    fastRefreshTimer: null,    // 快速刷新定时器
    fullRefreshTimer: null,    // 完整刷新定时器
    trackedGroupOrderIds: [],  // 追踪的拼单ID列表
    lastRefreshTime: null,     // 最后完整刷新时间
    lastStatusUpdateTime: null, // 最后状态更新时间
  },

  // 获取不带 /api 的后端根地址
  getBackendBaseUrl: function() {
    const full = (api.getBaseUrl && api.getBaseUrl()) || '';
    return typeof full === 'string' ? full.replace(/\/api\/?$/, '') : '';
  },

  // 规范化图片地址（相对路径 -> 绝对路径）
  normalizeImageUrl: function(rawUrl) {
    if (!rawUrl || typeof rawUrl !== 'string') return '';
    if (rawUrl.startsWith('wxfile://') || rawUrl.startsWith('http://') || rawUrl.startsWith('https://')) {
      return rawUrl;
    }
    if (rawUrl.startsWith('/')) {
      const base = this.getBackendBaseUrl();
      return base ? `${base}${rawUrl}` : rawUrl;
    }
    return rawUrl;
  },

  // 小程序不支持 http 图片直出，下载后用临时路径渲染
  toSafeImagePath: function(rawUrl, fallback = '') {
    return new Promise((resolve) => {
      const normalized = this.normalizeImageUrl(rawUrl);
      if (!normalized) {
        resolve(fallback);
        return;
      }
      if (normalized.startsWith('https://') || normalized.startsWith('wxfile://')) {
        resolve(normalized);
        return;
      }
      if (normalized.startsWith('http://')) {
        wx.downloadFile({
          url: normalized,
          success: (res) => {
            if (res && res.statusCode === 200 && res.tempFilePath) {
              resolve(res.tempFilePath);
            } else {
              resolve(fallback || '');
            }
          },
          fail: () => resolve(fallback || '')
        });
        return;
      }
      resolve(normalized);
    });
  },

  onLoad: function() {
    this.initPageData();
    // 记录初始登录状态
    this.setData({
      lastLoginStatus: !!auth.getUserInfo()
    });
  },

  // 页面显示时
  onShow: function() {
    // 获取当前登录状态
    const currentLoginStatus = !!auth.getUserInfo();

    // 如果登录状态发生变化（未登录->已登录或已登录->未登录）
    // 或者应用程序刚刚启动且用户已登录，重新获取完整数据
    if (currentLoginStatus !== this.data.lastLoginStatus ||
        (currentLoginStatus && !this.data.isBackendConnected && !this.data.isLoading)) {
      console.log('登录状态变化或需要重新获取数据，刷新首页数据');
      this.initPageData();
    } else {
      // 否则，只更新热门拼单数据
      // 这确保每次回到首页都能看到最新的拼单数据
      console.log('页面显示，更新热门拼单数据');

      // 如果有拼单数据，先尝试快速更新状态
      if (this.data.hotGroupOrders && this.data.hotGroupOrders.length > 0) {
        this.updateGroupOrderStatus();
      }

      // 然后获取完整的拼单列表（可能有新的拼单）
      this.loadHotGroupOrders();
    }

    // 更新登录状态
    this.setData({
      isUserLoggedIn: currentLoginStatus,
      lastLoginStatus: currentLoginStatus
    });

    // 首页显示“我的订单”快捷统计
    if (currentLoginStatus) {
      this.loadOrderCount();
      this.loadRecentMerchants();
      this.connectHomeUserSocket();
    } else {
      this.closeHomeUserSocket();
      this.setData({
        orderCount: { grouping: 0, pending_accept: 0, pending_delivery: 0, delivering: 0, awaiting_rating: 0, cancelled: 0, unpaid: 0 },
        recentMerchants: []
      });
    }

    // 启动自动刷新
    this.startAutoRefresh();
  },

  // 加载订单统计（首页“我的订单”卡片）
  loadOrderCount: async function() {
    try {
      const res = await OrderService.getCount();
      if (res && res.code === 200 && res.data) {
        this.setData({
          orderCount: {
            grouping: res.data.grouping || 0,
            pending_accept: res.data.pending_accept || 0,
            pending_delivery: res.data.pending_delivery || 0,
            delivering: res.data.delivering || 0,
            awaiting_rating: res.data.awaiting_rating || 0,
            cancelled: res.data.cancelled || 0,
            unpaid: res.data.unpaid || 0
          }
        });
      }
    } catch (e) {
      // 不打断首页主流程
      console.warn('首页加载订单统计失败', e);
    }
  },

  // 页面隐藏时
  onHide: function() {
    this.closeHomeUserSocket();
    // 停止自动刷新
    this.stopAutoRefresh();
  },

  // 页面卸载时
  onUnload: function() {
    this.closeHomeUserSocket();
    // 停止自动刷新
    this.stopAutoRefresh();
  },

  // 监听页面滚动
  onPageScroll: function(e) {
    // 当滚动超过一定高度时显示返回顶部按钮
    if (e.scrollTop > 300 && !this.data.showBackToTop) {
      this.setData({
        showBackToTop: true
      });
    } else if (e.scrollTop <= 300 && this.data.showBackToTop) {
      this.setData({
        showBackToTop: false
      });
    }
  },

  // 返回顶部
  backToTop: function() {
    wx.pageScrollTo({
      scrollTop: 0,
      duration: 300
    });
  },

  // 下拉刷新
  onPullDownRefresh: function() {
    this.setData({
      isRefreshing: true
    });
    this.initPageData().then(() => {
      wx.stopPullDownRefresh();
      this.setData({
        isRefreshing: false
      });
    }).catch(() => {
      wx.stopPullDownRefresh();
      this.setData({
        isRefreshing: false
      });
    });
  },

  // 初始化页面数据
  initPageData: async function() {
    try {
      this.setData({
        isLoading: true
      });

      // 同时加载所有数据
      await Promise.all([
        this.loadBanners(),
        this.loadCategories(),
        this.loadRecommendMerchants(),
        this.loadRecentMerchants(),
        this.loadHotGroupOrders()
      ]);

      // 检查用户登录状态
      const isUserLoggedIn = !!auth.getUserInfo();

      this.setData({
        isLoading: false,
        isUserLoggedIn,
        lastLoginStatus: isUserLoggedIn
      });

      // 显示后端连接成功提示，仅在开发环境下显示
      if (this.data.isBackendConnected) {
        wx.showToast({
          title: '后端连接成功',
          icon: 'success',
          duration: 2000
        });
      }
    } catch (error) {
      console.error('加载首页数据失败', error);
      wx.showToast({
        title: '加载数据失败',
        icon: 'none'
      });

      this.setData({
        isLoading: false
      });
    }
  },

  // 加载轮播图数据
  loadBanners: async function() {
    try {
      // 使用真实API调用
      const res = await api.config.getAppConfig();

      // 检查返回的数据是否有效
      if (res && res.data && res.data.banners && res.data.banners.length > 0) {
        console.log('成功从后端获取轮播图数据:', res.data.banners);
        const banners = await Promise.all((res.data.banners || []).map(async (b) => {
          const safeImage = await this.toSafeImagePath(b.image, 'https://img.yzcdn.cn/vant/cat.jpeg');
          return { ...b, image: safeImage || b.image };
        }));
        this.setData({
          banners: banners || [],
          isBackendConnected: true // 标记后端连接成功
        });
      } else {
        console.warn('后端返回的轮播图数据为空，使用本地模拟数据');
        // 使用模拟数据
        this.setData({
          banners: [
            {
              id: 1,
              image: "https://img.yzcdn.cn/vant/cat.jpeg",
              link: "/pages/merchantDetail/merchantDetail?id=1"
            },
            {
              id: 2,
              image: "https://img.yzcdn.cn/vant/cat.jpeg",
              link: "/pages/search/search?keyword=水果"
            },
            {
              id: 3,
              image: "https://img.yzcdn.cn/vant/cat.jpeg",
              link: "/pages/groupOrderDetail/groupOrderDetail?id=1"
            }
          ]
        });
      }
    } catch (error) {
      console.error('加载轮播图数据失败，使用模拟数据', error);

      // 使用模拟数据
      this.setData({
        banners: [
          {
            id: 1,
            image: "https://img.yzcdn.cn/vant/cat.jpeg",
            link: "/pages/merchantDetail/merchantDetail?id=1"
          },
          {
            id: 2,
            image: "https://img.yzcdn.cn/vant/cat.jpeg",
            link: "/pages/search/search?keyword=水果"
          },
          {
            id: 3,
            image: "https://img.yzcdn.cn/vant/cat.jpeg",
            link: "/pages/groupOrderDetail/groupOrderDetail?id=1"
          }
        ]
      });
    }
  },

  // 加载分类数据
  loadCategories: async function() {
    try {
      const res = await api.config.getMerchantCategories();
      let categoriesToSet = [];
      if (res && res.data && res.data.length > 0) {
        console.log('成功从后端获取分类数据:', res.data);
        // 处理后端返回的分类：移除"蔬菜"，添加"外卖"到首位
        let backendCategories = res.data.filter(cat => cat.name !== '蔬菜');
        const takeoutCategory = { id: 'takeout', name: "外卖", icon: "/images/category-icons/takeout.png" }; // 假设外卖图标路径
        categoriesToSet = [takeoutCategory, ...backendCategories];
        this.setData({
          isBackendConnected: true
        });
      } else {
        console.warn('后端返回的分类数据为空，使用调整后的本地模拟数据');
        categoriesToSet = [
          { id: 'takeout', name: "外卖", icon: "/images/category-icons/takeout.png" },
          { id: 1, name: "水果", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          // { id: 2, name: "蔬菜", icon: "https://img.yzcdn.cn/vant/cat.jpeg" }, // 移除蔬菜
          { id: 3, name: "零食", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 4, name: "生鲜", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 5, name: "饮料", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 'more', name: "更多", icon: "/images/category-icons/more.png" } // 示例：更多分类
        ];
      }
      this.setData({
        categories: categoriesToSet
      });
    } catch (error) {
      console.error('加载分类数据失败，使用调整后的模拟数据', error);
      this.setData({
        categories: [
          { id: 'takeout', name: "外卖", icon: "/images/category-icons/takeout.png" },
          { id: 1, name: "水果", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 3, name: "零食", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 4, name: "生鲜", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 5, name: "饮料", icon: "https://img.yzcdn.cn/vant/cat.jpeg" },
          { id: 'more', name: "更多", icon: "/images/category-icons/more.png" }
        ]
      });
    }
  },

  // 加载推荐商家
  loadRecommendMerchants: async function() {
    try {
      // 使用真实API调用
      const res = await MerchantService.list({
        page: 1,
        per_page: 5
      });

      // 检查返回的数据是否有效
      if (res && res.data && res.data.merchants && res.data.merchants.length > 0) {
        console.log('成功从后端获取商家数据:', res.data.merchants);
        const merchants = await Promise.all((res.data.merchants || []).map(async (m) => {
          const safeLogo = await this.toSafeImagePath(m.logo || m.image, 'https://img.yzcdn.cn/vant/cat.jpeg');
          return {
            ...m,
            logo: safeLogo || m.logo,
            image: safeLogo || m.image
          };
        }));
        this.setData({
          recommendMerchants: merchants || [],
          isBackendConnected: true // 标记后端连接成功
        });
      } else {
        console.warn('后端返回的商家数据为空，使用本地模拟数据');
        // 使用模拟数据作为备选
        this.setData({
          recommendMerchants: [
            {
              id: 1,
              name: "鲜果拼拼",
              image: "https://img.yzcdn.cn/vant/cat.jpeg",
              logo: "https://img.yzcdn.cn/vant/cat.jpeg",
              rating: 4.8,
              ratingCount: 2341,
              description: "新鲜水果，当日配送"
            },
            {
              id: 2,
              name: "每日优鲜",
              image: "https://img.yzcdn.cn/vant/cat.jpeg",
              logo: "https://img.yzcdn.cn/vant/cat.jpeg",
              rating: 4.6,
              ratingCount: 1892,
              description: "全球精选，品质保障"
            }
          ]
        });
      }
    } catch (error) {
      console.error('加载推荐商家失败，使用模拟数据', error);

      // API调用失败时使用模拟数据
      this.setData({
        recommendMerchants: [
          {
            id: 1,
            name: "鲜果拼拼",
            image: "https://img.yzcdn.cn/vant/cat.jpeg",
            logo: "https://img.yzcdn.cn/vant/cat.jpeg",
            rating: 4.8,
            ratingCount: 2341,
            description: "新鲜水果，当日配送"
          },
          {
            id: 2,
            name: "每日优鲜",
            image: "https://img.yzcdn.cn/vant/cat.jpeg",
            logo: "https://img.yzcdn.cn/vant/cat.jpeg",
            rating: 4.6,
            ratingCount: 1892,
            description: "全球精选，品质保障"
          }
        ]
      });
    }
  },

  // 最近购买过的商家（最多 2 家；未登录不请求）
  loadRecentMerchants: async function() {
    if (!auth.getUserInfo()) {
      this.setData({ recentMerchants: [] });
      return;
    }
    try {
      const res = await api.user.getRecentOrderedMerchants({ limit: 2 });
      if (res && res.code === 200 && res.data && Array.isArray(res.data.merchants)) {
        const merchants = await Promise.all((res.data.merchants || []).map(async (m) => {
          const safeLogo = await this.toSafeImagePath(
            m.logo || m.image,
            'https://img.yzcdn.cn/vant/cat.jpeg'
          );
          return {
            ...m,
            logo: safeLogo || m.logo,
            description: (m.description || '').trim()
          };
        }));
        this.setData({ recentMerchants: merchants });
      } else {
        this.setData({ recentMerchants: [] });
      }
    } catch (e) {
      console.warn('加载最近购买商家失败', e);
      this.setData({ recentMerchants: [] });
    }
  },

  // 加载热门拼单
  loadHotGroupOrders: async function(params = {}) {
    try {
      // 构建请求参数
      const requestParams = {
        page: 1,
        per_page: 5, // 获取少量用于首页展示
        ...params
      };

      // 注释掉可能导致错误的参数
      // 后端似乎不支持 updated_since 参数
      // if (this.data.lastRefreshTime && !params.updated_since) {
      //   requestParams.updated_since = this.data.lastRefreshTime;
      // }

      // 注释掉可能导致错误的参数
      // 后端似乎也不支持 exclude_ids 参数
      // if (this.data.trackedGroupOrderIds.length > 0 && !params.exclude_ids) {
      //   requestParams.exclude_ids = this.data.trackedGroupOrderIds.join(',');
      // }

      const res = await GroupOrderService.getNearby(requestParams);

      // 更新最后刷新时间
      this.setData({
        lastRefreshTime: new Date().toISOString()
      });

      if (res && res.data && res.data.group_orders && res.data.group_orders.length > 0) {
        console.log('成功从后端获取拼单数据:', res.data.group_orders);

        // 处理拼单数据
        const processedOrders = await Promise.all((res.data.group_orders || []).map(async (order) => {
          let peopleNeededText = order.status_text || ''; // 使用后端提供的 status_text
          if (!peopleNeededText && order.required_persons && order.current_persons) {
             const needed = order.required_persons - order.current_persons;
             if (needed > 0) {
               peopleNeededText = `差${needed}人`;
             } else if (needed === 0) {
                peopleNeededText = `${order.current_persons}人已拼`; // 或者 '已满员'
             } else {
                peopleNeededText = `${order.current_persons}人参与`;
             }
          }

          const rawProductImage = order.main_item ? order.main_item.image_url : 'https://img.yzcdn.cn/vant/cat.jpeg';
          const safeProductImage = await this.toSafeImagePath(rawProductImage, 'https://img.yzcdn.cn/vant/cat.jpeg');

          const canJoin = order.can_join === true;
          const st = order.status;
          const ctaLabel = canJoin ? '去拼单' : (st === 1 ? '查看（待全员支付）' : '查看拼单');
          const paidP = order.paid_persons != null ? order.paid_persons : 0;
          return {
            id: order.id,
            productName: order.main_item ? order.main_item.name : '未知商品',
            productImage: safeProductImage || 'https://img.yzcdn.cn/vant/cat.jpeg',
            merchantName: order.merchant ? order.merchant.name : '未知商家',
            groupPrice: order.main_item ? (order.main_item.price !== null ? parseFloat(order.main_item.price).toFixed(2) : 'N/A') : 'N/A',
            // originalPrice: order.main_item && order.main_item.original_price ? parseFloat(order.main_item.original_price).toFixed(2) : null, // 如果后端main_item有原价
            currentPeople: order.current_persons,
            totalPeople: order.required_persons,
            paidPersons: paidP,
            rawStatus: st,
            canJoin,
            ctaLabel,
            peopleNeededText: peopleNeededText, // 例如 "差2人" 或 "5人已拼"
            timeLeft: order.remaining_time > 0 ? this.formatTimeLeft(order.remaining_time) : '已结束', // API返回的是秒
            statusText: order.status_text, // 保留原始 status_text
            rawData: order // 保存原始数据，用于后续更新
          };
        }));

        // 如果是增量更新，合并新旧数据
        if (params.updated_since || params.exclude_ids) {
          const currentOrders = [...this.data.hotGroupOrders];
          const newOrderIds = processedOrders.map(order => order.id);

          // 移除已经不在列表中的拼单
          const filteredOrders = currentOrders.filter(order => !newOrderIds.includes(order.id));

          // 合并新旧数据
          const mergedOrders = [...filteredOrders, ...processedOrders];

          // 按照某种规则排序，例如剩余时间
          mergedOrders.sort((a, b) => {
            // 优先显示进行中的拼单
            if (a.timeLeft === '已结束' && b.timeLeft !== '已结束') return 1;
            if (a.timeLeft !== '已结束' && b.timeLeft === '已结束') return -1;

            // 然后按照剩余人数排序
            const aNeeded = a.totalPeople - a.currentPeople;
            const bNeeded = b.totalPeople - b.currentPeople;
            return aNeeded - bNeeded;
          });

          // 更新数据
          this.setData({
            hotGroupOrders: mergedOrders.slice(0, 10) // 限制显示数量
          });
        } else {
          // 如果是完整更新，直接替换
          this.setData({
            hotGroupOrders: processedOrders
          });
        }

        // 更新追踪的拼单ID列表
        this.updateTrackedGroupOrderIds();
      } else if (!params.updated_since && !params.exclude_ids) {
        // 只有在完整刷新时才清空列表
        console.warn('后端返回的拼单数据为空，不使用本地模拟数据或清空');
        this.setData({
          hotGroupOrders: [] // 清空或显示无数据提示
        });

        // 清空追踪的拼单ID列表
        this.setData({
          trackedGroupOrderIds: []
        });
      }
    } catch (error) {
      console.error('加载热门拼单失败', error);
      if (!params.updated_since && !params.exclude_ids) {
        // 只有在完整刷新时才清空列表
        this.setData({
          hotGroupOrders: [] // API调用失败时也清空或显示无数据提示
        });
      }
    }
  },

  formatTimeLeft: function(seconds) {
    if (seconds <= 0) return '已结束';
    const d = Math.floor(seconds / (3600 * 24));
    const h = Math.floor((seconds % (3600 * 24)) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    // const s = Math.floor(seconds % 60); // 通常不需要显示秒

    let timeLeftString = '';
    if (d > 0) timeLeftString += `${d}天`;
    if (h > 0) timeLeftString += `${h}小时`;
    if (m > 0 && d === 0) timeLeftString += `${m}分钟`; // 只有当没有天数时才更精确到分钟
    if (!timeLeftString) return '即将结束'; // 如果时间很短
    return timeLeftString;
  },

  // 跳转到搜索页面
  navigateToSearch: function() {
    wx.navigateTo({
      url: '/pages/search/search'
    });
  },

  navigateToAuthPage: function(url) {
    if (!auth.getUserInfo()) {
      wx.showToast({ title: '请先登录后操作', icon: 'none' });
      setTimeout(() => {
        wx.navigateTo({ url: '/pages/login/login' });
      }, 800);
      return;
    }
    wx.navigateTo({ url });
  },

  navigateToMyOrders: function() {
    this.navigateToAuthPage('/pages/myOrders/myOrders');
  },

  navigateToOrdersByStatus: function(e) {
    const status = e.currentTarget.dataset.status;
    this.navigateToAuthPage(`/pages/myOrders/myOrders?tab=${status}`);
  },

  // 点击轮播图
  onBannerTap: function(e) {
    const id = e.currentTarget.dataset.id;
    const banner = this.data.banners.find(item => item.id === id);
    if (banner && banner.link) {
      wx.navigateTo({
        url: banner.link
      });
    }
  },


  // 查看更多商家
  viewMoreMerchants: function() {
    wx.switchTab({
      url: '/pages/merchantList/merchantList'
    });
  },

  // 跳转到商家详情
  navigateToMerchant: function(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/merchantDetail/merchantDetail?id=${id}`
    });
  },

  // 查看更多拼单
  viewMoreGroupOrders: function() {
    wx.navigateTo({
      url: '/pages/allGroupOrders/allGroupOrders'
    });
  },

  _parseHotGroupOrderId: function (e) {
    const raw = e && e.currentTarget && e.currentTarget.dataset
      ? e.currentTarget.dataset.id
      : undefined;
    if (raw === undefined || raw === null || raw === '') return NaN;
    const n = typeof raw === 'number' ? raw : parseInt(String(raw).trim(), 10);
    return Number.isFinite(n) && n > 0 ? n : NaN;
  },

  // 跳转到拼单详情
  navigateToGroupOrder: function(e) {
    const id = this._parseHotGroupOrderId(e);
    if (!Number.isFinite(id)) {
      wx.showToast({ title: '拼单数据异常，请下拉刷新首页', icon: 'none' });
      return;
    }
    wx.navigateTo({
      url: `/pages/groupOrderDetail/groupOrderDetail?id=${id}`
    });
  },

  // 加入拼单按钮点击
  handleJoinGroupOrder: function(e) {
    const id = this._parseHotGroupOrderId(e);
    if (!Number.isFinite(id)) {
      wx.showToast({ title: '拼单数据异常，请下拉刷新首页', icon: 'none' });
      return;
    }

    if (!auth.getUserInfo()) {
      wx.showToast({
        title: '请先登录',
        icon: 'none',
        duration: 1500
      });
      setTimeout(() => {
        wx.navigateTo({ url: '/pages/login/login' });
      }, 1500);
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

  // 更新追踪的拼单ID列表
  updateTrackedGroupOrderIds: function() {
    if (this.data.hotGroupOrders && this.data.hotGroupOrders.length > 0) {
      const ids = this.data.hotGroupOrders.map(order => order.id);
      this.setData({
        trackedGroupOrderIds: ids
      });
      console.log('更新追踪的拼单ID列表:', ids);
    }
  },

  // 轻量级状态更新
  updateGroupOrderStatus: async function() {
    // 由于后端可能不支持轻量级状态更新API，我们改为直接获取完整的拼单列表
    console.log('执行轻量级状态更新（使用完整列表API替代）');

    try {
      // 直接调用获取拼单列表API，但限制数量
      const requestParams = {
        page: 1,
        per_page: 10 // 获取足够的数据来更新当前显示的拼单
      };

      const res = await GroupOrderService.getNearby(requestParams);

      // 更新最后状态更新时间
      this.setData({
        lastStatusUpdateTime: new Date().toISOString()
      });

      // 检查返回的数据是否有效
      if (res && res.code === 200 && res.data && res.data.group_orders && res.data.group_orders.length > 0) {
        console.log('成功获取拼单列表用于状态更新:', res.data.group_orders);

        // 获取当前显示的拼单
        const currentOrders = [...this.data.hotGroupOrders];
        let hasUpdates = false;

        // 遍历API返回的拼单
        res.data.group_orders.forEach(newOrder => {
          // 查找对应的拼单
          const index = currentOrders.findIndex(order => order.id === newOrder.id);
          if (index !== -1) {
            // 生成新的状态文本
            let peopleNeededText = newOrder.status_text || '';
            if (!peopleNeededText && newOrder.required_persons && newOrder.current_persons) {
              const needed = newOrder.required_persons - newOrder.current_persons;
              if (needed > 0) {
                peopleNeededText = `差${needed}人`;
              } else if (needed === 0) {
                peopleNeededText = `${newOrder.current_persons}人已拼`;
              } else {
                peopleNeededText = `${newOrder.current_persons}人参与`;
              }
            }

            const canJoin = newOrder.can_join === true;
            const st = newOrder.status;
            const ctaLabel = canJoin ? '去拼单' : (st === 1 ? '查看（待全员支付）' : '查看拼单');
            const paidP = newOrder.paid_persons != null ? newOrder.paid_persons : 0;
            // 更新拼单数据
            currentOrders[index] = {
              ...currentOrders[index],
              currentPeople: newOrder.current_persons,
              totalPeople: newOrder.required_persons,
              paidPersons: paidP,
              rawStatus: st,
              canJoin,
              ctaLabel,
              peopleNeededText: peopleNeededText,
              timeLeft: newOrder.remaining_time > 0 ? this.formatTimeLeft(newOrder.remaining_time) : '已结束',
              statusText: newOrder.status_text
            };

            hasUpdates = true;
          }
        });

        // 如果有更新，更新数据
        if (hasUpdates) {
          this.setData({
            hotGroupOrders: currentOrders
          });
          console.log('更新拼单状态成功');
        } else {
          console.log('没有拼单需要更新状态');
        }
      } else {
        console.log('获取拼单列表失败或返回数据无效');
      }
    } catch (error) {
      console.error('更新拼单状态失败:', error);
    }
  },

  // 启动自动刷新
  startAutoRefresh: function() {
    // 如果已经有定时器在运行，不需要重新启动
    if (this.fastRefreshTimer || this.fullRefreshTimer) {
      console.log('自动刷新已在运行中，无需重新启动');
      return;
    }

    console.log('启动自动刷新');

    // 启动快速刷新定时器（每15秒更新一次状态）
    this.fastRefreshTimer = setInterval(() => {
      console.log('执行快速刷新');
      // 只有当有拼单数据时才执行状态更新
      if (this.data.hotGroupOrders && this.data.hotGroupOrders.length > 0) {
        this.updateGroupOrderStatus();
      } else {
        console.log('没有拼单数据，跳过快速刷新');
      }
      // 已登录时同步订单角标（商家接单等不会触发首页 onShow）
      if (auth.getUserInfo()) {
        this.loadOrderCount();
      }
    }, 15000); // 15秒

    // 启动完整刷新定时器（每60秒获取一次完整列表）
    this.fullRefreshTimer = setInterval(() => {
      console.log('执行完整刷新');
      this.loadHotGroupOrders();
    }, 60000); // 60秒
  },

  // 停止自动刷新
  stopAutoRefresh: function() {
    if (this.fastRefreshTimer) {
      console.log('停止快速刷新定时器');
      clearInterval(this.fastRefreshTimer);
      this.fastRefreshTimer = null;
    }

    if (this.fullRefreshTimer) {
      console.log('停止完整刷新定时器');
      clearInterval(this.fullRefreshTimer);
      this.fullRefreshTimer = null;
    }
  },

  // 首页常驻时通过 WebSocket 刷新「我的订单」统计（与我的订单页同一用户通道）
  connectHomeUserSocket: function () {
    if (this._homeWsInited && this._homeSocketConnected) return;

    const token = wx.getStorageSync('token');
    if (!token) return;

    const baseUrl = (api.getBaseUrl && api.getBaseUrl()) || '';
    if (!baseUrl) return;
    let wsBaseUrl = baseUrl.replace(/\/api\/?$/, '');
    wsBaseUrl = wsBaseUrl.replace(/^https/, 'wss').replace(/^http/, 'ws').replace(/\/$/, '');
    const url = `${wsBaseUrl}/ws/user?token=${encodeURIComponent(token)}`;

    this._homeWsShouldRun = true;
    this._homeWsInited = true;

    try {
      wx.connectSocket({ url });
    } catch (e) {
      this._homeWsInited = false;
      return;
    }

    wx.onSocketOpen(() => {
      this._homeSocketConnected = true;
    });

    wx.onSocketMessage((msg) => {
      try {
        const payload = typeof msg.data === 'string' ? JSON.parse(msg.data) : msg.data;
        const event = payload && payload.event;
        if (event !== 'order_status_changed' && event !== 'group_order_expired') return;
        this.loadOrderCount();
      } catch (e) {
        // ignore
      }
    });

    wx.onSocketClose(() => {
      this._homeSocketConnected = false;
      this._homeWsInited = false;
      if (!this._homeWsShouldRun) return;
      if (this._homeWsReconnectTimer) clearTimeout(this._homeWsReconnectTimer);
      this._homeWsReconnectTimer = setTimeout(() => {
        this.connectHomeUserSocket();
      }, 3000);
    });

    wx.onSocketError(() => {
      this._homeSocketConnected = false;
      this._homeWsInited = false;
      try { wx.closeSocket(); } catch (e) {}
    });
  },

  closeHomeUserSocket: function () {
    this._homeWsShouldRun = false;
    if (this._homeWsReconnectTimer) {
      clearTimeout(this._homeWsReconnectTimer);
      this._homeWsReconnectTimer = null;
    }
    this._homeSocketConnected = false;
    this._homeWsInited = false;
    try { wx.closeSocket(); } catch (e) {}
  }
});