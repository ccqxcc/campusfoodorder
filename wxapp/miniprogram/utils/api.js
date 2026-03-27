// API请求封装工具类
const apiConfig = require('../config/api.config.js');

/** 当前请求基址（含 /api），每次请求重新解析，支持 Storage 覆盖 */
const getRequestBaseUrl = () => apiConfig.getStudentApiBaseUrl();

// 检查URL是否为占位符或无效
const isBadBaseUrl = (url) => {
  if (!url || typeof url !== 'string') return true;
  return url.includes('example.com') || url.includes('your-staging') || url.includes('your-prod');
};
// 防止401时重复跳转登录页
let isRedirectingToLogin = false;

const clearLoginStateAndRedirect = () => {
  wx.removeStorageSync('token');
  wx.removeStorageSync('userInfo');
  wx.removeStorageSync('wxIdentityInfo');

  try {
    const app = getApp();
    if (app && app.globalData) {
      app.globalData.isLoggedIn = false;
      app.globalData.userInfo = null;
    }
  } catch (e) {
    /* ignore */
  }
  try {
    require('../store/userStore').emit();
  } catch (e) {
    /* ignore */
  }

  if (isRedirectingToLogin) return;
  isRedirectingToLogin = true;

  showError('登录已过期，请重新登录');

  wx.navigateTo({
    url: '/pages/login/login',
    complete: () => {
      setTimeout(() => {
        isRedirectingToLogin = false;
      }, 1000);
    }
  });
};

// 请求方法封装
const request = (url, method, data = {}, needToken = true) => {
  const BASE_URL = getRequestBaseUrl();
  if (isBadBaseUrl(BASE_URL)) {
    console.warn('API 基址未配置或为占位符，请在 miniprogram/config/api.config.js 中设置 ACTIVE 对应环境的 apiRoot');
    return Promise.reject({
      code: 500,
      message: '请在 config/api.config.js 中配置后端地址，或写入 Storage：apiBaseUrl'
    });
  }

  return new Promise((resolve, reject) => {
    const doRequest = (hasRetried401 = false) => {
      const baseUrl = getRequestBaseUrl();
      // 每次请求前读取最新token，避免重登录后还用旧token
      const token = wx.getStorageSync('token') || '';

      // 设置请求头
      const header = {
        'content-type': 'application/json'
      };

      // 如果需要token认证，则添加Authorization请求头
      if (needToken && token) {
        header['Authorization'] = `Bearer ${token}`;
      }

      // 输出请求信息，方便调试
      console.log(`[API请求] ${method} ${baseUrl}${url}`, { data, header, hasRetried401 });

      wx.request({
        url: `${baseUrl}${url}`,
        method,
        data,
        header,
        success: (res) => {
          // 输出响应信息，方便调试
          console.log(`[API响应] ${method} ${url}`, res);

          // 判断HTTP状态码
          if (res.statusCode >= 200 && res.statusCode < 300) {
            // 成功的HTTP状态
            const payload = res.data;
            // 统一约定：业务体为 { code, message, data }；code===200 为成功
            if (payload && typeof payload === 'object' && payload.code !== undefined) {
              const c = Number(payload.code);
              if (c === 200) {
                resolve({
                  code: 200,
                  message: payload.message != null ? payload.message : '操作成功',
                  data: payload.data !== undefined ? payload.data : null
                });
              } else {
                showError(payload.message || '请求失败');
                reject({
                  code: c,
                  message: payload.message || '请求失败',
                  data: payload.data !== undefined ? payload.data : null
                });
              }
            } else {
              // 极少数未包装响应：规范化为统一结构
              resolve({
                code: 200,
                message: 'success',
                data: payload
              });
            }
            return;
          }

          if (res.statusCode === 401) {
            // 401自动恢复：有token时先自动重试一次，抖动恢复后可避免打断用户
            if (needToken && token && !hasRetried401) {
              doRequest(true);
              return;
            }

            // 重试后仍401，统一清理并跳登录
            clearLoginStateAndRedirect();
            reject({
              code: 401,
              message: '登录已过期',
              data: null
            });
            return;
          }

          // 其他HTTP错误：尽量解析后端 JSON 业务码
          const errBody = res.data;
          if (errBody && typeof errBody === 'object' && errBody.code !== undefined) {
            showError(errBody.message || `请求失败(${res.statusCode})`);
            reject({
              code: Number(errBody.code),
              message: errBody.message || '请求失败',
              data: errBody.data !== undefined ? errBody.data : null
            });
            return;
          }
          showError(`请求失败(${res.statusCode})`);
          reject({
            code: res.statusCode,
            message: `HTTP ${res.statusCode}`,
            data: errBody
          });
        },
        fail: (err) => {
          // 输出错误信息，方便调试
          console.error(`[API错误] ${method} ${url}`, err);
          showError('网络错误，请检查网络连接');
          reject({
            code: 0,
            message: (err && err.errMsg) || '网络错误',
            data: null,
            originalError: err
          });
        }
      });
    };

    doRequest(false);
  });
};

