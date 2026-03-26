// miniprogram/pages/search/search.js
Page({
  data: {
    keyword: "",
    searchHistory: [],
    hotKeywords: ["水果", "蔬菜", "零食", "生鲜", "饮料", "进口食品"],
    activeTab: "merchant",
    searchResults: [],
    merchantResults: [
      {
        id: 1,
        name: "鲜果拼拼",
        image: "https://img.yzcdn.cn/vant/cat.jpeg",
        rating: 4.8,
        ratingCount: 2341,
        description: "新鲜水果，当日配送"
      },
      {
        id: 2,
        name: "每日优鲜",
        image: "https://img.yzcdn.cn/vant/cat.jpeg",
        rating: 4.6,
        ratingCount: 1892,
        description: "全球精选，品质保障"
      }
    ],
    productResults: [
      {
        id: 101,
        name: "澳洲进口脐橙",
        image: "https://img.yzcdn.cn/vant/cat.jpeg",
        merchantId: 1,
        merchantName: "鲜果拼拼",
        price: "39.90",
        soldCount: 1299
      },
      {
        id: 102,
        name: "泰国山竹",
        image: "https://img.yzcdn.cn/vant/cat.jpeg",
        merchantId: 1,
        merchantName: "鲜果拼拼",
        price: "45.80",
        soldCount: 876
      }
    ]
  },
  
  onLoad: function (options) {
    // 从本地存储获取搜索历史
    const history = wx.getStorageSync('searchHistory') || [];
    this.setData({
      searchHistory: history
    });
    
    // 如果有传入关键词，直接搜索
    if (options.keyword) {
      this.setData({
        keyword: options.keyword
      });
      this.onSearch();
    }
  },
  
  // 输入框内容变化
  onInputChange: function(e) {
    this.setData({
      keyword: e.detail.value
    });
  },
  
  // 清除关键词
  clearKeyword: function() {
    this.setData({
      keyword: ""
    });
  },
  
  // 执行搜索
  onSearch: function() {
    const keyword = this.data.keyword.trim();
    if (!keyword) return;
    
    console.log("搜索关键词:", keyword);
    
    // 保存到搜索历史
    this.saveSearchHistory(keyword);
    
    // 模拟搜索结果
    // 实际应用中，这里应该调用API获取搜索结果
    this.setData({
      searchResults: [...this.data.merchantResults, ...this.data.productResults]
    });
  },
  
  // 保存搜索历史
  saveSearchHistory: function(keyword) {
    let history = this.data.searchHistory;
    // 如果已存在，先移除
    const index = history.indexOf(keyword);
    if (index > -1) {
      history.splice(index, 1);
    }
    // 添加到最前面
    history.unshift(keyword);
    // 最多保存10条
    if (history.length > 10) {
      history = history.slice(0, 10);
    }
    
    this.setData({
      searchHistory: history
    });
    
    // 保存到本地存储
    wx.setStorageSync('searchHistory', history);
  },
  
  // 清除搜索历史
  clearHistory: function() {
    wx.showModal({
      title: '提示',
      content: '确定要清除搜索历史吗？',
      success: (res) => {
        if (res.confirm) {
          this.setData({
            searchHistory: []
          });
          wx.removeStorageSync('searchHistory');
        }
      }
    });
  },
  
  // 使用历史关键词
  useHistoryKeyword: function(e) {
    const keyword = e.currentTarget.dataset.keyword;
    this.setData({
      keyword: keyword
    });
    this.onSearch();
  },
  
  // 切换标签
  switchTab: function(e) {
    const tab = e.currentTarget.dataset.tab;
    this.setData({
      activeTab: tab
    });
  },
  
  // 跳转到商家详情
  navigateToMerchant: function(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({
      url: `/pages/merchantDetail/merchantDetail?id=${id}`
    });
  },
  
  // 跳转到商品详情
  navigateToProduct: function(e) {
    const id = e.currentTarget.dataset.id;
    const merchantId = e.currentTarget.dataset.merchantId;
    wx.navigateTo({
      url: `/pages/merchantDetail/merchantDetail?id=${merchantId}&productId=${id}`
    });
  }
})