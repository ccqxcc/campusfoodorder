/**
 * 学生端 API 环境配置（单一入口，避免 utils/api.js 写死 IP）
 *
 * 使用方式：
 * 1. 修改下方 ACTIVE 为 'dev' | 'staging' | 'prod' 之一；
 * 2. 或在对应环境的 apiRoot 中填写你的机器 IP/域名（须含协议，如 http://192.168.x.x:5000）；
 * 3. 运行时覆盖：在微信开发者工具 → Storage → 写入 key=apiBaseUrl，value=后端根地址（不含 /api），
 *    与商家端约定一致，便于真机联调。
 */

const ENVIRONMENTS = {
  dev: {
    // 本地 Flask 默认端口 5000；请改为本机局域网 IP 供真机访问
    apiRoot: 'http://192.168.31.11:5000'
  },
  staging: {
    apiRoot: 'https://your-staging.example.com'
  },
  prod: {
    apiRoot: 'https://your-prod.example.com'
  }
};

/** 当前使用的环境键 */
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

/**
 * 后端根地址，不含 /api。例：http://127.0.0.1:5000
 * 优先级：Storage(apiBaseUrl) > App.globalData.apiBaseUrl > 当前环境预设
 */
function getApiRoot() {
  return getStoredApiRoot() || getAppGlobalApiRoot() || getDefaultApiRoot();
}

/** 学生端 HTTP 请求基址（含 /api），供 api.js 拼接 /merchants 等路径 */
function getStudentApiBaseUrl() {
  const root = getApiRoot();
  return root ? `${root}/api` : '';
}

/**
 * 持久化后端根地址（不含 /api），并同步到 App.globalData
 */
function persistApiRoot(root) {
  const r = normalizeRoot(root);
  if (!r) return false;
  try {
    wx.setStorageSync('apiBaseUrl', r);
  } catch (e) {
    return false;
  }
  try {
    const app = typeof getApp === 'function' && getApp();
    if (app && app.globalData) {
      app.globalData.apiBaseUrl = r;
    }
  } catch (e) {}
  return true;
}

module.exports = {
  ACTIVE,
  ENVIRONMENTS,
  normalizeRoot,
  getDefaultApiRoot,
  getApiRoot,
  getStudentApiBaseUrl,
  persistApiRoot
};
