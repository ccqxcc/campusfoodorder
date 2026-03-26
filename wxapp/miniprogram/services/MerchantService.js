/**
 * 用户端：浏览商家（内部委托 utils/api，便于页面统一从 services 引用）
 */
const api = require('../utils/api');

function list(params) {
  return api.merchant.getMerchants(params);
}

function getDetail(merchantId) {
  return api.merchant.getMerchantDetail(merchantId);
}

function getFoods(merchantId, params) {
  return api.merchant.getMerchantFoods(merchantId, params);
}

module.exports = {
  list,
  getDetail,
  getFoods,
};
