/**
 * 商家详情单例缓存：多页面共享同一份详情，更新后通过 subscribe 通知。
 */
const MerchantService = require('../services/MerchantService');

/** @type {Map<string, { data: object, fetchedAt: number }>} */
const cache = new Map();
const listeners = new Set();

function notify(payload) {
  listeners.forEach((fn) => {
    try {
      fn(payload);
    } catch (e) {
      console.warn('merchantStore listener error', e);
    }
  });
}

function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function getMerchantInfo(merchantId) {
  const row = cache.get(String(merchantId));
  return row && row.data ? row.data : null;
}

/**
 * 写入商家信息并通知订阅者。
 * @param {{ merge?: boolean }} options merge 默认 true（与缓存合并）；全量接口结果可传 merge: false
 */
function setMerchantInfo(merchantId, info, options = {}) {
  if (info == null || typeof info !== 'object') return;
  const { merge = true } = options;
  const id = String(merchantId);
  const prev = merge ? getMerchantInfo(merchantId) || {} : {};
  const merged = {
    ...prev,
    ...info,
    id: info.id != null ? info.id : Number(merchantId) || merchantId
  };
  cache.set(id, { data: merged, fetchedAt: Date.now() });
  notify({ type: 'merchant', merchantId: id, merchant: merged });
}

function invalidateMerchant(merchantId) {
  const id = String(merchantId);
  cache.delete(id);
  notify({ type: 'invalidate', merchantId: id });
}

/**
 * 保证内存中有商家详情；已有缓存且非 force 时直接返回缓存。
 */
async function ensureMerchantDetail(merchantId, options = {}) {
  const { force = false } = options;
  const id = String(merchantId);
  if (!force) {
    const row = cache.get(id);
    if (row && row.data) return row.data;
  }

  const res = await MerchantService.getDetail(merchantId);
  if (res.code === 200 && res.data) {
    setMerchantInfo(merchantId, res.data, { merge: false });
    return res.data;
  }

  const msg = (res && res.message) || '获取商家信息失败';
  notify({ type: 'error', merchantId: id, message: msg });
  throw new Error(msg);
}

module.exports = {
  subscribe,
  getMerchantInfo,
  setMerchantInfo,
  invalidateMerchant,
  ensureMerchantDetail
};
