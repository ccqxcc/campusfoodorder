/**
 * 用户端：订单与「拼单中」列表（委托 utils/api）
 */
const api = require('../utils/api');
const GroupOrderService = require('./GroupOrderService');

function list(params) {
  return api.order.getOrders(params);
}

function getDetail(orderId) {
  return api.order.getOrderDetail(orderId);
}

function create(data) {
  return api.order.createOrder(data);
}

function cancel(orderId) {
  return api.order.cancelOrder(orderId);
}

function confirm(orderId) {
  return api.order.confirmOrder(orderId);
}

function pay(orderId, paymentMethod) {
  return api.order.payOrder(orderId, paymentMethod);
}

function getCount() {
  return api.order.getOrderCount();
}

/** 我的订单页「拼单中」Tab */
function listUserPendingGroups(params) {
  return GroupOrderService.listMyPending(params);
}

function removeRecord(orderId) {
  return api.order.deleteOrder(orderId);
}

module.exports = {
  list,
  getDetail,
  create,
  cancel,
  confirm,
  pay,
  getCount,
  listUserPendingGroups,
  removeRecord,
};
