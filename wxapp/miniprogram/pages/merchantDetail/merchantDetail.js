// miniprogram/pages/merchantDetail/merchantDetail.js
const api = require('../../utils/api.js');
const MerchantService = require('../../services/MerchantService');
const merchantStore = require('../../store/merchantStore');
const app = getApp();
const API_BASE_URL_FOR_IMAGES = api.getBaseUrl().replace('/api', ''); // 获取纯域名用于图片

Page({
  data: {
    merchantId: null,
    merchantInfo: {
      id: 1,
      name: "鲜果拼拼",
      image_url: "https://img.yzcdn.cn/vant/cat.jpeg", // 统一为 image_url
      rating: 4.8,
      ratingCount: 2341,
      address: "广州市天河区天河路385号",
      notice: "本店商品均为当日新鲜水果，支持团购配送，满50元免配送费。"
    },
    productList: [],
    categories: [],
    currentCategoryIndex: 0,
    isLoading: true,
    errorMsg: '',
    isCollected: false, // 初始收藏状态
    merchantPhoneNumber: '', // 商家电话号码
    backendConnected: false, // 后端连接状态
  },
  
  onLoad: function (options) {
    const merchantId = options.id || 1; // 默认加载ID为1的商家，实际应从options获取
    this.setData({ merchantId });
    this._unsubMerchantStore = merchantStore.subscribe((evt) => {
      if (!evt || evt.type !== 'merchant') return;
      if (String(evt.merchantId) !== String(merchantId)) return;
      const m = { ...evt.merchant };
      m.ratingStars = Math.round(m.rating || 0);
      this.setData({
        merchantInfo: m,
        merchantPhoneNumber: m.phone || ''
      });
      this.checkFavoriteStatus();
    });
    this.checkBackendConnection(); // 检查后端连接状态
    this.getMerchantDetail(merchantId);
    this.getMerchantFoods(merchantId); // 初始加载全部分类
  },

  onUnload: function () {
    if (this._unsubMerchantStore) {
      this._unsubMerchantStore();
      this._unsubMerchantStore = null;
    }
  },
  
  checkBackendConnection: async function() {
    try {
      // 尝试调用一个轻量级的API来检查连接，例如获取应用配置
      const res = await api.config.getAppConfig();
      if (res && res.code === 200) {
        this.setData({ backendConnected: true });
      } else {
        // 如果code不是200，也视为后端连接有问题或配置获取失败
        console.warn("Backend connection check: getAppConfig returned non-200 code", res);
        this.setData({ backendConnected: false });
      }
    } catch (error) {
      console.error("Backend connection check failed (api.config.getAppConfig call failed):", error);
      // 修改点3：更详细的错误处理，区分401
      if (error && error.code === 401) {
        console.warn("Backend connection check: Unauthorized (401). User might not be logged in.");
        // 此时后端是可达的，只是用户未授权访问此特定接口
        // 根据业务需求，这里可以设置 backendConnected 为 true 或 false
        // 如果 checkBackendConnection 的目的是纯粹的网络连通性，这里可以视为连接成功
        // 但如果也依赖于配置接口能成功返回，则视为连接"部分失败"
        // 暂时仍设为 false，因为我们期望配置能获取到
        this.setData({ backendConnected: false }); 
      } else {
        // 其他错误 (网络错误、服务器500等)
        this.setData({ backendConnected: false });
      }
      // 移除或调整全局提示，避免在每次检查都打扰用户
      // wx.showToast({ title: '无法连接到服务器', icon: 'none' }); 
    }
  },
  
  getMerchantDetail: async function (merchantId) {
    this.setData({ isLoading: true, errorMsg: '' });
    try {
      const merchantInfo = await merchantStore.ensureMerchantDetail(merchantId);
      merchantInfo.ratingStars = Math.round(merchantInfo.rating || 0);
      this.setData({
        merchantInfo,
        merchantPhoneNumber: merchantInfo.phone || '',
        isLoading: false
      });
      this.checkFavoriteStatus();
    } catch (error) {
      console.error('获取商家详情失败:', error);
      this.setData({
        isLoading: false,
        errorMsg: (error && error.message) || '网络错误，请稍后再试'
      });
    }
  },
  
  getMerchantFoods: async function (merchantId, categoryId = null) {
    // 注意：商品列表的加载状态不由 getMerchantFoods 直接控制isLoading，由 getMerchantDetail 控制整体页面加载
    try {
      const params = {};
      if (categoryId) {
        params.category_id = categoryId;
      }
      const res = await MerchantService.getFoods(merchantId, params);
      if (res.code === 200 && res.data) {
        let productList = [];
        let categories = [{ id: null, name: '全部' }]; // 默认添加"全部"分类

        if (res.data.categories && res.data.categories.length > 0) {
          categories = categories.concat(res.data.categories);
          // 如果没有指定categoryId，则默认显示所有商品
          if (!categoryId) {
            res.data.categories.forEach(cat => {
              if (cat.foods && cat.foods.length > 0) {
                productList = productList.concat(cat.foods);
              }
            });
          } else {
            // 如果指定了categoryId，只显示该分类的商品
            const selectedCategory = res.data.categories.find(cat => cat.id === categoryId);
            if (selectedCategory && selectedCategory.foods) {
              productList = selectedCategory.foods;
            }
          }
        } else {
          // 如果API没有返回categories，或者categories为空，尝试直接从res.data.foods获取 (如果API结构是这样的话)
          // 这个分支需要根据实际API返回的无分类商品结构来调整
          if(res.data.foods && Array.isArray(res.data.foods)){
            productList = res.data.foods;
          }
        }
        
        this.setData({
          categories: categories,
          productList: productList,
          // isLoading: false // 不在此处设置isLoading，由getMerchantDetail控制
        });
      } else {
        this.setData({
          // isLoading: false, // 不在此处设置isLoading
          errorMsg: res.message || '获取商品列表失败',
          productList: [] // 清空商品列表
        });
      }
    } catch (error) {
      console.error("获取商品列表失败:", error);
      this.setData({
        // isLoading: false, // 不在此处设置isLoading
        errorMsg: '网络错误，请稍后再试',
        productList: []
      });
    }
  },
  
  switchCategory: function (e) {
    const index = e.currentTarget.dataset.index;
    const categoryId = this.data.categories[index].id; // 获取分类ID
    this.setData({
      currentCategoryIndex: index,
      productList: [] // 切换分类时先清空列表，避免旧数据闪烁
    });
    this.getMerchantFoods(this.data.merchantId, categoryId);
  },
  
  makePhoneCall: function () {
    if (this.data.merchantPhoneNumber) {
      wx.makePhoneCall({
        phoneNumber: this.data.merchantPhoneNumber,
        success: () => {
          console.log('拨打电话成功');
        },
        fail: (err) => {
          console.error('拨打电话失败:', err);
          // 用户取消拨号等情况也会进入fail回调
          if (err.errMsg !== "makePhoneCall:fail cancel") {
            wx.showToast({
              title: '无法拨打电话',
              icon: 'none'
            });
          }
        }
      });
    } else {
      wx.showToast({
        title: '商家暂未提供电话号码',
        icon: 'none'
      });
    }
  },
  
  viewLocation: function () {
    const { latitude, longitude, name, address } = this.data.merchantInfo;
    if (latitude && longitude) {
      wx.openLocation({
        latitude: parseFloat(latitude),
        longitude: parseFloat(longitude),
        name: name,
        address: address,
        scale: 18
      });
    } else {
      wx.showToast({
        title: '商家暂未提供位置信息',
        icon: 'none'
      });
    }
  },
  
  // 检查商家收藏状态
  checkFavoriteStatus: async function() {
    if (!this.data.merchantInfo || !this.data.merchantInfo.id) {
      console.warn("商家ID不存在，无法检查收藏状态");
      return;
    }
    const merchantId = this.data.merchantInfo.id;
    try {
      const res = await api.favorites.checkMerchantFavoriteStatus(merchantId);
      if (res.code === 200 && res.data) {
        this.setData({ isCollected: res.data.is_favorited });
      } else {
        console.error("检查收藏状态失败:", res.message || '未知错误');
      }
    } catch (error) {
      console.error("检查收藏状态API调用失败:", error);
      // 此处不提示用户，避免过多干扰
    }
  },
  
  collectMerchant: async function () {
    if (!this.data.merchantInfo || !this.data.merchantInfo.id) {
      wx.showToast({ title: '商家信息加载中，请稍候', icon: 'none' });
      return;
    }
    const merchantId = this.data.merchantInfo.id;
    const isCollected = this.data.isCollected;

    this.setData({ isLoading: true }); // 可以设置一个临时的加载状态防止重复点击

    try {
      if (isCollected) {
        // 取消收藏
        const res = await api.favorites.removeMerchantFromFavorites(merchantId);
        if (res.code === 200) {
          this.setData({ isCollected: false });
          wx.showToast({ title: '已取消收藏', icon: 'success' });
        } else {
          wx.showToast({ title: res.message || '取消收藏失败', icon: 'none' });
        }
      } else {
        // 添加收藏
        const res = await api.favorites.addMerchantToFavorites(merchantId);
        if (res.code === 200) {
          this.setData({ isCollected: true });
          wx.showToast({ title: '收藏成功', icon: 'success' });
        } else {
          wx.showToast({ title: res.message || '收藏失败', icon: 'none' });
        }
      }
    } catch (error) {
      console.error("收藏操作失败:", error);
      wx.showToast({ title: '操作失败，请重试', icon: 'none' });
    } finally {
      this.setData({ isLoading: false }); // 操作结束后取消加载状态
    }
  },
  
  shareMerchant: function () {
    // 实现分享逻辑
    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    });
  },
  
  onShareAppMessage: function () {
    const { name, id } = this.data.merchantInfo;
    return {
      title: name || '商家详情',
      path: `/pages/merchantDetail/merchantDetail?id=${id}`,
      // imageUrl: this.data.merchantInfo.image // 可以指定分享图片
    };
  },
  
  viewProductDetail: function(e) {
    const productId = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/productDetail/productDetail?id=${productId}&merchantId=${this.data.merchantId}`
    });
  },
  
  createGroupOrder: function(e) {
    const productId = e.currentTarget.dataset.productId;
    const product = this.data.productList.find(p => p.id === productId);
    const merchant = this.data.merchantInfo;

    if (!product) {
      wx.showToast({
        title: '未找到商品信息',
        icon: 'none'
      });
      return;
    }

    // 跳转到创建拼单页面或弹出创建拼单窗口
    wx.navigateTo({
      url: `/pages/groupOrderCreate/groupOrderCreate?merchantId=${merchant.id}&merchantName=${encodeURIComponent(merchant.name)}&productId=${product.id}&productName=${encodeURIComponent(product.name)}&productPrice=${product.price}&productOriginalPrice=${encodeURIComponent(product.original_price || '')}&productImage=${encodeURIComponent(product.image_url || product.image || '')}`
    });
  },
  
  viewAllProducts: function() {
    // 查看全部商品，通常是跳转到一个单独的商品列表页，或者重置分类筛选
    this.setData({
      currentCategoryIndex: 0, // 切换到"全部"
      productList: []
    });
    this.getMerchantFoods(this.data.merchantId, null); // 传入null或不传categoryId来获取全部商品
  },
})