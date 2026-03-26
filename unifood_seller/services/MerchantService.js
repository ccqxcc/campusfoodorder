/**
 * 商家端：商家资料与经营概览 API（封装 request，页面只关心业务）
 */
const { request } = require('../utils/request');

function getInfo() {
  return request({ url: '/merchant/info', method: 'GET' });
}

function updateInfo(data) {
  return request({ url: '/merchant/info', method: 'PUT', data: data || {} });
}

function getTodayOverview() {
  return request({ url: '/merchant/overview/today', method: 'GET' });
}

module.exports = {
  getInfo,
  updateInfo,
  getTodayOverview,
};
