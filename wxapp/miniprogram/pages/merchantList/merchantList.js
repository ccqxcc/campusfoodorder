const MerchantService = require('../../services/MerchantService');

Page({
  data: {
    // 商家列表
    merchants: [],
    
    // 分页信息
    page: 1,
    pageSize: 10,
    hasMore: true,
    
    // 筛选条件
    filter: {
      category: '',
      sort: 'default' // default, rating, distance
    },
    
    // 加载状态
    isLoading: true,
    isLoadingMore: false
  },
  
  onLoad: function(options) {
    // 如果有分类参数，设置筛选条件
    if (options.category) {
      this.setData({
        'filter.category': options.category
      });
    }
    
    // 初始化加载数据
    this.loadMerchants();
  },
  
  // 加载商家数据
  loadMerchants: async function(isLoadMore = false) {
    if (isLoadMore) {
      this.setData({
        isLoadingMore: true
      });
    } else {
      this.setData({
        isLoading: true
      });
    }
    
    try {
      // 构建请求参数
      const params = {
        page: isLoadMore ? this.data.page + 1 : 1,
        per_page: this.data.pageSize
      };
      
      // 添加筛选条件
      if (this.data.filter.category) {
        params.category = this.data.filter.category;
      }
      
      // 添加排序条件
      if (this.data.filter.sort && this.data.filter.sort !== 'default') {
        params.sort = this.data.filter.sort;
      }
      
      // 调用API获取商家列表
      const res = await MerchantService.list(params);
      
      // 检查返回数据是否有效
      if (res && res.data && res.data.merchants) {
        const normalizeMerchant = (m) => {
          const merchantId = m.id || m.merchant_id || m.merchantId || null;
          return {
            ...m,
            id: merchantId,
            // 兼容后端不同命名，避免页面显示空数据
            logo: m.logo || m.image || m.image_url || 'https://img.yzcdn.cn/vant/cat.jpeg',
            ratingCount: m.ratingCount || m.rating_count || 0
          };
        };
        const newMerchants = (res.data.merchants || []).map(normalizeMerchant);
        
        // 更新数据
        this.setData({
          merchants: isLoadMore ? [...this.data.merchants, ...newMerchants] : newMerchants,
          page: isLoadMore ? this.data.page + 1 : 1,
          hasMore: newMerchants.length >= this.data.pageSize,
          isLoading: false,
          isLoadingMore: false
        });
      } else {
        throw new Error('返回数据无效');
      }
    } catch (error) {
      console.error('加载商家列表失败', error);
      
      // 显示错误提示
      wx.showToast({
        title: '加载失败，请重试',
        icon: 'none'
      });
      
      // 设置加载失败状态
      this.setData({
        isLoading: false,
        isLoadingMore: false
      });
      
      // 如果API调用失败，使用模拟数据（仅在首次加载时使用）
      if (!isLoadMore && this.data.merchants.length === 0) {
        this.setMockData();
      }
    }
  },
  
  // 设置模拟数据（仅供开发测试使用）
  setMockData: function() {
    this.setData({
      merchants: [
        {
          id: 1,
          name: "鲜果拼拼",
          image: "https://img.yzcdn.cn/vant/cat.jpeg",
          logo: "https://img.yzcdn.cn/vant/cat.jpeg",
          rating: 4.8,
          ratingCount: 2341,
          description: "新鲜水果，当日配送",
          address: "大学城附近"
        },
        {
          id: 2,
          name: "每日优鲜",
          image: "https://img.yzcdn.cn/vant/cat.jpeg",
          logo: "https://img.yzcdn.cn/vant/cat.jpeg",
          rating: 4.6,
          ratingCount: 1892,
          description: "全球精选，品质保障",
          address: "大学生活广场202号"
        },
        {
          id: 3,
          name: "校园生鲜超市",
          image: "https://img.yzcdn.cn/vant/cat.jpeg",
          logo: "https://img.yzcdn.cn/vant/cat.jpeg",
          rating: 4.5,
          ratingCount: 1523,
          description: "校园内配送，30分钟送达",
          address: "大学生活区一期12栋"
        },
        {
          id: 4,
          name: "优果水果店",
          image: "https://img.yzcdn.cn/vant/cat.jpeg",
          logo: "https://img.yzcdn.cn/vant/cat.jpeg",
          rating: 4.7,
          ratingCount: 1245,
          description: "水果新鲜，品种齐全",
          address: "大学城商业街45号"
        },
        {
          id: 5,
          name: "好邻居便利店",
          image: "https://img.yzcdn.cn/vant/cat.jpeg",
          logo: "https://img.yzcdn.cn/vant/cat.jpeg",
          rating: 4.4,
          ratingCount: 985,
          description: "24小时营业，应有尽有",
          address: "大学城北门20米"
        }
      ]
    });
  },
  
  // 上拉加载更多
  onReachBottom: function() {
    if (this.data.hasMore && !this.data.isLoadingMore) {
      this.loadMerchants(true);
    }
  },
  
  // 下拉刷新
  onPullDownRefresh: function() {
    // 重置页码并重新加载数据
    this.setData({
      page: 1,
      hasMore: true
    });
    
    this.loadMerchants().then(() => {
      // 停止下拉刷新
      wx.stopPullDownRefresh();
    });
  },
  
  // 切换排序方式
  changeSort: function(e) {
    const sort = e.currentTarget.dataset.sort;
    
    if (sort !== this.data.filter.sort) {
      this.setData({
        'filter.sort': sort,
        page: 1,
        hasMore: true
      });
      
      // 重新加载数据
      this.loadMerchants();
    }
  },
  
  // 跳转到商家详情
  navigateToMerchant: function(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) {
      wx.showToast({
        title: '商家信息异常，请刷新后重试',
        icon: 'none'
      });
      return;
    }

    const targetUrl = `/pages/merchantDetail/merchantDetail?id=${id}`;
    wx.navigateTo({
      url: targetUrl,
      fail: (err) => {
        console.error('跳转商家详情失败，尝试降级跳转:', err);
        // 当页面栈过深时，navigateTo 会失败，改为 redirectTo 兜底
        wx.redirectTo({
          url: targetUrl,
          fail: (redirectErr) => {
            console.error('降级跳转商家详情失败:', redirectErr);
            wx.showToast({
              title: '页面跳转失败，请稍后重试',
              icon: 'none'
            });
          }
        });
      }
    });
  },
  
  // 返回上一页
  goBack: function() {
    wx.navigateBack();
  }
}); 