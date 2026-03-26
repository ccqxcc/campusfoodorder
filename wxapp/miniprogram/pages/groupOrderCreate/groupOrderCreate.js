// miniprogram/pages/groupOrderCreate/groupOrderCreate.js
const auth = require('../../utils/auth');
const AddressService = require('../../services/AddressService');
const GroupOrderService = require('../../services/GroupOrderService');

Page({
  data: {
    productInfo: {
      id: 0,
      name: "",
      price: "0.00",
      originalPrice: "0.00",
      image: "https://img.yzcdn.cn/vant/cat.jpeg" // 示例图片
    },
    merchantInfo: {
      id: 0,
      name: ""
    },
    selectedAddress: null, // 用于存储用户选择的或默认的地址
    isLoadingAddress: true, // 是否正在加载地址
    groupSize: 2, // 默认2人拼单
    timeLimit: 4, // 默认4小时
    quantity: 1, // 默认购买数量
    remark: "", // 备注信息
    shareToGroup: true, // 默认分享到微信群
    shareToTimeline: false, // 默认不分享到朋友圈
    totalProductPrice: "0.00", // 商品总价
    discount: "0.00", // 拼单优惠
    finalPrice: "0.00", // 最终价格
    shareParams: {} // 用于存储分享参数
  },
  
  onLoad: async function (options) {
    console.log("拼单创建页面加载，参数:", options);
    
    // 优先检查本地存储的登录状态
    const localUserInfo = auth.getUserInfo();
    const localToken = auth.getToken();
    let isLoggedIn = false;

    if (localUserInfo && localToken) {
      // 本地有用户信息和Token，进一步校验Token有效性（可选，但推荐）
      // 为避免 onLoad 阻塞过久，可以先假设登录，让页面加载，同时异步校验 Token
      // 如果不校验，直接认为已登录
      isLoggedIn = true; 
      console.log("groupOrderCreate: 检查到本地用户缓存，初步认为已登录");
      // 你可以在 onShow 中或此处异步调用 auth.checkLoginStatus() 来更新全局状态或处理Token失效
    }

    // 如果本地检查未通过，再检查全局状态（作为备用）
    if (!isLoggedIn) {
      const app = getApp();
      if (app.globalData.isLoggedIn) {
        isLoggedIn = true;
        console.log("groupOrderCreate: 本地缓存未通过，但全局状态为已登录");
      }
    }
    
    if (!isLoggedIn) {
      wx.showToast({
        title: '请先登录',
        icon: 'none',
        duration: 1500
      });
      
      // 构造当前页面的完整路径及参数，用于登录后跳转回来
      let redirectUrl = '/pages/groupOrderCreate/groupOrderCreate';
      const queryParams = [];
      if (options.merchantId) queryParams.push(`merchantId=${options.merchantId}`);
      if (options.merchantName) queryParams.push(`merchantName=${encodeURIComponent(options.merchantName)}`);
      if (options.productId) queryParams.push(`productId=${options.productId}`);
      if (options.productName) queryParams.push(`productName=${encodeURIComponent(options.productName)}`);
      if (options.productPrice) queryParams.push(`productPrice=${options.productPrice}`);
      if (options.productOriginalPrice) queryParams.push(`productOriginalPrice=${encodeURIComponent(options.productOriginalPrice)}`);
      if (options.productImage) queryParams.push(`productImage=${encodeURIComponent(options.productImage)}`);
      
      if (queryParams.length > 0) {
        redirectUrl += '?' + queryParams.join('&');
      }
      
      setTimeout(() => {
        wx.navigateTo({
          url: '/pages/login/login?redirectUrl=' + encodeURIComponent(redirectUrl)
        });
      }, 1500);
      return;
    }
    
    // --- 以下是已登录后的逻辑 ---

    // 从参数中获取商品和商家信息
    if (options.productId && options.merchantId) {
      // 实际应用中，这里应该根据ID从服务器获取详细信息
      // 这里使用模拟数据，但优先使用传递过来的参数
      const productInfo = {
        id: parseInt(options.productId),
        name: decodeURIComponent(options.productName || '未知商品'),
        price: options.productPrice || "0.00",
        originalPrice: options.productOriginalPrice ? decodeURIComponent(options.productOriginalPrice) : "0.00", // 使用传递过来的原价，否则为0
        image: options.productImage ? decodeURIComponent(options.productImage) : "https://img.yzcdn.cn/vant/cat.jpeg" // 使用传递过来的图片，否则为默认图
      };
      
      const merchantInfo = {
        id: parseInt(options.merchantId),
        name: decodeURIComponent(options.merchantName || '未知商家') 
      };
      
      this.setData({
        productInfo: productInfo,
        merchantInfo: merchantInfo
      });
      
      this.calculatePrice();
    } else {
      // 参数不完整，可能需要提示用户或返回上一页
      console.warn("groupOrderCreate: 缺少必要的商品或商家ID");
      wx.showToast({
        title: '商品信息加载失败',
        icon: 'none',
        duration: 2000
      });
      // 考虑是否返回上一页
      // setTimeout(() => { wx.navigateBack(); }, 2000);
    }
  },
  
  onShow: function () {
    // 页面显示时，尝试加载默认地址或之前选择的地址
    const pages = getCurrentPages();
    const currPage = pages[pages.length - 1]; // 当前页面
    if (currPage.data.selectedAddressFromList) {
      this.setData({
        selectedAddress: currPage.data.selectedAddressFromList,
        isLoadingAddress: false
      });
      // 清除，避免下次onShow时重复设置
      currPage.data.selectedAddressFromList = null; 
    } else {
      this.loadDefaultAddress();
    }
  },

  loadDefaultAddress: function() {
    this.setData({ isLoadingAddress: true });
    AddressService.list().then(res => {
      if (res.code === 200 && res.data && res.data.length > 0) {
        const defaultAddress = res.data.find(addr => addr.is_default) || res.data[0];
        this.setData({
          selectedAddress: defaultAddress,
          isLoadingAddress: false
        });
      } else {
        this.setData({
          selectedAddress: null,
          isLoadingAddress: false
        });
        // 不提示错误，因为用户可能确实没有地址
      }
    }).catch(err => {
      this.setData({
        selectedAddress: null,
        isLoadingAddress: false
      });
      console.error("获取默认地址失败", err);
      wx.showToast({
        title: '获取地址信息失败',
        icon: 'none'
      });
    });
  },

  selectAddress: function() {
    // 跳转到地址列表页面，并携带一个参数指明是从创建订单页跳转过去的
    wx.navigateTo({
      url: '/pages/address/address?from=groupOrderCreate'
    });
  },
  
  // 选择拼单人数
  selectGroupSize: function(e) {
    const size = parseInt(e.currentTarget.dataset.size);
    this.setData({
      groupSize: size
    });
    this.calculatePrice();
  },
  
  // 选择拼单时限
  selectTimeLimit: function(e) {
    const time = parseInt(e.currentTarget.dataset.time);
    this.setData({
      timeLimit: time
    });
  },
  
  // 减少购买数量
  decreaseQuantity: function() {
    if (this.data.quantity > 1) {
      this.setData({
        quantity: this.data.quantity - 1
      });
      this.calculatePrice();
    }
  },
  
  // 增加购买数量
  increaseQuantity: function() {
    this.setData({
      quantity: this.data.quantity + 1
    });
    this.calculatePrice();
  },
  
  // 备注输入
  onRemarkInput: function(e) {
    this.setData({
      remark: e.detail.value
    });
  },
  
  // 切换分享到微信群
  toggleShareToGroup: function(e) {
    this.setData({
      shareToGroup: e.detail.value
    });
  },
  
  // 切换分享到朋友圈
  toggleShareToTimeline: function(e) {
    this.setData({
      shareToTimeline: e.detail.value
    });
  },
  
  // 计算价格
  calculatePrice: function() {
    const price = parseFloat(this.data.productInfo.price);
    const quantity = this.data.quantity;
    const groupSize = this.data.groupSize;
    
    // 计算商品总价
    const totalProductPrice = (price * quantity).toFixed(2);
    
    // 计算拼单优惠（根据拼单人数不同给予不同折扣）
    let discountRate = 0;
    switch (groupSize) {
      case 2:
        discountRate = 0.05; // 5%折扣
        break;
      case 3:
        discountRate = 0.1; // 10%折扣
        break;
      case 5:
        discountRate = 0.15; // 15%折扣
        break;
      case 10:
        discountRate = 0.2; // 20%折扣
        break;
    }
    
    const discount = (totalProductPrice * discountRate).toFixed(2);
    const finalPrice = (totalProductPrice - discount).toFixed(2);
    
    this.setData({
      totalProductPrice: totalProductPrice,
      discount: discount,
      finalPrice: finalPrice
    });
  },
  
  // 辅助函数：格式化日期为 YYYY-MM-DD HH:MM:SS
  formatDateTime: function(date) {
    const year = date.getFullYear();
    const month = (date.getMonth() + 1).toString().padStart(2, '0');
    const day = date.getDate().toString().padStart(2, '0');
    const hours = date.getHours().toString().padStart(2, '0');
    const minutes = date.getMinutes().toString().padStart(2, '0');
    const seconds = date.getSeconds().toString().padStart(2, '0');
    return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`;
  },

  // 创建拼单
  createGroupOrder: async function() {
    if (!this.data.selectedAddress || !this.data.selectedAddress.id) {
      wx.showModal({
        title: '提示',
        content: '请选择或添加收货地址后再创建拼单。',
        confirmText: '去选择',
        cancelText: '取消',
        success: (res) => {
          if (res.confirm) {
            this.selectAddress();
          }
        }
      });
      return;
    }

    wx.showLoading({ title: '正在创建拼单...' });

    // 1. 构建API请求参数
    const deadlineDate = new Date(Date.now() + this.data.timeLimit * 60 * 60 * 1000);
    const payload = {
      merchant_id: this.data.merchantInfo.id,
      address_id: this.data.selectedAddress.id, // 使用选择的地址ID
      required_persons: this.data.groupSize,
      deadline: this.formatDateTime(deadlineDate),
      note: this.data.remark,
      items: [
        {
          food_id: this.data.productInfo.id,
          quantity: this.data.quantity
        }
      ]
    };
    console.log("创建拼单API请求参数:", payload);

    try {
      const res = await GroupOrderService.create(payload);
      console.log("创建拼单API响应:", res);

      if (res && res.code === 200 && res.data && res.data.group_order_id) {
        const realGroupOrderId = res.data.group_order_id;
        wx.hideLoading();
        // 跳转到支付页面，传递真实的 group_order_id
        // 必须传 groupOrderId：payment 页仅据此走 /api/payment/create；只传 orderId 会误走模拟支付，发起人未在服务端落单，全员付清后无法 finalize 生成正式订单
        wx.navigateTo({
          url: `/pages/payment/payment?groupOrderId=${realGroupOrderId}&orderId=${realGroupOrderId}&amount=${this.data.finalPrice}&from=groupOrder&productName=${encodeURIComponent(this.data.productInfo.name)}&description=${encodeURIComponent(`${this.data.groupSize}人拼单,${this.data.timeLimit}小时有效`)}`
        });

        // 如果用户选择了分享，可以在这里处理分享逻辑 (根据实际需要)
        if (this.data.shareToGroup || this.data.shareToTimeline) {
          console.log("用户选择了分享拼单，拼单ID:", realGroupOrderId);
          // 这里可以保存 realGroupOrderId 和 res.data.share_code，以便 onShareAppMessage 使用
          this.setData({ 
            'shareParams.groupOrderId': realGroupOrderId,
            'shareParams.shareCode': res.data.share_code 
          });
        }

      } else {
        wx.hideLoading();
        wx.showToast({
          title: res.message || '创建拼单失败，请重试',
          icon: 'none',
          duration: 2000
        });
      }
    } catch (error) {
      wx.hideLoading();
      console.error("创建拼单API异常:", error);
      wx.showToast({
        title: '创建拼单请求失败，请检查网络',
        icon: 'none',
        duration: 2000
      });
    }
  },
  
  // 分享拼单
  onShareAppMessage: function () {
    // TODO: 这里的分享路径和参数需要根据实际的拼单详情页和分享码逻辑调整
    // 如果API创建成功后返回了 share_code，可以用它来构建路径
    // let path = `/pages/groupOrderDetail/groupOrderDetail?id=${this.data.shareParams.groupOrderId}&from=share`;
    // if (this.data.shareParams.shareCode) {
    //   path = `/pages/groupOrderJoin/groupOrderJoin?code=${this.data.shareParams.shareCode}`; // 假设有专门的分享码加入页
    // }

    // 将 shareParams 添加到 data 中，如果它之前不存在
    if (typeof this.data.shareParams === 'undefined') {
      this.setData({
        shareParams: {}
      });
    }

    const shareGid = this.data.shareParams && this.data.shareParams.groupOrderId;
    return {
      title: `我发起了${this.data.productInfo.name}的${this.data.groupSize}人拼单，快来加入吧！`,
      path: shareGid
        ? `/pages/groupOrderDetail/groupOrderDetail?id=${shareGid}&from=share`
        : '/pages/home/home',
      imageUrl: this.data.productInfo.image
    }
  }
})