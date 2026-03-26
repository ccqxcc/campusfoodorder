/**
 * 用户全局状态：与 utils/auth 共用本地 token/userInfo，提供统一读接口与订阅。
 * 登录/登出后务必触发 emit（已在 auth、api 401、login 页、app 启动检查中接入）。
 */
const auth = require('../utils/auth');

const listeners = new Set();

function getSnapshot() {
  const userInfo = auth.getUserInfo();
  const token = auth.getToken();
  return {
    userInfo,
    token,
    isLoggedIn: !!(token && userInfo)
  };
}

function emit() {
  const snapshot = getSnapshot();
  listeners.forEach((fn) => {
    try {
      fn(snapshot);
    } catch (e) {
      console.warn('userStore listener error', e);
    }
  });
}

function subscribe(listener) {
  listeners.add(listener);
  listener(getSnapshot());
  return () => listeners.delete(listener);
}

/** 合并写入本地用户资料并通知订阅方（如「我的」拉取详情后） */
function updateLocalUser(partial) {
  if (!partial || typeof partial !== 'object') return;
  const cur = auth.getUserInfo() || {};
  const next = { ...cur, ...partial };
  wx.setStorageSync('userInfo', next);
  try {
    const app = getApp();
    if (app && app.globalData) {
      app.globalData.userInfo = next;
      app.globalData.isLoggedIn = true;
    }
  } catch (e) {
    /* getApp 不可用时忽略 */
  }
  emit();
}

function logout(options) {
  auth.logout(options);
  emit();
}

module.exports = {
  subscribe,
  emit,
  getSnapshot,
  updateLocalUser,
  logout,
  getUserInfo: () => auth.getUserInfo(),
  getToken: () => auth.getToken(),
  isLoggedIn: () => getSnapshot().isLoggedIn
};
