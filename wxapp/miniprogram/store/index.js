/**
 * 分层约定：pages（展示/交互）· components（UI）· services（接口组合）· store（全局状态）
 */
module.exports = {
  userStore: require('./userStore'),
  merchantStore: require('./merchantStore'),
  createSimpleStore: require('./simpleStore').createSimpleStore
};
