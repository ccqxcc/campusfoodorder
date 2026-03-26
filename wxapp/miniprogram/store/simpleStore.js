/**
 * 极简可观察状态（无第三方依赖），用于小型模块内状态。
 * 全局用户/商家缓存请用 userStore、merchantStore。
 */
function createSimpleStore(initialState) {
  let state = initialState == null ? {} : { ...initialState };
  const listeners = new Set();

  const getState = () => ({ ...state });

  const setState = (partial) => {
    if (!partial || typeof partial !== 'object') return;
    state = { ...state, ...partial };
    const snap = getState();
    listeners.forEach((fn) => {
      try {
        fn(snap);
      } catch (e) {
        console.warn('simpleStore listener error', e);
      }
    });
  };

  const subscribe = (listener) => {
    listeners.add(listener);
    listener(getState());
    return () => listeners.delete(listener);
  };

  return { getState, setState, subscribe };
}

module.exports = {
  createSimpleStore
};
