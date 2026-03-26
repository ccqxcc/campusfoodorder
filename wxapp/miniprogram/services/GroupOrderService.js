/**
 * 用户端：拼单相关 API（委托 utils/api）
 */
const api = require('../utils/api');

function getNearby(params) {
  return api.groupOrder.getNearbyGroupOrders(params);
}

function create(data) {
  return api.groupOrder.createGroupOrder(data);
}

function join(groupOrderId, data) {
  return api.groupOrder.joinGroupOrder(groupOrderId, data);
}

function joinByShareCode(data) {
  return api.groupOrder.joinByShareCode(data);
}

function getDetail(groupOrderId) {
  return api.groupOrder.getGroupOrderDetail(groupOrderId);
}

function cancel(groupOrderId) {
  return api.groupOrder.cancelGroupOrder(groupOrderId);
}

function quit(groupOrderId) {
  return api.groupOrder.quitGroupOrder(groupOrderId);
}

function abandonUnpaid(groupOrderId, data) {
  return api.groupOrder.abandonUnpaidGroupSlot(groupOrderId, data || {});
}

function listMyPending(params) {
  return api.groupOrder.getMyPendingGroups(params);
}

function getStatusUpdates(params) {
  return api.groupOrder.getGroupOrderStatusUpdates(params);
}

module.exports = {
  getNearby,
  create,
  join,
  joinByShareCode,
  getDetail,
  cancel,
  quit,
  abandonUnpaid,
  listMyPending,
  getStatusUpdates,
};
