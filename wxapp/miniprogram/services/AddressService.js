/**
 * 用户端：收货地址 API（委托 utils/api）
 */
const api = require('../utils/api');

function list() {
  return api.address.getAddresses();
}

function add(data) {
  return api.address.addAddress(data);
}

function update(addressId, data) {
  return api.address.updateAddress(addressId, data);
}

function remove(addressId) {
  return api.address.deleteAddress(addressId);
}

function setDefault(addressId) {
  return api.address.setDefaultAddress(addressId);
}

module.exports = {
  list,
  add,
  update,
  remove,
  setDefault,
};
