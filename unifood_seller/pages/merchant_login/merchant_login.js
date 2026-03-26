const app = getApp()
const { request } = require('../../utils/request')

Page({
  data: {
    merchantId: '',
    username: '',
    password: '',
    loading: false,
    errorMsg: '',
    showDebugInfo: false,
    serverStatus: {
      checking: false,
      isAvailable: false,
      lastChecked: '',
      error: ''
    },
    debug: {
      wxCode: '',
      lastError: '',
      apiBaseUrl: ''
    }
  },

  onLoad: function() {
    // 检查是否有存储的商家ID
    const merchantId = wx.getStorageSync('merchantId')
    if (merchantId) {
      this.setData({ merchantId })
    }
    
    // 开启调试模式
    wx.setEnableDebug({
      enableDebug: true
    });
    
    // 保存API基础URL信息
    this.setData({
      'debug.apiBaseUrl': app.globalData.apiBaseUrl
    });
    
    // 自动检查服务器状态
    this.checkServerStatus();
    
    // 自动检测是否是API地址变更问题，并提示更新
    this.detectApiUrlChanges();
  },
  
  onShow: function() {
    // 页面显示时也更新API URL信息，因为可能在其他页面修改了
    this.setData({
      'debug.apiBaseUrl': app.globalData.apiBaseUrl
    });
    
    // 每次显示页面时重新检查服务器状态
    this.checkServerStatus();
  },
  
  // 商家ID输入
  inputMerchantId: function(e) {
    this.setData({
      merchantId: e.detail.value,
      errorMsg: ''
    })
  },

  // 用户名输入
  inputUsername: function(e) {
    this.setData({
      username: e.detail.value,
      errorMsg: ''
    })
  },

  // 密码输入
  inputPassword: function(e) {
    this.setData({
      password: e.detail.value,
      errorMsg: ''
    })
  },

  // 用户名密码登录
  passwordLogin: function() {
    const { username, password } = this.data
    if (!username || !password) {
      wx.showToast({
        title: '请输入用户名和密码',
        icon: 'none'
      })
      return
    }
    this.setData({ loading: true, errorMsg: '' })
    request({
      url: '/merchant/login/password',
      method: 'POST',
      data: { username, password }
    })
    .then(response => {
      if (response && response.code === 200 && response.data) {
        const loginData = response.data
        if (loginData.token && loginData.merchant) {
          wx.setStorageSync('token', loginData.token)
          wx.setStorageSync('merchantInfo', loginData.merchant)
          if (loginData.merchant.id) {
            wx.setStorageSync('merchantId', loginData.merchant.id)
          }
          const appInstance = getApp()
          appInstance.globalData.isLoggedIn = true
          appInstance.globalData.token = loginData.token
          appInstance.globalData.merchantInfo = loginData.merchant
          if (loginData.merchant.id) {
            appInstance.globalData.merchantId = loginData.merchant.id
          }
          this.setData({
            'serverStatus.isAvailable': true,
            'serverStatus.lastChecked': new Date().toLocaleTimeString(),
            loading: false
          })
          wx.showToast({
            title: '登录成功',
            icon: 'success',
            duration: 1500,
            success: () => {
              setTimeout(() => {
                wx.reLaunch({
                  url: '/pages/merchant_dashboard/merchant_dashboard'
                })
              }, 1500)
            }
          })
        }
      } else {
        this.setData({
          loading: false,
          errorMsg: (response && response.message) || '登录失败'
        })
        wx.showToast({ title: (response && response.message) || '登录失败', icon: 'none' })
      }
    })
    .catch(err => {
      this.setData({
        loading: false,
        errorMsg: (err && err.message) || '登录请求失败'
      })
      wx.showToast({ title: (err && err.message) || '登录请求失败', icon: 'none' })
    })
  },

  // 检查服务器状态
  checkServerStatus: function() {
    this.setData({
      'serverStatus.checking': true,
      'serverStatus.error': ''
    });
    
    // 记录当前API地址到调试信息
    this.setData({
      'debug.apiBaseUrl': app.globalData.apiBaseUrl
    });
    
    console.log('开始检查服务器状态，当前API地址:', app.globalData.apiBaseUrl);
    
    // 尝试多个端点，提高检测准确性
    this.performMultiEndpointCheck();
  },
  
  // 执行多端点检测
  performMultiEndpointCheck: function() {
    // 获取当前的API基础URL
    const apiBaseUrl = app.globalData.apiBaseUrl;
    // 设置检测端点
    const endpoints = [
      '/api/ping', 
      '/api/merchant/login_status',
      '/api/health'
    ];
    
    console.log('开始多端点检测...');
    
    // 首先检测根域名是否可访问
    this.checkRootDomain(apiBaseUrl, (rootAvailable) => {
      // 如果根域名可访问，继续检查API端点
      if (rootAvailable) {
        this.checkApiEndpoints(apiBaseUrl, endpoints, 0, {});
      } else {
        // 根域名无法访问
        this.setData({
          'serverStatus.isAvailable': false,
          'serverStatus.lastChecked': new Date().toLocaleTimeString(),
          'serverStatus.checking': false,
          'serverStatus.error': '无法连接到API服务器主域名'
        });
        
        // 检查是否是ngrok地址问题
        if (apiBaseUrl.includes('ngrok')) {
          // 提示ngrok地址可能过期
          this.detectAndSuggestNewNgrokUrl();
        }
      }
    });
  },
  
  // 检查根域名是否可访问
  checkRootDomain: function(url, callback) {
    console.log('检查根域名可访问性:', url);
    
    wx.request({
      url: url,
      method: 'GET',
      timeout: 5000,
      success: (res) => {
        console.log('根域名连接测试结果:', res);
        // 任何响应都视为成功，因为我们只关心域名是否可达
        callback(true);
      },
      fail: (err) => {
        console.error('根域名连接测试失败:', err);
        callback(false);
      }
    });
  },
  
  // 递归检查多个API端点
  checkApiEndpoints: function(baseUrl, endpoints, index, results) {
    // 如果已检查完所有端点，处理结果
    if (index >= endpoints.length) {
      this.handleEndpointCheckResults(results);
      return;
    }
    
    const endpoint = endpoints[index];
    console.log(`检查端点 [${index+1}/${endpoints.length}]:`, endpoint);
    
    wx.request({
      url: baseUrl + endpoint,
      method: 'GET',
      timeout: 5000,
      success: (res) => {
        console.log(`端点 ${endpoint} 检查结果:`, res);
        results[endpoint] = { success: true, status: res.statusCode };
      },
      fail: (err) => {
        console.error(`端点 ${endpoint} 检查失败:`, err);
        results[endpoint] = { success: false, error: err.errMsg };
      },
      complete: () => {
        // 继续检查下一个端点
        this.checkApiEndpoints(baseUrl, endpoints, index + 1, results);
      }
    });
  },
  
  // 处理多端点检测的结果
  handleEndpointCheckResults: function(results) {
    console.log('所有端点检查结果:', results);
    
    // 计算成功端点数量
    let successCount = 0;
    let totalEndpoints = 0;
    
    for (const endpoint in results) {
      totalEndpoints++;
      if (results[endpoint].success) {
        successCount++;
      }
    }
    
    // 根据成功率判断服务器状态
    const successRate = totalEndpoints > 0 ? successCount / totalEndpoints : 0;
    const isAvailable = successRate > 0; // 只要有一个成功就认为可用
    
    this.setData({
      'serverStatus.isAvailable': isAvailable,
      'serverStatus.lastChecked': new Date().toLocaleTimeString(),
      'serverStatus.checking': false,
      'serverStatus.successRate': Math.round(successRate * 100) + '%',
      'debug.endpointResults': JSON.stringify(results)
    });
    
    if (!isAvailable) {
      this.setData({
        'serverStatus.error': '所有API端点请求失败'
      });
      
      // 检查是否是ngrok地址问题
      if (app.globalData.apiBaseUrl.includes('ngrok')) {
        this.detectAndSuggestNewNgrokUrl();
      }
    }
  },
  
  // 检测并建议新的ngrok URL
  detectAndSuggestNewNgrokUrl: function() {
    const currentUrl = app.globalData.apiBaseUrl;
    
    // 尝试提取ngrok子域名部分
    const match = currentUrl.match(/(https?:\/\/)?([a-z0-9]+-[0-9.-]+)\.ngrok-free\.app/i);
    if (match && match[2]) {
      const subDomain = match[2];
      
      // 检测是否为已知的旧域名
      if (subDomain === '94d6-122-227-161-170') {
        // 直接提示使用新的已知域名
        wx.showModal({
          title: 'API地址需要更新',
          content: '检测到您使用的是旧版ngrok地址，请更新为新地址。\n\n新地址: 74d4-122-227-161-170.ngrok-free.app',
          confirmText: '更新',
          cancelText: '取消',
          success: (res) => {
            if (res.confirm) {
              // 自动更新为新地址
              const newUrl = currentUrl.replace('94d6-122-227-161-170', '74d4-122-227-161-170');
              app.updateApiUrl(newUrl);
              
              wx.showToast({
                title: 'API已更新',
                icon: 'success'
              });
              
              // 重新检查
              setTimeout(() => {
                this.checkServerStatus();
              }, 1000);
            }
          }
        });
      } else {
        // 一般提示
        wx.showModal({
          title: 'ngrok地址问题',
          content: 'ngrok地址可能已过期，请联系管理员获取最新地址，或输入新的地址。',
          confirmText: '输入地址',
          cancelText: '取消',
          success: (res) => {
            if (res.confirm) {
              app.showApiConfigDialog();
            }
          }
        });
      }
    }
  },
  
  // 测试登录API端点是否可用
  testLoginEndpoint: function() {
    console.log('测试登录API端点');
    wx.request({
      url: app.globalData.apiBaseUrl + '/api/merchant/login_status',
      method: 'GET',
      timeout: 5000,
      success: (res) => {
        console.log('登录API测试结果:', res);
        this.setData({
          'debug.loginApiStatus': '可用 [' + res.statusCode + ']'
        });
      },
      fail: (err) => {
        console.error('登录API测试失败:', err);
        this.setData({
          'debug.loginApiStatus': '不可用: ' + (err.errMsg || '未知错误')
        });
      }
    });
  },
  
  // 显示更新API地址提示
  showUpdateApiPrompt: function() {
    wx.showModal({
      title: 'API连接失败',
      content: '当前ngrok地址可能已过期，是否更新API地址？',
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
  
  // 手动配置API地址
  configApiUrl: function() {
    app.showApiConfigDialog();
  },

  // 微信登录
  wxLogin: function() {
    this.setData({ 
      loading: true,
      errorMsg: '',
      debug: {
        ...this.data.debug,
        wxCode: '',
        lastError: ''
      }
    })
    
    console.log('尝试微信登录...');
    
    // 先检查服务器状态
    if (!this.data.serverStatus.isAvailable) {
      // 如果服务器状态未知或不可用，先检查服务器
      this.checkServerStatus();
      // 如果上次检查是超过1分钟前，则再次检查
      const lastChecked = this.data.serverStatus.lastChecked;
      if (!lastChecked || (new Date() - new Date(lastChecked)) > 60000) {
        this.checkServerStatus();
      }
      
      // 如果最近检查过且连接失败，则提示错误
      if (this.data.serverStatus.lastChecked && !this.data.serverStatus.isAvailable) {
        wx.showModal({
          title: '服务器连接问题',
          content: '当前无法连接到服务器，API可能暂时不可用。是否尝试更新API地址或继续尝试登录？',
          confirmText: '继续尝试',
          cancelText: '更新地址',
          success: (res) => {
            if (!res.confirm) {
              // 用户选择更新地址
              this.setData({ loading: false });
              app.showApiConfigDialog();
              return;
            }
            // 用户选择继续，执行登录
            this.doWxLogin();
          }
        });
        return;
      }
    }
    
    // 正常执行登录流程
    this.doWxLogin();
  },
  
  // 执行微信登录的实际逻辑
  doWxLogin: function() {
    // 获取微信小程序信息
    try {
      const accountInfo = wx.getAccountInfoSync();
      console.log('当前小程序信息:', accountInfo);
    } catch (e) {
      console.error('获取小程序信息失败:', e);
    }
    
    wx.login({
      success: (res) => {
        console.log('wx.login成功:', res);
        if (res.code) {
          // 保存code到调试信息
          this.setData({
            debug: {
              ...this.data.debug,
              wxCode: res.code
            }
          });
          
          this.loginWithCode(res.code)
        } else {
          this.setData({ 
            loading: false,
            errorMsg: '获取微信登录码失败',
            debug: {
              ...this.data.debug,
              lastError: '未获取到code'
            }
          })
          
          wx.showToast({
            title: '微信登录失败',
            icon: 'none'
          })
        }
      },
      fail: (err) => {
        console.error('微信登录失败', err)
        this.setData({ 
          loading: false,
          errorMsg: '微信登录失败: ' + (err.errMsg || ''),
          debug: {
            ...this.data.debug,
            lastError: JSON.stringify(err)
          }
        })
        
        wx.showToast({
          title: '微信登录失败',
          icon: 'none'
        })
      }
    })
  },
  
  // 使用code登录
  loginWithCode: function(code) {
    // 按照API文档规定的路径
    const loginUrl = '/merchant/login';
    
    const payload = { code } // 使用 payload 作为变量名
    
    // 如果有商家ID，一并发送
    if (this.data.merchantId) {
      payload.merchant_id = parseInt(this.data.merchantId)
    }
    
    console.log('发送微信登录请求:', {url: loginUrl, data: payload });
    
    request({
      url: loginUrl,
      method: 'POST',
      data: payload
    })
    .then(response => { // response 是 { code, message, data } 由 utils/request.js 处理后返回
      console.log('登录接口响应:', response);

      if (response && response.code === 200 && response.data) {
        const loginData = response.data; 
        
        if (loginData.token && loginData.merchant) { 
          wx.setStorageSync('token', loginData.token);
          wx.setStorageSync('merchantInfo', loginData.merchant); 
          if (loginData.merchant.id) { 
            wx.setStorageSync('merchantId', loginData.merchant.id);
          }

          const appInstance = getApp(); 
          appInstance.globalData.isLoggedIn = true;
          appInstance.globalData.token = loginData.token;
          appInstance.globalData.merchantInfo = loginData.merchant; 
          if (loginData.merchant.id) { 
            appInstance.globalData.merchantId = loginData.merchant.id;
          }
          
          this.setData({
            'serverStatus.isAvailable': true,
            'serverStatus.lastChecked': new Date().toLocaleTimeString(),
            loading: false 
          });
          
          wx.showToast({
            title: '登录成功',
            icon: 'success',
            duration: 1500,
            success: () => {
              setTimeout(() => {
                wx.reLaunch({
                  url: '/pages/merchant_dashboard/merchant_dashboard'
                });
              }, 1500);
            }
          });
        } else {
          console.error('登录成功，但响应数据缺少 token 或 merchant 信息:', loginData); 
          this.setData({ 
            loading: false,
            errorMsg: '登录凭证获取失败，数据不完整',
            debug: { ...this.data.debug, lastError: '响应数据缺少token或merchant: ' + JSON.stringify(loginData) } 
          });
          wx.showToast({ title: '登录凭证获取失败', icon: 'none' });
        }
      } else {
        // 处理后端业务逻辑失败的情况 (code 非 200)
        console.error('登录接口业务逻辑失败或响应格式错误:', response);
        let errorMsgForUser = (response && response.message) ? response.message : '登录认证失败，请稍后重试';

        // 根据后端可能返回的特定错误信息进行更友好的提示
        if (response && response.message) {
          if (response.message.includes('商家ID不存在')) {
            errorMsgForUser = '您输入的商家ID不存在，请核实。';
          } else if (response.message.includes('已被其他微信账号绑定')) {
            errorMsgForUser = '该商家ID已被其他微信账号绑定，请联系商家管理员或使用正确的商家ID。';
          } else if (response.message.includes('未绑定任何商家账号')) { // 后端提示未绑定，且用户未输入ID
            errorMsgForUser = '您的微信尚未绑定商家。请输入您的商家ID进行登录/关联，或注册新商家。';
          } // 可以根据后端实际返回的错误信息增加更多的else if分支
        }

        this.setData({ 
          loading: false, 
          errorMsg: errorMsgForUser,
          debug: { ...this.data.debug, lastError: '业务逻辑失败: ' + JSON.stringify(response) }
        });
        // utils/request.js 应该已经处理了Toast，但如果特定错误信息需要更长时间或不同方式显示，可以在这里调整
        // wx.showToast({ title: errorMsgForUser, icon: 'none', duration: 3000 });
      }
    })
    .catch(err => {
      console.error('登录请求 .catch 处理:', err);
      let errorMsgToShow = (err && err.message) ? err.message : '登录请求发生错误，请检查网络或服务状态';
      
      // 进一步细化网络错误或 request.js reject 时传递的特定消息
      if (err && err.statusCode === 401 && err.message && err.message.includes('未绑定任何商家账号')) {
        // 这是假设 request.js 在OpenID未关联时reject(401)
        errorMsgToShow = '您的微信尚未绑定商家。请输入您的商家ID进行登录/关联，或注册新商家。';
      } else if (err && err.statusCode === 403 && err.message && err.message.includes('已被其他微信账号绑定')){
        errorMsgToShow = '该商家ID已被其他微信账号绑定，请联系商家管理员或使用正确的商家ID。';
      } else if (err && err.statusCode === 404 && err.message && err.message.includes('商家ID不存在')){
        errorMsgToShow = '您输入的商家ID不存在，请核实。';
      }
      // 保留原有网络错误处理
      if (err && err.errMsg && err.errMsg.includes('fail')) { 
          this.setData({
            'serverStatus.isAvailable': false,
            'serverStatus.lastChecked': new Date().toLocaleTimeString(),
            'serverStatus.error': err.errMsg || '连接失败'
          });
          const currentApiUrl = getApp().globalData.apiBaseUrl; 
          if (currentApiUrl && currentApiUrl.includes('ngrok')) {
            // 避免在Modal之上再弹Modal，如果request.js已处理ngrok提示，这里可以简化
            // setTimeout(() => { this.showUpdateApiPrompt(); }, 1000); 
          }
      }

      this.setData({ 
        loading: false, 
        errorMsg: errorMsgToShow, 
        debug: { ...this.data.debug, lastError: JSON.stringify(err) }
      });

      // 针对"未找到关联的商家账号"这类后端通过业务逻辑（非200 code）返回，并在 request.js 中被 reject 的情况
      // 或者，如果后端在 .then 中返回特定 code (非200)，已经在上面的 .then() 的 else 分支处理了
      // 此处的判断主要针对 request.js 直接 reject 且带有特定 message 的情况
      if (errorMsgToShow.includes('未绑定任何商家账号') || errorMsgToShow.includes('未关联')) {
        wx.showModal({
          title: '操作提示',
          content: errorMsgToShow, // 显示更具体的错误信息
          confirmText: '去注册',
          cancelText: '输入ID',
          success: (res) => {
            if (res.confirm) {
              this.goRegister();
            } else {
              // 用户选择输入ID，可以不做操作，因为输入框仍在页面上
              this.setData({ errorMsg: '' }); // 清空错误提示，鼓励用户输入
            }
          }
        });
      } else if (errorMsgToShow.includes('已被其他微信账号绑定') || errorMsgToShow.includes('商家ID不存在')) {
        // 对于这类明确的错误，直接用 Toast 或 Modal 提示，不一定需要跳转
        wx.showModal({
            title: '登录遇到问题',
            content: errorMsgToShow,
            showCancel: false,
            confirmText: '知道了'
        });
      }
      // 保留: utils/request.js 会处理大部分通用Toast
    })
    .finally(() => {
      // 确保 loading 状态在所有情况下（成功、业务失败、请求失败）都被重置
      // 之前的分支已经分别处理了 this.setData({loading: false})
      // 为避免冗余，可以考虑统一在这里处理，或确保所有分支都正确设置了
      if (this.data.loading) { // 如果在之前的流程中 loading 状态没有被设置为 false
          this.setData({ loading: false });
          console.log('finally block: resetting loading state.');
      }
    });
  },

  // 跳转到注册页面
  goRegister: function() {
    console.log('跳转到商家注册页面');
    wx.navigateTo({
      url: '/pages/merchant_register/merchant_register'
    })
  },
  
  // 显示/隐藏调试信息
  toggleDebugInfo: function() {
    this.setData({
      showDebugInfo: !this.data.showDebugInfo
    });
  },
  
  // 仅用于测试 - 模拟登录请求
  testApiDirect: function() {
    // 获取最新code
    const latestCode = this.data.debug.wxCode || 'test_direct_code';
    const merchantId = this.data.merchantId || '';
    
    // 准备请求数据
    const requestData = { code: latestCode };
    if (merchantId) {
      requestData.merchant_id = parseInt(merchantId);
    }
    
    console.log('发送直接API测试请求:', requestData);
    
    wx.request({
      url: app.globalData.apiBaseUrl + '/api/merchant/login',
      method: 'POST',
      data: requestData,
      header: {
        'Content-Type': 'application/json'
      },
      success: (res) => {
        console.log('直接请求测试结果:', res);
        
        // 检查是否是预期的业务错误（未找到商家）
        const isExpectedError = res.data && 
                              (res.data.code === 400 || res.data.code === 401) && 
                              res.data.message && 
                              res.data.message.includes('未找到关联的商家');
        
        let resultMessage = '';
        if (isExpectedError) {
          resultMessage = '成功：返回预期的业务错误，API工作正常。\n\n';
        }
        resultMessage += JSON.stringify(res.data, null, 2);
        
        this.setData({
          debug: {
            ...this.data.debug,
            directTestResult: resultMessage
          }
        });
      },
      fail: (err) => {
        console.error('直接请求测试失败:', err);
        this.setData({
          debug: {
            ...this.data.debug,
            directTestResult: 'FAIL: ' + JSON.stringify(err)
          }
        });
      }
    });
  },

  // 检测API地址变更问题
  detectApiUrlChanges: function() {
    const currentApiUrl = app.globalData.apiBaseUrl;
    
    // 如果是ngrok地址
    if (currentApiUrl.includes('ngrok')) {
      console.log('检测到使用ngrok地址，检查是否需要更新...');
      
      // 尝试提取ngrok子域名部分
      const match = currentApiUrl.match(/(https?:\/\/)?([a-z0-9]+-[0-9.-]+)\.ngrok-free\.app/i);
      if (match && match[2]) {
        const subDomain = match[2];
        
        // 检查是否为已知的过期域名
        if (subDomain === '94d6-122-227-161-170') {
          console.log('检测到使用已知的过期ngrok域名，提示更新');
          
          // 延迟显示提示，避免与其他操作冲突
          setTimeout(() => {
            wx.showModal({
              title: '需要更新API地址',
              content: '当前使用的ngrok地址(94d6-122-227-161-170)已过期。您需要更新为最新的地址(74d4-122-227-161-170)才能正常使用。',
              confirmText: '立即更新',
              cancelText: '稍后',
              success: (res) => {
                if (res.confirm) {
                  // 自动更新为新地址
                  const newUrl = currentApiUrl.replace('94d6-122-227-161-170', '74d4-122-227-161-170');
                  app.updateApiUrl(newUrl);
                  
                  wx.showToast({
                    title: 'API地址已更新',
                    icon: 'success'
                  });
                  
                  // 重新加载页面
                  setTimeout(() => {
                    this.checkServerStatus();
                  }, 1000);
                }
              }
            });
          }, 1000);
        }
      }
    }
  }
})
