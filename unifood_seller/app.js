// app.js
const { request } = require('./utils/request')
const apiConfig = require('./config/api.config.js')

App({
  globalData: {
    // 默认后端 API 根地址（不带 /api），详见 config/api.config.js
    apiBaseUrl: apiConfig.getDefaultApiRoot(),
    userInfo: null,
    merchantInfo: null,
    merchantId: null,
    systemInfo: null,
    menuButtonInfo: null,
    isLoggedIn: false,
    token: null,
    // 商家端 WebSocket（全局单例，避免多页面重复 connectSocket 导致异常）
    merchantWs: {
      wsConnected: false,
      wsConnecting: false,
      wsInited: false,
      wsReconnectEnabled: true,
      wsReconnectAttempts: 0,
      wsMaxReconnectAttempts: 5,
      wsListeners: [],
      wsListenerSeq: 1
    },
    defaultAvatar: '/images/default-avatar.png',
    defaultDishImage: '/images/default-dish.png'
  },

  onLaunch() {
    // 获取系统信息
    const systemInfo = wx.getSystemInfoSync()
    this.globalData.systemInfo = systemInfo
    
    // 检查是否有存储的API地址
    const savedApiUrl = wx.getStorageSync('apiBaseUrl')
    if (savedApiUrl) {
      // 使用存储的API地址
      this.globalData.apiBaseUrl = savedApiUrl
      console.log('使用存储的API地址:', savedApiUrl)
    } else {
      // 首次启动，使用默认地址
      console.log('首次启动,使用默认API地址:', this.globalData.apiBaseUrl)
      // 检查是否为旧版ngrok地址，自动升级到新地址
      this.autoUpgradeNgrokUrl();
    }

    // ... 后面保持不变 ...
    
    // 获取胶囊按钮位置信息（用于自定义导航栏）
    if (wx.getMenuButtonBoundingClientRect) {
      this.globalData.menuButtonInfo = wx.getMenuButtonBoundingClientRect()
    }
    // 在 onLaunch 末尾调用检查登录状态
    this.checkLoginStatus(); 
  },

  onShow() {
    // 当应用从后台切换到前台时，也检查一次登录状态
    // 这有助于处理 token 在应用后台运行时过期的情况
    console.log('App onShow: checking login status.');
    this.checkLoginStatus();
  },
  
  // 检查登录状态
  checkLoginStatus() {
    const token = wx.getStorageSync('token');
    this.globalData.token = token; // 更新全局token

    if (token) {
      console.log('本地找到token，开始验证...');
      request({
        url: '/merchant/check_token', // API需求文档中定义的接口
        method: 'GET'
        // request内部会自动带上token header
      })
      .then(response => { // request promise resolve 的是 res.data ({code, message, data})
        if (response && response.code === 200) {
          // Token有效，后端返回了商家信息
          console.log('Token 验证成功:', response.data);
          this.globalData.isLoggedIn = true;
          this.globalData.merchantInfo = response.data; // 假设 response.data 是商家信息对象
          wx.setStorageSync('merchantInfo', response.data);
          // 如果后端也返回 merchantId 在商家信息对象内部，可以考虑单独存储或从merchantInfo中获取
          if (response.data && response.data.id) {
             wx.setStorageSync('merchantId', response.data.id);
             this.globalData.merchantId = response.data.id; // 也可以存到globalData
          }
        } else {
          // Token无效或请求的业务逻辑判定无效 (例如 code !== 200)
          console.warn('Token 验证业务失败或 code 非 200:', response);
          this.clearLoginInfo();
        }
      })
      .catch(err => {
        console.error('Token 验证请求失败 (catch block):', err);
        // 如果错误是401，utils/request.js 应该已经调用了 clearLoginInfo并处理了跳转
        // 如果不是401错误，或者err对象没有statusCode属性，则在这里调用clearLoginInfo
        if (!err || err.statusCode !== 401) { 
            this.clearLoginInfo();
        }
        // 如果是401, err.statusCode 应该是 401, request.js中的逻辑会处理跳转
      });
    } else {
      console.log('本地未找到token，执行清理操作并准备跳转。');
      this.clearLoginInfo(); // 如果没有token，直接视为未登录并执行清理/跳转
    }
  },
  
  // 清除登录信息
  clearLoginInfo() {
    console.log('执行 clearLoginInfo...');
    wx.removeStorageSync('token');
    wx.removeStorageSync('merchantInfo');
    wx.removeStorageSync('merchantId');
    
    // 退出登录时关闭商家端 WebSocket，避免无 token 的重复连接
    try { this.closeMerchantWs && this.closeMerchantWs() } catch (e) {}
    
    this.globalData.isLoggedIn = false;
    this.globalData.merchantInfo = null;
    this.globalData.token = null; 
    this.globalData.merchantId = null;
    
    const currentPages = getCurrentPages();
    // currentPages 在小程序刚启动，onLaunch期间可能为空数组
    const currentRoute = (currentPages && currentPages.length > 0) ? currentPages[currentPages.length - 1].route : '';
    
    console.log('当前页面路由:', currentRoute);

    // 避免在登录/注册页重复跳转或尝试跳转
    if (currentRoute !== 'pages/merchant_login/merchant_login' && 
        currentRoute !== 'pages/merchant_register/merchant_register') {
      console.log('非登录/注册页，准备跳转到登录页...');
      wx.reLaunch({
        url: '/pages/merchant_login/merchant_login',
        fail: (err) => {
          console.error('跳转到登录页失败 (reLaunch):', err);
          // 可以在这里添加备选的跳转方式，例如 wx.navigateTo，但 reLaunch 通常更适合登录场景
        }
      });
    } else {
      console.log('已在登录或注册页，或无法获取当前路由，不重复跳转。');
    }
  },

  // ======================
  // 商家端 WebSocket 单例
  // ======================
  _buildMerchantWsUrl() {
    const token = wx.getStorageSync('token')
    const apiBaseUrl = this.globalData.apiBaseUrl || wx.getStorageSync('apiBaseUrl')
    if (!token || !apiBaseUrl) return null

    let wsBaseUrl = apiBaseUrl
    if (typeof wsBaseUrl !== 'string') return null
    wsBaseUrl = wsBaseUrl.trim()
    if (wsBaseUrl.endsWith('/')) wsBaseUrl = wsBaseUrl.slice(0, -1)

    if (wsBaseUrl.startsWith('https://')) {
      wsBaseUrl = 'wss://' + wsBaseUrl.slice('https://'.length)
    } else if (wsBaseUrl.startsWith('http://')) {
      wsBaseUrl = 'ws://' + wsBaseUrl.slice('http://'.length)
    } else {
      // 未知 scheme，保持原样（避免强行转换导致异常）
    }

    return `${wsBaseUrl}/ws/merchant?token=${encodeURIComponent(token)}`
  },

  ensureMerchantWsConnected() {
    const wsState = this.globalData.merchantWs
    if (!wsState.wsReconnectEnabled) return false
    if (wsState.wsConnected) return true
    if (wsState.wsConnecting) return false

    const url = this._buildMerchantWsUrl()
    if (!url) return false

    if (!wsState.wsInited) {
      wsState.wsInited = true
      wsState.wsListeners = wsState.wsListeners || []

      wx.onSocketOpen(() => {
        wsState.wsConnected = true
        wsState.wsConnecting = false
        wsState.wsReconnectAttempts = 0
      })

      wx.onSocketMessage((msg) => {
        let payload = null
        try {
          payload = typeof msg.data === 'string' ? JSON.parse(msg.data) : msg.data
        } catch (e) {
          return
        }
        const listeners = (wsState.wsListeners || []).slice()
        for (const it of listeners) {
          try {
            if (it && it.handler) it.handler(payload)
          } catch (e) {}
        }
      })

      wx.onSocketClose(() => {
        wsState.wsConnected = false
        wsState.wsConnecting = false
        if (!wsState.wsReconnectEnabled) return
        if (wsState.wsReconnectAttempts >= wsState.wsMaxReconnectAttempts) return
        wsState.wsReconnectAttempts += 1
        setTimeout(() => {
          this.ensureMerchantWsConnected()
        }, 2000 + wsState.wsReconnectAttempts * 500)
      })

      wx.onSocketError(() => {
        wsState.wsConnected = false
        wsState.wsConnecting = false
        // 错误一般会触发 onSocketClose，这里不重复 close/重连
      })
    }

    wsState.wsConnecting = true
    try {
      // 防止旧连接影响本次握手：在单例场景下尽量只 connect 一次
      wx.connectSocket({ url })
    } catch (e) {
      wsState.wsConnecting = false
      wsState.wsConnected = false
      wsState.wsInited = false
      return false
    }

    return true
  },

  addMerchantWsListener(handler) {
    const wsState = this.globalData.merchantWs
    const id = wsState.wsListenerSeq++
    wsState.wsListeners.push({ id, handler })
    return id
  },

  removeMerchantWsListener(listenerId) {
    const wsState = this.globalData.merchantWs
    wsState.wsListeners = (wsState.wsListeners || []).filter(it => it && it.id !== listenerId)
  },

  closeMerchantWs() {
    const wsState = this.globalData.merchantWs
    wsState.wsReconnectEnabled = false
    wsState.wsConnected = false
    wsState.wsConnecting = false
    wsState.wsInited = false
    try { wx.closeSocket() } catch (e) {}
  },

  // 全局获取登录状态
  getLoginStatus() {
    return this.globalData.isLoggedIn;
  },

  // 全局获取Token
  getToken() {
    // 优先全局数据中的token，如果不存在，则尝试从缓存中获取
    // 这确保了即使在app.js加载早期，其他模块也能尝试获取token
    return this.globalData.token || wx.getStorageSync('token');
  },
  
  // 更新API地址
  updateApiUrl(newUrl) {
    if (newUrl && newUrl !== this.globalData.apiBaseUrl) {
      // 确保URL格式正确
      let formattedUrl = newUrl.trim();
      
      // 确保URL以http://或https://开头
      if (!formattedUrl.startsWith('http://') && !formattedUrl.startsWith('https://')) {
        formattedUrl = 'https://' + formattedUrl;
      }
      
      // 移除URL末尾的斜杠，以便统一格式
      if (formattedUrl.endsWith('/')) {
        formattedUrl = formattedUrl.slice(0, -1);
      }
      
      // 更新全局变量
      this.globalData.apiBaseUrl = formattedUrl
      // 保存到本地存储，下次启动时自动使用
      wx.setStorageSync('apiBaseUrl', formattedUrl)
      console.log('API地址已更新:', formattedUrl)
      return true
    }
    return false
  },
  
  // 显示API配置界面
  showApiConfigDialog() {
    const that = this;
    wx.showModal({
      title: 'API服务器配置',
      content: '当前API地址: ' + this.globalData.apiBaseUrl,
      confirmText: '更新',
      cancelText: '取消',
      editable: true,
      placeholderText: '请输入新的API地址',
      success(res) {
        if (res.confirm && res.content) {
          // 用户输入了新的API地址并点击了确认
          const updated = that.updateApiUrl(res.content);
          if (updated) {
            wx.showToast({
              title: 'API地址已更新',
              icon: 'success'
            });
            // 检查新API连接
            that.testApiConnection();
          }
        }
      }
    });
  },
  
  // 测试API连接
  testApiConnection() {
    wx.showLoading({
      title: '测试连接中...',
    });
    
    console.log('开始测试API连接:', this.globalData.apiBaseUrl);
    
    // 先测试根域名连接
    wx.request({
      url: this.globalData.apiBaseUrl,
      timeout: 5000,
      complete: (rootRes) => {
        const rootSuccess = rootRes.statusCode && rootRes.statusCode >= 200 && rootRes.statusCode < 500;
        console.log('根域名测试结果:', rootRes, rootSuccess ? '成功' : '失败');
        
        // 然后直接测试登录API
        wx.request({
          url: this.globalData.apiBaseUrl + '/api/merchant/login',
          method: 'POST',
          data: { code: 'test_connection_code' },
          timeout: 5000,
          complete: (loginRes) => {
            wx.hideLoading();
            
            const loginSuccess = loginRes.statusCode && loginRes.statusCode >= 200;
            console.log('登录API测试结果:', loginRes, loginSuccess ? '成功' : '失败');
            
            // 根据测试结果给出综合报告
            if (rootSuccess && loginSuccess) {
              // 检查是否是预期的业务错误
              if (loginRes.data && (loginRes.data.code === 400 || loginRes.data.code === 401) && 
                  loginRes.data.message && loginRes.data.message.includes('未找到关联的商家')) {
                // 这是预期的业务错误，API实际上是工作的
                wx.showModal({
                  title: 'API连接成功',
                  content: 'API服务器连接正常。登录API返回预期的业务错误，这表明API是正常工作的。',
                  showCancel: false
                });
              } else {
                // 一般成功
                wx.showModal({
                  title: 'API连接成功',
                  content: 'API服务器连接正常。',
                  showCancel: false
                });
              }
            } else if (rootSuccess && !loginSuccess) {
              // 域名可连接但API路径有问题
              wx.showModal({
                title: 'API路径问题',
                content: '服务器可以连接，但登录API无法访问，请检查后端服务配置。',
                showCancel: false
              });
            } else if (!rootSuccess) {
              // 域名无法连接
              if (this.globalData.apiBaseUrl.includes('ngrok')) {
                wx.showModal({
                  title: 'ngrok连接失败',
                  content: '无法连接到ngrok域名，可能已过期。请确认ngrok正在运行并使用最新URL。',
                  confirmText: '我已更新',
                  cancelText: '取消',
                  success: (res) => {
                    if (res.confirm) {
                      // 用户表示已更新，显示输入对话框
                      this.promptForNewApiUrl();
                    }
                  }
                });
              } else {
                wx.showModal({
                  title: '服务器连接失败',
                  content: '无法连接到API服务器。请检查URL是否正确或服务器是否在线。',
                  showCancel: false
                });
              }
            }
          }
        });
      }
    });
  },
  
  // 提示输入新的API URL
  promptForNewApiUrl() {
    wx.showModal({
      title: '输入新API URL',
      content: '请输入最新的ngrok URL：',
      editable: true,
      placeholderText: '例如: ab12-122-227-161-170.ngrok-free.app',
      success: (res) => {
        if (res.confirm && res.content) {
          const updated = this.updateApiUrl(res.content);
          if (updated) {
            wx.showToast({
              title: 'API地址已更新',
              icon: 'success'
            });
            // 重新测试
            setTimeout(() => {
              this.testApiConnection();
            }, 500);
          }
        }
      }
    });
  },
  
  // 自动升级ngrok URL
  autoUpgradeNgrokUrl: function() {
    const currentUrl = this.globalData.apiBaseUrl;
    
    // 检查是否是旧版ngrok地址
    if (currentUrl.includes('94d6-122-227-161-170.ngrok-free.app')) {
      console.log('检测到旧版ngrok地址，自动升级...');
      
      // 更新为新地址
      const newUrl = currentUrl.replace('94d6-122-227-161-170', '74d4-122-227-161-170');
      this.updateApiUrl(newUrl);
      
      // 显示通知
      wx.showToast({
        title: 'API地址已自动更新',
        icon: 'success',
        duration: 2000
      });
    }
  }
})

