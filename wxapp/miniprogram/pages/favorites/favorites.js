const api = require('../../utils/api.js');
const app = getApp();

Page({
  data: {
    favoriteMerchants: [],
    isLoading: true,
    isEmpty: false, // 用于判断列表是否为空，从而显示空状态提示
    // pagination related
    page: 1,
    perPage: 10,
    hasMoreData: true, // 是否还有更多数据可加载
    isLoadMore: false, // 是否正在加载更多
  },

  onShow: function () {
    // 每次进入页面都重新加载第一页数据，并重置分页状态
    this.setData({
      favoriteMerchants: [],
      page: 1,
      hasMoreData: true,
      isLoading: true,
      isEmpty: false,
    });
    this.loadFavoriteMerchants();
  },

  loadFavoriteMerchants: async function (loadMore = false) {
    if (!this.data.hasMoreData && loadMore) {
      // wx.showToast({ title: '没有更多了', icon: 'none' });
      return; // 没有更多数据了，或者已经在加载中
    }

    if (loadMore) {
      this.setData({ isLoadMore: true });
    } else {
      this.setData({ isLoading: true });
    }

    try {
      const params = {
        page: this.data.page,
        per_page: this.data.perPage,
      };
      const res = await api.favorites.getFavoriteMerchants(params);

      if (res.code === 200 && res.data && res.data.merchants) {
        const newMerchants = res.data.merchants;
        const totalMerchants = loadMore ? this.data.favoriteMerchants.concat(newMerchants) : newMerchants;

        this.setData({
          favoriteMerchants: totalMerchants,
          isEmpty: totalMerchants.length === 0,
          page: this.data.page + 1,
          hasMoreData: newMerchants.length === this.data.perPage,
        });
      } else {
        // API返回错误或数据格式不符
        this.setData({
          isEmpty: this.data.favoriteMerchants.length === 0, // 如果之前有数据，则不改变empty状态
          hasMoreData: false, // 获取失败，认为没有更多数据
        });
        wx.showToast({ title: res.message || '加载失败', icon: 'none' });
      }
    } catch (error) {
      console.error("加载收藏商家列表失败:", error);
      this.setData({
        isEmpty: this.data.favoriteMerchants.length === 0,
        hasMoreData: false,
      });
      wx.showToast({ title: '网络错误', icon: 'none' });
    } finally {
      this.setData({
        isLoading: false,
        isLoadMore: false,
      });
    }
  },

  // 取消收藏
  unfavoriteMerchant: async function (e) {
    const merchantId = e.currentTarget.dataset.id;
    if (!merchantId) {
      wx.showToast({ title: '商家ID错误', icon: 'none' });
      return;
    }

    wx.showModal({
      title: '提示',
      content: '确定要取消收藏该商家吗？',
      success: async (resModal) => {
        if (resModal.confirm) {
          wx.showLoading({ title: '正在取消...' });
          try {
            const res = await api.favorites.removeMerchantFromFavorites(merchantId);
            if (res.code === 200) {
              wx.hideLoading();
              wx.showToast({ title: '取消收藏成功', icon: 'success' });
              // 刷新列表：移除当前项或重新加载
              // 简单处理：直接重新加载第一页，体验更好的是本地移除
              this.setData({
                favoriteMerchants: [],
                page: 1,
                hasMoreData: true,
                isLoading: true,
                isEmpty: false,
              });
              this.loadFavoriteMerchants();
            } else {
              wx.hideLoading();
              wx.showToast({ title: res.message || '取消失败', icon: 'none' });
            }
          } catch (error) {
            wx.hideLoading();
            console.error("取消收藏失败:", error);
            wx.showToast({ title: '操作失败', icon: 'none' });
          }
        }
      }
    });
  },

  // 跳转到商家详情
  navigateToMerchantDetail: function (e) {
    const merchantId = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/merchantDetail/merchantDetail?id=${merchantId}`,
    });
  },

  // 页面上拉触底事件的处理函数
  onReachBottom: function () {
    if (this.data.hasMoreData && !this.data.isLoadMore) {
        this.loadFavoriteMerchants(true); // 加载更多
    }
  },

  // 下拉刷新
  onPullDownRefresh: function () {
    this.setData({
        favoriteMerchants: [],
        page: 1,
        hasMoreData: true,
        isLoading: true,
        isEmpty: false,
    });
    this.loadFavoriteMerchants().finally(() => {
        wx.stopPullDownRefresh();
    });
  },

  goToHome: function() {
    wx.switchTab({
      url: '/pages/home/home'
    });
  },
}); 