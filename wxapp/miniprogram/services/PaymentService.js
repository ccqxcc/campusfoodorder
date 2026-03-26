/**
 * 用户端：支付预下单等（委托 utils/api）
 * 订单维度「标记已支付」请用 OrderService.pay
 */
const api = require('../utils/api');

function createPayment(data) {
  return api.payment.createPayment(data);
}

function getPaymentStatus(orderId) {
  return api.payment.getPaymentStatus(orderId);
}

module.exports = {
  createPayment,
  getPaymentStatus,
};
