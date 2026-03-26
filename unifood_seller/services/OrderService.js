/**
 * 商家端：订单列表与接单/拒单/完成配送
 */
const { request } = require('../utils/request');

function list(params) {
  return request({ url: '/merchant/orders', method: 'GET', data: params || {} });
}

function accept(orderId) {
  return request({ url: `/merchant/orders/${orderId}/accept`, method: 'POST' });
}

function complete(orderId) {
  return request({ url: `/merchant/orders/${orderId}/complete`, method: 'POST' });
}

function reject(orderId, reason) {
  return request({
    url: `/merchant/orders/${orderId}/reject`,
    method: 'POST',
    data: { reason: reason || '' },
  });
}

module.exports = {
  list,
  accept,
  complete,
  reject,
};
