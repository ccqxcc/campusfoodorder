// miniprogram/pages/login/login.js
const auth = require('../../utils/auth');
const api = require('../../utils/api');
const userStore = require('../../store/userStore');

const RECENT_TEST_ACCOUNTS_KEY = 'studentRecentTestAccounts';
const MAX_RECENT_ACCOUNTS = 5;

Page({
  data: {
    isLoading: false, // 登录按钮加载状态
    redirectUrl: null, // 登录成功后重定向的URL

    // 测试：用户名密码
    testLoginUser: '',
    testLoginPass: '',
    testRegUser: '',
    testRegPass: '',
    testRegNickname: '',
    recentAccounts: [],
    selectedRecentIndex: 0
  },

  onLoad: function (options) {
    if (options.redirectUrl) {
      this.setData({
        redirectUrl: decodeURIComponent(options.redirectUrl)
      });
    }

    this.loadRecentTestAccounts();

    auth.checkLoginStatus().then(isLoggedIn => {
      if (isLoggedIn) {
        this.navigateBack();
      }
    });
  },

  loadRecentTestAccounts: function () {
    try {
      const raw = wx.getStorageSync(RECENT_TEST_ACCOUNTS_KEY);
      let list = Array.isArray(raw) ? raw : [];
      list = list.map((item) => ({
        ...item,
        displayLabel: `${item.nickname || item.username || ''} (${item.username || ''})`
      }));
      this.setData({
        recentAccounts: list,
        selectedRecentIndex: 0
      });
    } catch (e) {
      console.warn('读取最近测试账号失败', e);
    }
  },

  saveRecentTestAccount: function (token, user) {
    if (!user || !user.username) return;
    let list = wx.getStorageSync(RECENT_TEST_ACCOUNTS_KEY);
    list = Array.isArray(list) ? list : [];
    list = list.filter((x) => x.username !== user.username);
    const row = {
      username: user.username,
      nickname: user.nickname || user.username,
      displayLabel: `${user.nickname || user.username} (${user.username})`,
      token,
      userSnapshot: { ...user },
      savedAt: Date.now()
    };
    list.unshift(row);
    if (list.length > MAX_RECENT_ACCOUNTS) {
      list = list.slice(0, MAX_RECENT_ACCOUNTS);
    }
    wx.setStorageSync(RECENT_TEST_ACCOUNTS_KEY, list);
    this.setData({
      recentAccounts: list,
      selectedRecentIndex: 0
    });
  },

  onRecentPickerChange: function (e) {
    const idx = parseInt(e.detail.value, 10) || 0;
    this.setData({ selectedRecentIndex: idx });
  },

  fillFromRecent: function () {
    const list = this.data.recentAccounts || [];
    const idx = this.data.selectedRecentIndex;
    const item = list[idx];
    if (!item) {
      wx.showToast({ title: '请先注册或登录一次', icon: 'none' });
      return;
    }
    this.setData({
      testLoginUser: item.username || '',
      testLoginPass: ''
    });
    wx.showToast({ title: '已填入用户名', icon: 'none' });
  },

  quickLoginFromRecent: function () {
    const list = this.data.recentAccounts || [];
    const idx = this.data.selectedRecentIndex;
    const item = list[idx];
    if (!item || !item.token) {
      wx.showToast({ title: '无可用记录，请密码登录', icon: 'none' });
      return;
    }
    wx.setStorageSync('token', item.token);
    wx.setStorageSync('userInfo', item.userSnapshot || { username: item.username });

    const app = getApp();
    app.globalData.isLoggedIn = true;
    app.globalData.userInfo = item.userSnapshot;

    userStore.emit();

    wx.showToast({ title: '已登录', icon: 'success', duration: 1200 });
    setTimeout(() => this.navigateBack(), 1200);
  },

  clearRecentAccounts: function () {
    wx.removeStorageSync(RECENT_TEST_ACCOUNTS_KEY);
    this.setData({ recentAccounts: [], selectedRecentIndex: 0 });
    wx.showToast({ title: '已清空', icon: 'none' });
  },

  onTestLoginUserInput: function (e) {
    this.setData({ testLoginUser: e.detail.value });
  },
  onTestLoginPassInput: function (e) {
    this.setData({ testLoginPass: e.detail.value });
  },
  onTestRegUserInput: function (e) {
    this.setData({ testRegUser: e.detail.value });
  },
  onTestRegPassInput: function (e) {
    this.setData({ testRegPass: e.detail.value });
  },
  onTestRegNicknameInput: function (e) {
    this.setData({ testRegNickname: e.detail.value });
  },

  applyLoginSuccess: function (result) {
    const token = result.data.token;
    const user = result.data.user;

    wx.setStorageSync('token', token);
    wx.setStorageSync('userInfo', user);

    const app = getApp();
    app.globalData.isLoggedIn = true;
    app.globalData.userInfo = user;

    userStore.emit();

    if (user && user.username) {
      this.saveRecentTestAccount(token, user);
    }

    wx.showToast({
      title: '登录成功',
      icon: 'success',
      duration: 1500
    });

    setTimeout(() => {
      this.navigateBack();
    }, 1500);
  },

  handleTestRegister: function () {
    if (this.data.isLoading) return;
    const username = (this.data.testRegUser || '').trim();
    const password = this.data.testRegPass || '';
    const nickname = (this.data.testRegNickname || '').trim();

    if (!username || !password) {
      wx.showToast({ title: '请填写用户名和密码', icon: 'none' });
      return;
    }

    this.setData({ isLoading: true });
    api.user
      .registerWithPassword(username, password, nickname)
      .then((res) => {
        this.applyLoginSuccess(res);
      })
      .catch(() => {})
      .finally(() => {
        this.setData({ isLoading: false });
      });
  },

  handleTestPasswordLogin: function () {
    if (this.data.isLoading) return;
    const username = (this.data.testLoginUser || '').trim();
    const password = this.data.testLoginPass || '';

    if (!username || !password) {
      wx.showToast({ title: '请填写用户名和密码', icon: 'none' });
      return;
    }

    this.setData({ isLoading: true });
    api.user
      .loginWithPassword(username, password)
      .then((res) => {
        this.applyLoginSuccess(res);
      })
      .catch(() => {})
      .finally(() => {
        this.setData({ isLoading: false });
      });
  },

  // 微信一键登录
  handleLogin: function () {
    if (this.data.isLoading) return;

    this.setData({
      isLoading: true
    });

    wx.login({
      success: (loginRes) => {
        if (loginRes.code) {
          this.getUserProfileAndLogin(loginRes.code);
        } else {
          wx.showToast({
            title: '微信登录失败',
            icon: 'none'
          });
          this.setData({
            isLoading: false
          });
        }
      },
      fail: () => {
        wx.showToast({
          title: '微信登录失败',
          icon: 'none'
        });
        this.setData({
          isLoading: false
        });
      }
    });
  },

  getUserProfileAndLogin: function (code) {
    wx.getUserProfile({
      desc: '用于完善会员资料',
      success: (userInfoRes) => {
        const ui = userInfoRes.userInfo;
        // 后端字段为 nickname / avatar
        this.callLoginApi(code, {
          nickname: ui.nickName,
          avatar: ui.avatarUrl,
          gender: ui.gender
        });
      },
      fail: () => {
        const defaultUserInfo = {
          nickname: '微信用户',
          avatar:
            'https://mmbiz.qpic.cn/mmbiz/icTdbqWNOwNRna42FI242Lcia07jQodd2FJGIYQfG0LAJGFxM4FbnQP6yfMxBgJ0F3YRqJCJ1aPAK2dQagdusBZg/0',
          gender: 0
        };
        this.callLoginApi(code, defaultUserInfo);
      }
    });
  },

  callLoginApi: function (code, userInfo) {
    api.user
      .login(code, userInfo)
      .then((result) => {
        wx.setStorageSync('token', result.data.token);
        wx.setStorageSync('userInfo', result.data.user);

        const app = getApp();
        app.globalData.isLoggedIn = true;
        app.globalData.userInfo = result.data.user;

        userStore.emit();

        wx.showToast({
          title: '登录成功',
          icon: 'success',
          duration: 1500
        });

        setTimeout(() => {
          this.navigateBack();
        }, 1500);
      })
      .catch(() => {})
      .finally(() => {
        this.setData({
          isLoading: false
        });
      });
  },

  navigateBack: function () {
    if (this.data.redirectUrl) {
      const raw = this.data.redirectUrl;
      const pathOnly = raw.split('?')[0];
      const tabPaths = [
        '/pages/home/home',
        '/pages/merchantList/merchantList',
        '/pages/profile/profile'
      ];
      if (tabPaths.includes(pathOnly)) {
        wx.switchTab({ url: pathOnly });
      } else {
        wx.navigateTo({ url: raw });
      }
      return;
    }

    const pages = getCurrentPages();
    if (pages.length > 1) {
      wx.navigateBack();
    } else {
      wx.switchTab({
        url: '/pages/home/home'
      });
    }
  }
});
