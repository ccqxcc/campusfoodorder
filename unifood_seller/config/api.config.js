/**
 * 商家端 API 环境配置（单一入口，避免 app.js / request.js 写死 IP）
 *
 * 使用方式：
 * 1. 修改 ACTIVE；
 * 2. 或在微信 Storage 写入 apiBaseUrl = 后端根地址（不含 /api）覆盖（与 app.onLaunch 逻辑一致）。
 */

const ENVIRONMENTS = {
  dev: {
    apiRoot: 'http://192.168.31.11:5000'
  },
  staging: {
    apiRoot: 'https://your-staging.example.com'
  },
  prod: {
    apiRoot: 'https://your-prod.example.com'
  }
};

const ACTIVE = 'dev';

function normalizeRoot(url) {
  if (!url || typeof url !== 'string') return '';
  let u = url.trim();
  if (u.endsWith('/')) u = u.slice(0, -1);
  return u;
}

function getStoredApiRoot() {
  try {
    return normalizeRoot(wx.getStorageSync('apiBaseUrl') || '');
  } catch (e) {
    return '';
  }
}

function getAppGlobalApiRoot() {
  try {
    const app = typeof getApp === 'function' && getApp();
    if (app && app.globalData && app.globalData.apiBaseUrl) {
      return normalizeRoot(app.globalData.apiBaseUrl);
    }
  } catch (e) {}
  return '';
}

function getDefaultApiRoot() {
  const env = ENVIRONMENTS[ACTIVE] || ENVIRONMENTS.dev;
  return normalizeRoot((env && env.apiRoot) || '');
}

/** 后端根地址，不含 /api */
function getApiRoot() {
  return getStoredApiRoot() || getAppGlobalApiRoot() || getDefaultApiRoot();
}

module.exports = {
  ACTIVE,
  ENVIRONMENTS,
  normalizeRoot,
  getDefaultApiRoot,
  getApiRoot
};
