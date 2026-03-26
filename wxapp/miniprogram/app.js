// app.js
const auth = require('./utils/auth');
const apiConfig = require('./config/api.config.js');
const userStore = require('./store/userStore');

App({
  globalData: {
    userInfo: null,
    isLoggedIn: false,
    /** 与商家端一致：后端根地址（不含 /api），供 config 与 WebSocket 推导使用 */
    apiBaseUrl: ''
  },
  
  onLaunch() {
    // 展示本地存储能力
    const logs = wx.getStorageSync('logs') || []
    logs.unshift(Date.now())
    wx.setStorageSync('logs', logs)

    const savedRoot = wx.getStorageSync('apiBaseUrl');
    this.globalData.apiBaseUrl = savedRoot
      ? apiConfig.normalizeRoot(savedRoot)
      : apiConfig.getDefaultApiRoot();

    // 检查登录状态
    this.checkLoginStatus();
  },
  
  // 检查登录状态方法
  async checkLoginStatus() {
    try {
      const isLoggedIn = await auth.checkLoginStatus();
      
      // 更新全局登录状态
      this.globalData.isLoggedIn = isLoggedIn;
      
      if (isLoggedIn) {
        // 如果已登录，获取用户信息
        const userInfo = auth.getUserInfo();
        this.globalData.userInfo = userInfo;
        
        console.log('已登录', userInfo);
      } else {
        console.log('未登录或登录已过期');
      }

      userStore.emit();
    } catch (error) {
      console.error('检查登录状态出错', error);
    }
  }
}); 