/**
 * 非 Tab 页一键回首页（Tab 页本身可点底部「首页」）
 */
const HIDE_ON_ROUTES = [
  'pages/home/home',
  'pages/merchantList/merchantList',
  'pages/profile/profile',
];

Component({
  data: {
    visible: false,
  },
  lifetimes: {
    attached() {
      this._syncVisible();
    },
  },
  pageLifetimes: {
    show() {
      this._syncVisible();
    },
  },
  methods: {
    _syncVisible() {
      try {
        const pages = getCurrentPages();
        const cur = pages[pages.length - 1];
        const route = cur && cur.route ? cur.route : '';
        const visible = !HIDE_ON_ROUTES.includes(route);
        this.setData({ visible });
      } catch (e) {
        this.setData({ visible: true });
      }
    },
    onGoHome() {
      wx.switchTab({
        url: '/pages/home/home',
        fail: () => {
          wx.reLaunch({ url: '/pages/home/home' });
        },
      });
    },
  },
});
