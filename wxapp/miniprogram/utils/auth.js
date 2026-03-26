// 认证工具类
const api = require('./api');

// 用户登录，返回Promise
const login = (userInfo) => {
  return new Promise((resolve, reject) => {
    console.log('auth.js: 开始登录流程');

    // 如果已经提供了用户信息，直接使用
    if (userInfo) {
      console.log('auth.js: 使用提供的用户信息');
      // 调用微信登录接口获取code
      wx.login({
        success: (res) => {
          if (res.code) {
            // 调用后端登录接口
            loginWithCodeAndUserInfo(res.code, userInfo)
              .then(resolve)
              .catch(reject);
          } else {
            wx.showToast({
              title: '微信登录失败',
              icon: 'none'
            });
            reject(new Error('微信登录失败'));
          }
        },
        fail: (err) => {
          wx.showToast({
            title: '微信登录失败',
            icon: 'none'
          });
          reject(err);
        }
      });
    } else {
      console.log('auth.js: 未提供用户信息，尝试获取');
      // 调用微信登录接口获取code
      wx.login({
        success: (res) => {
          if (res.code) {
            // 获取微信用户信息
            wx.getUserProfile({
              desc: '用于完善会员资料',
              success: (userInfoRes) => {
                // 调用后端登录接口
                loginWithCodeAndUserInfo(res.code, userInfoRes.userInfo)
                  .then(resolve)
                  .catch(reject);
              },
              fail: (err) => {
                console.error('auth.js: 获取用户信息失败，尝试使用默认用户信息', err);

                // 使用默认用户信息
                const defaultUserInfo = {
                  nickName: '微信用户',
                  avatarUrl: 'https://mmbiz.qpic.cn/mmbiz/icTdbqWNOwNRna42FI242Lcia07jQodd2FJGIYQfG0LAJGFxM4FbnQP6yfMxBgJ0F3YRqJCJ1aPAK2dQagdusBZg/0',
                  gender: 0,
                  country: '',
                  province: '',
                  city: ''
                };

                // 调用后端登录接口
                loginWithCodeAndUserInfo(res.code, defaultUserInfo)
                  .then(resolve)
                  .catch(reject);
              }
            });
          } else {
            wx.showToast({
              title: '微信登录失败',
              icon: 'none'
            });
            reject(new Error('微信登录失败'));
          }
        },
        fail: (err) => {
          wx.showToast({
            title: '微信登录失败',
            icon: 'none'
          });
          reject(err);
        }
      });
    }
  });
};

// 使用code和用户信息登录
const loginWithCodeAndUserInfo = (code, userInfo) => {
  return new Promise((resolve, reject) => {
    console.log('auth.js: 调用后端登录接口', code, userInfo);

    api.user.login(code, userInfo)
      .then((result) => {
        console.log('auth.js: 登录成功', result);
        // 保存token和用户信息
        wx.setStorageSync('token', result.data.token);
        wx.setStorageSync('userInfo', result.data.user);
        try {
          const app = getApp();
          if (app && app.globalData) {
            app.globalData.isLoggedIn = true;
            app.globalData.userInfo = result.data.user;
          }
        } catch (e) {
          /* ignore */
        }
        try {
          require('../store/userStore').emit();
        } catch (e) {
          /* ignore */
        }
        resolve(result.data);
      })
      .catch((error) => {
        console.error('auth.js: 登录失败', error);
        reject(error);
      });
  });
};

// 检查登录状态
const checkLoginStatus = () => {
  return new Promise((resolve) => {
    // 检查本地是否有token
    const token = wx.getStorageSync('token');
    if (!token) {
      resolve(false);
      return;
    }

    // 验证token有效性
    api.user.checkToken()
      .then(() => {
        resolve(true);
      })
      .catch(() => {
        // token无效，清除本地存储
        logout();
        resolve(false);
      });
  });
};

/**
 * 退出登录
 * @param {{ clearWxIdentity?: boolean }} options clearWxIdentity 默认 true：清除本地缓存的 openid，避免下次静默绑到「别的账号」；为 false 时保留（仅用于未登录态同步 UI，勿与显式退出混用）
 */
const logout = (options = {}) => {
  const clearWxIdentity = options.clearWxIdentity !== false;

  wx.removeStorageSync('token');
  wx.removeStorageSync('userInfo');
  if (clearWxIdentity) {
    wx.removeStorageSync('wxIdentityInfo');
  }
  try {
    const app = getApp();
    if (app && app.globalData) {
      app.globalData.isLoggedIn = false;
      app.globalData.userInfo = null;
    }
  } catch (e) {
    // getApp 在极少数时机不可用
  }
  try {
    require('../store/userStore').emit();
  } catch (e) {
    /* ignore */
  }
};

// 获取本地存储的用户信息
const getUserInfo = () => {
  return wx.getStorageSync('userInfo') || null;
};

// 获取Token
const getToken = () => {
  return wx.getStorageSync('token') || '';
};

// 获取微信标识信息
const getWxIdentityInfo = () => {
  return wx.getStorageSync('wxIdentityInfo') || null;
};

// 导出认证工具类
module.exports = {
  login,
  checkLoginStatus,
  logout,
  getUserInfo,
  getToken,
  getWxIdentityInfo
};