// 错误提示
const showError = (message) => {
  wx.showToast({
    title: message,
    icon: 'none',
    duration: 2000
  });
};

// API接口定义
const api = {
  // 应用配置相关
  config: {
    // 获取应用配置（包括轮播图等）
    getAppConfig: () => {
      return request('/config/app', 'GET');
    },

    // 获取商家分类
    getMerchantCategories: () => {
      return request('/config/merchant_categories', 'GET');
    },

    // 获取校区列表
    getCampusList: () => {
      return request('/config/campus', 'GET');
    }
  },

  // 用户认证相关
  user: {
    // 微信一键登录（基础版）
    login: (code, userInfo) => {
      return request('/user/login', 'POST', { code, user_info: userInfo }, false);
    },

    // 微信一键登录（带身份识别）
    loginWithIdentity: (params) => {
      // 构建请求参数
      const requestData = {
        code: params.code,
        user_info: params.userInfo
      };

      // 如果有openid，添加到请求中
      if (params.openid) {
        requestData.openid = params.openid;
      }

      return request('/user/login', 'POST', requestData, false);
    },

    // 获取用户信息
    getUserInfo: () => {
      return request('/user/info', 'GET');
    },

    // 更新用户信息
    updateUserInfo: (data) => {
      return request('/user/info', 'PUT', data);
    },

    // 检查Token有效性
    checkToken: () => {
      return request('/user/check_token', 'GET');
    },

    // 最近下过单的商家（首页「最近买过」，需登录）
    getRecentOrderedMerchants: (params) => {
      return request('/user/merchants/recent', 'GET', params || {});
    },

    // 测试环境：用户名密码注册（后端 ENABLE_TEST_USER_PASSWORD_AUTH 开启时可用）
    registerWithPassword: (username, password, nickname) => {
      return request(
        '/user/register/password',
        'POST',
        { username, password, nickname: nickname || '' },
        false
      );
    },

    // 测试环境：用户名密码登录
    loginWithPassword: (username, password) => {
      return request(
        '/user/login/password',
        'POST',
        { username, password },
        false
      );
    }
  },

  // 地址管理相关API
  address: {
    // 获取地址列表
    getAddresses: () => {
      return request('/user/addresses', 'GET');
    },

    // 添加地址
    addAddress: (data) => {
      return request('/user/addresses', 'POST', data);
    },

    // 更新地址
    updateAddress: (addressId, data) => {
      return request(`/user/addresses/${addressId}`, 'PUT', data);
    },

    // 删除地址
    deleteAddress: (addressId) => {
      return request(`/user/addresses/${addressId}`, 'DELETE');
    },

    // 设置默认地址
    setDefaultAddress: (addressId) => {
      return request(`/user/addresses/${addressId}/default`, 'PUT');
    }
  },

  // 商家相关API
  merchant: {
    // 获取商家列表
    getMerchants: (params) => {
      return request('/merchants', 'GET', params);
    },

    // 获取商家详情
    getMerchantDetail: (merchantId) => {
      return request(`/merchants/${merchantId}`, 'GET');
    },

    // 获取商家菜品列表
    getMerchantFoods: (merchantId, params) => {
      return request(`/merchants/${merchantId}/foods`, 'GET', params);
    }
  },

  // 拼单相关API
  groupOrder: {
    // 获取附近可加入的拼单
    getNearbyGroupOrders: (params) => {
      return request('/group_orders/nearby', 'GET', params);
    },

    // 创建拼单
    createGroupOrder: (data) => {
      return request('/group_orders', 'POST', data);
    },

    // 加入拼单
    joinGroupOrder: (groupOrderId, data) => {
      return request(`/group_orders/${groupOrderId}/join`, 'POST', data);
    },

    // 通过分享码加入拼单
    joinByShareCode: (data) => {
      return request('/group_orders/join_by_code', 'POST', data);
    },

    // 获取拼单详情
    getGroupOrderDetail: (groupOrderId) => {
      return request(`/group_orders/${groupOrderId}`, 'GET');
    },

    // 取消拼单（创建者）
    cancelGroupOrder: (groupOrderId) => {
      return request(`/group_orders/${groupOrderId}/cancel`, 'POST');
    },

    // 退出拼单（非创建者）
    quitGroupOrder: (groupOrderId) => {
      return request(`/group_orders/${groupOrderId}/quit`, 'POST');
    },

    // 放弃未支付的参团席位（离开支付页时调用）
    abandonUnpaidGroupSlot: (groupOrderId, data = {}) => {
      return request(`/group_orders/${groupOrderId}/abandon_unpaid`, 'POST', data);
    },

    // 新增：获取我的"拼单中"（未成团）列表
    getMyPendingGroups: (params) => {
      return request('/user/group_orders/pending', 'GET', params);
    },

    // 新增：轻量级拼单状态查询
    getGroupOrderStatusUpdates: (params) => {
      return request('/group_orders/status_updates', 'GET', params);
    }
  },

  // 订单相关API
  order: {
    // 创建订单
    createOrder: (data) => {
      return request('/orders', 'POST', data);
    },

    // 获取订单列表
    getOrders: (params) => {
      return request('/orders', 'GET', params);
    },

    // 获取订单详情
    getOrderDetail: (orderId) => {
      return request(`/orders/${orderId}`, 'GET');
    },

    // 取消订单
    cancelOrder: (orderId) => {
      return request(`/orders/${orderId}/cancel`, 'PUT');
    },

    // 支付订单
    payOrder: (orderId, paymentMethod) => {
      return request(`/orders/${orderId}/pay`, 'POST', { payment_method: paymentMethod });
    },

    // 确认收货
    confirmOrder: (orderId) => {
      return request(`/orders/${orderId}/confirm`, 'POST');
    },

    // 获取订单统计数据
    getOrderCount: () => {
      return request('/orders/count', 'GET');
    },

    // 消费统计（周期与商家销售统计参数一致）
    getConsumptionStatistics: (params) => {
      return request('/user/statistics/consumption', 'GET', params || {});
    },

    // 删除订单记录（若后端未开放则返回 404）
    deleteOrder: (orderId) => {
      return request(`/orders/${orderId}`, 'DELETE');
    }
  },

  // 支付相关API
  payment: {
    // 创建支付订单
    createPayment: (data) => {
      return request('/payment/create', 'POST', data);
    },

    // 查询支付状态
    getPaymentStatus: (orderId) => {
      return request(`/payment/status/${orderId}`, 'GET');
    }
  },

  // 新增：收藏夹相关API
  favorites: {
    // 添加商家到收藏夹
    addMerchantToFavorites: (merchantId) => {
      return request('/user/favorites/merchants', 'POST', { merchant_id: merchantId });
    },
    // 从收藏夹移除商家
    removeMerchantFromFavorites: (merchantId) => {
      return request(`/user/favorites/merchants/${merchantId}`, 'DELETE');
    },
    // 检查商家是否已被收藏
    checkMerchantFavoriteStatus: (merchantId) => {
      return request(`/user/favorites/merchants/${merchantId}/status`, 'GET');
    },
    // 获取用户收藏的商家列表
    getFavoriteMerchants: (params) => {
      return request('/user/favorites/merchants', 'GET', params);
    }
  },

  // 获取当前 HTTP 基址（含 /api），供 WebSocket 等推导根地址
  getBaseUrl: () => getRequestBaseUrl(),

  /** 获取后端根地址（不含 /api） */
  getApiRoot: () => apiConfig.getApiRoot(),

  /** 持久化后端根地址（不含 /api） */
  setApiRoot: (root) => apiConfig.persistApiRoot(root)
};

// 导出API工具类
module.exports = api;