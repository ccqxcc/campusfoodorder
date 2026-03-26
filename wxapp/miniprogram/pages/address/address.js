const api = require('../../utils/api.js');

Page({
  data: {
    addressList: [],
    fromOrderCreate: false // 新增标志位，判断是否从订单创建页过来
  },

  onLoad: function (options) {
    // 页面加载时获取地址列表
    if (options.from && options.from === 'groupOrderCreate') {
      this.setData({ fromOrderCreate: true });
    }
  },

  onShow: function () {
    // 每次页面显示时重新加载地址列表，确保数据最新
    this.loadAddressList();
  },

  loadAddressList: function () {
    wx.showLoading({ title: '加载中...', mask: true }); // 显示加载提示
    api.address.getAddresses().then(res => {
      wx.hideLoading(); // 隐藏加载提示
      if (res.code === 200 && res.data) {
        this.setData({
          addressList: res.data,
          isLoading: false
        });
      } else {
        this.setData({
          addressList: [],
          isLoading: false
        });
        wx.showToast({
          title: res.message || '获取地址失败',
          icon: 'none'
        });
      }
    }).catch(err => {
      wx.hideLoading(); // 隐藏加载提示
      this.setData({
        addressList: [],
        isLoading: false
      });
      wx.showToast({
        title: '请求地址列表失败',
        icon: 'none'
      });
      console.error("请求地址列表失败", err);
    });
  },

  navigateToAddAddress: function () {
    wx.navigateTo({ url: '/pages/addressEdit/addressEdit' });
  },

  editAddress: function (e) {
    const addressId = e.currentTarget.dataset.id;
    if (this.data.fromOrderCreate) {
      const selectedAddress = this.data.addressList.find(item => item.id === addressId);
      if (selectedAddress) {
        const pages = getCurrentPages();
        const prevPage = pages[pages.length - 2]; // 获取上一个页面
        if (prevPage && prevPage.route === 'pages/groupOrderCreate/groupOrderCreate') {
          prevPage.setData({
            selectedAddressFromList: selectedAddress // 将选中的地址对象传递回去
          });
          wx.navigateBack(); // 返回上一页
        } else {
          // 如果上一页不是 groupOrderCreate，则按正常编辑逻辑走
          wx.navigateTo({ url: `/pages/addressEdit/addressEdit?id=${addressId}` });
        }
      } else {
        // 未找到地址，正常跳转编辑
        wx.navigateTo({ url: `/pages/addressEdit/addressEdit?id=${addressId}` });
      }
    } else {
      // 不是从订单创建页过来，正常跳转到编辑页
      wx.navigateTo({ url: `/pages/addressEdit/addressEdit?id=${addressId}` });
    }
  },

  deleteAddress: function (e) {
    const addressId = e.currentTarget.dataset.id;
    wx.showModal({
      title: '确认删除',
      content: '您确定要删除这条地址吗？',
      success: (res) => {
        if (res.confirm) {
          api.address.deleteAddress(addressId).then(delRes => {
            if (delRes.code === 200) {
              wx.showToast({ title: '删除成功' });
              this.loadAddressList(); // 重新加载列表
            } else {
              wx.showToast({
                title: delRes.message || '删除失败',
                icon: 'none'
              });
            }
          }).catch(err => {
            wx.showToast({ title: '请求删除失败', icon: 'none' });
            console.error("请求删除地址失败", err);
          });
        }
      }
    });
  },

  setDefault: function(e) {
    const addressId = e.currentTarget.dataset.id;
    wx.showLoading({ title: '设置中...', mask: true });
    api.address.setDefaultAddress(addressId).then(res => {
      wx.hideLoading();
      if (res.code === 200) {
        wx.showToast({ title: '设置成功' });
        this.loadAddressList(); // 重新加载列表以更新默认状态显示
      } else {
        wx.showToast({
          title: res.message || '设置失败',
          icon: 'none'
        });
      }
    }).catch(err => {
      wx.hideLoading();
      wx.showToast({ title: '请求设置失败', icon: 'none' });
      console.error("请求设置默认地址失败", err);
    });
  }
}); 