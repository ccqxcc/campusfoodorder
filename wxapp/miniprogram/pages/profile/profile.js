// miniprogram/pages/profile/profile.js
const api = require('../../utils/api.js');
const auth = require('../../utils/auth.js');
const util = require('../../utils/util.js'); // 引入工具库
const userStore = require('../../store/userStore');

Page({
  data: {
    userInfo: {},
    hasUserInfo: false,
    userId: '',
    supportPhoneNumber: '400-123-4567' // 默认客服电话，后续会从配置加载
  },

  onLoad: function (options) {
    this._unsubUserStore = userStore.subscribe((snapshot) => {
      this.applyUserSnapshot(snapshot);
    });
    this.loadAppConfig();
  },

  onUnload: function () {
    if (this._unsubUserStore) {
      this._unsubUserStore();
      this._unsubUserStore = null;
    }
  },

  onShow: function () {
    const snapshot = userStore.getSnapshot();
    if (!snapshot.isLoggedIn || !snapshot.userInfo || !snapshot.userInfo.id) {
      auth.logout({ clearWxIdentity: false });
    }
    this.applyUserSnapshot(userStore.getSnapshot());
    if (this.data.hasUserInfo) {
      this.fetchUserProfileAndCounts();
    }
  },

  /** 根据 userStore 快照刷新头部展示 */
  applyUserSnapshot: function (snapshot) {
    if (snapshot.isLoggedIn && snapshot.userInfo && snapshot.userInfo.id) {
      this.setData({
        userInfo: snapshot.userInfo,
        hasUserInfo: true,
        userId: snapshot.userInfo.id
      });
    } else {
      this.setData({
        userInfo: {},
        hasUserInfo: false,
        userId: ''
      });
    }
  },

  /** 跳转登录页；登录成功后回首页（与历史体验一致），「我的」在 onShow 会再拉登录态 */
  goToLoginPage: function () {
    const redirectUrl = encodeURIComponent('/pages/home/home');
    wx.navigateTo({
      url: `/pages/login/login?redirectUrl=${redirectUrl}`
    });
  },

  // 已登录情况下，获取用户详细信息
  fetchUserProfileAndCounts: async function() {
    if (!this.data.hasUserInfo) return;
    wx.showLoading({ title: '加载中...', mask: true });
    try {
      // 获取用户详细信息
      const userProfileRes = await api.user.getUserInfo();

      // 处理用户信息
      if (userProfileRes.code === 200 && userProfileRes.data) {
        const detailedUserInfo = { ...this.data.userInfo, ...userProfileRes.data };
        userStore.updateLocalUser(detailedUserInfo);
      } else {
        console.warn("获取详细用户信息失败或数据为空", userProfileRes);
        // 可选择不提示，因为基础信息可能已存在
      }

    } catch (error) {
      console.error("获取用户信息失败", error);
      util.showToast('数据加载失败', 'none');
      // 根据情况决定是否清空部分数据或显示错误占位
    } finally {
      wx.hideLoading();
    }
  },

  // 加载应用配置，如客服电话
  loadAppConfig: function() {
    api.config.getAppConfig().then(res => {
      if (res.code === 200 && res.data && res.data.support_phone) {
        this.setData({ supportPhoneNumber: res.data.support_phone });
      }
    }).catch(err => {
      console.error("获取应用配置失败", err);
      // 使用默认电话号码或不作处理
    });
  },

  // 退出登录
  logout: function () {
    wx.showModal({
      title: '提示',
      content: '确定要退出登录吗？',
      confirmColor: '#fa5151', // 配合按钮颜色
      success: (res) => {
        if (res.confirm) {
          userStore.logout();
          util.showToast('已退出登录', 'success');
        }
      }
    });
  },

  // --- 导航方法 --- //
  // 统一处理需要登录的导航
  navigateToAuthPage: function(url) {
    console.log('[ProfilePage] Attempting to navigate to:', url);
    console.log('[ProfilePage] Current login status (hasUserInfo):', this.data.hasUserInfo);
    if (!this.data.hasUserInfo) {
      wx.showToast({ title: '请先登录后操作', icon: 'none' });
      console.log('[ProfilePage] Navigation blocked: User not logged in.');
      return;
    }
    wx.navigateTo({
      url: url,
      success: function(res) {
        console.log('[ProfilePage] Successfully navigated to:', url, res);
      },
      fail: function(err) {
        console.error('[ProfilePage] Failed to navigate to:', url, err); // 重点关注这里的报错
      }
    });
  },

  navigateToEdit: function () {
    this.navigateToAuthPage('/pages/userEdit/userEdit');
  },

  // 新增：跳转到用户设置页面
  navigateToUserEdit: function () {
    this.navigateToAuthPage('/pages/userEdit/userEdit');
  },

  navigateToMyOrders: function () {
    this.navigateToAuthPage('/pages/myOrders/myOrders');
  },

  navigateToOrdersByStatus: function (e) {
    const status = e.currentTarget.dataset.status;
    this.navigateToAuthPage(`/pages/myOrders/myOrders?tab=${status}`);
  },

  navigateToConsumptionStatistics: function () {
    this.navigateToAuthPage('/pages/consumption_statistics/consumption_statistics');
  },

  navigateToAddress: function () {
    this.navigateToAuthPage('/pages/address/address');
  },

  navigateToFavorites: function () {
    this.navigateToAuthPage('/pages/favorites/favorites');
  },

  // 联系客服
  contactCustomerService: function () {
    if (!this.data.supportPhoneNumber) {
      util.showToast('暂未配置客服电话', 'none');
      return;
    }
    wx.makePhoneCall({
      phoneNumber: this.data.supportPhoneNumber,
      fail: (err) => {
        // 用户取消拨打或失败
        if (err.errMsg && !err.errMsg.includes('cancel')) {
          util.showToast('拨打失败', 'none');
        }
      }
    });
  },

  // navigateToSettings: function() { // 示例：如果添加设置页面
  //   this.navigateToAuthPage('/pages/settings/settings');
  // }
});