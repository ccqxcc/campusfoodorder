// miniprogram/pages/payment/payment.js
// 对接真实支付/服务端标记已付时使用：
//   PaymentService.createPayment(payload)、PaymentService.getPaymentStatus(orderId)
//   普通订单标记支付：OrderService.pay(orderId, '微信支付')
const PaymentService = require('../../services/PaymentService');
const OrderService = require('../../services/OrderService');
const AddressService = require('../../services/AddressService');
const GroupOrderService = require('../../services/GroupOrderService');

Page({
  data: {
    // 订单信息
    orderItems: [],
    totalPrice: "0.00",
    discount: "0.00",
    finalPrice: "0.00",
    orderId: "",
    paymentMethod: "wechat", // 默认支付方式
    from: "", // 来源页面标记
    merchantId: "", // 需要从 options 或全局状态获取
    addressId: "", // 需要从 options 或全局状态获取
    remark: "", // 备注，可选
    groupOrderId: null, // 拼单ID，可选
    groupOrderParticipantId: null, // 拼单席位 id，多席同用户时建议传
    paymentSucceeded: false, // 支付成功后为 true，onUnload 不再放弃席位
  },

  onLoad: function (options) {
    console.log("Payment page loaded with options:", options);

    // 从跳转参数中获取订单信息
    if (options.orderId) {
      this.setData({
        orderId: options.orderId
      });
    }

    // 拼单支付：优先 groupOrderId；兼容旧链接仅传 orderId（创建页曾误用 orderId 表示拼单 id）
    const gidRaw = options.groupOrderId != null && String(options.groupOrderId).trim() !== ''
      ? options.groupOrderId
      : (options.from === 'groupOrder' && options.orderId ? options.orderId : null);
    if (gidRaw != null && String(gidRaw).trim() !== '') {
      this.setData({ groupOrderId: String(gidRaw).trim() });
    }
    if (options.participantId) {
      this.setData({
        groupOrderParticipantId: options.participantId
      });
    }

    if (options.amount) {
      this.setData({
        finalPrice: options.amount,
        totalPrice: options.amount
      });
    }

    // 记录来源页面，用于支付后跳回
    if (options.from) {
      this.setData({
        from: options.from
      });
    }

    // 如果是从拼单页面过来，默认设置商品信息
    if (options.from === 'groupOrder' && options.productName) {
      this.setData({
        orderItems: [
          {
            name: decodeURIComponent(options.productName) || "商品名称",
            price: options.amount || "0.00",
            quantity: 1,
            description: options.description ? decodeURIComponent(options.description) : "拼单商品"
          }
        ]
      });
    } else {
      // 默认显示的商品信息（测试数据）
      this.setData({
        orderItems: [
          {
            name: "拼团商品",
            price: options.amount || "39.90",
            quantity: 1,
            description: "拼单优惠价"
          }
        ]
      });
    }

    // 计算最终价格
    this.calculateFinalPrice();
  },

  onUnload: function () {
    if (this.data.from !== 'groupOrder') {
      return;
    }
    if (!this.data.groupOrderId || this.data.paymentSucceeded) {
      return;
    }
    const gid = parseInt(this.data.groupOrderId, 10);
    if (!Number.isFinite(gid)) return;
    const payload = {};
    const pid = this.data.groupOrderParticipantId;
    if (pid !== null && pid !== undefined && String(pid).trim() !== '') {
      payload.participant_id = parseInt(pid, 10);
    }
    GroupOrderService.abandonUnpaid(gid, payload).catch(() => {});
  },

  // 计算最终价格
  calculateFinalPrice: function() {
    const totalPrice = parseFloat(this.data.totalPrice);
    const discount = parseFloat(this.data.discount);
    const finalPrice = (totalPrice - discount).toFixed(2);

    this.setData({
      finalPrice: finalPrice
    });
  },

  // 选择支付方式
  selectPaymentMethod: function(e) {
    const method = e.currentTarget.dataset.method;
    console.log("选择支付方式:", method);

    this.setData({
      paymentMethod: method
    });
  },

  // 拼单：走真实 /api/payment/create（否则后端不会 finalize、商家无推送）；其它仍可用模拟
  requestPayment: function () {
    wx.showLoading({ title: '处理中' });

    if (this.data.groupOrderId) {
      AddressService.list()
        .then((addrRes) => {
          if (!addrRes || addrRes.code !== 200 || !addrRes.data || !addrRes.data.length) {
            throw new Error('NO_ADDRESS');
          }
          const list = addrRes.data;
          const addr = list.find((a) => a.is_default) || list[0];
          if (!addr || !addr.id) throw new Error('NO_ADDRESS');
          const payload = {
            group_order_id: parseInt(this.data.groupOrderId, 10),
            address_id: addr.id,
            remark: '',
          };
          const pid = this.data.groupOrderParticipantId;
          if (pid !== null && pid !== undefined && pid !== '') {
            payload.group_order_participant_id = parseInt(pid, 10);
          }
          return PaymentService.createPayment(payload);
        })
        .then((payRes) => {
          wx.hideLoading();
          if (!payRes || payRes.code !== 200) {
            wx.showToast({
              title: (payRes && payRes.message) || '支付失败',
              icon: 'none',
            });
            return;
          }
          const oid = payRes.data && payRes.data.order_id;
          if (oid != null) this.setData({ orderId: String(oid) });
          this.setData({ paymentSucceeded: true });
          this.handlePaymentSuccess();
        })
        .catch((e) => {
          wx.hideLoading();
          if (e && e.message === 'NO_ADDRESS') {
            wx.showToast({ title: '请先添加收货地址', icon: 'none' });
          } else {
            wx.showToast({ title: '网络错误', icon: 'none' });
          }
        });
      return;
    }

    setTimeout(() => {
      wx.hideLoading();
      if (!this.data.orderId) {
        this.setData({ orderId: 'mock_order_id_' + Date.now() });
      }
      this.handlePaymentSuccess();
    }, 800);
  },

  // 支付成功处理
  handlePaymentSuccess: function() {
    this.setData({ paymentSucceeded: true });
    // 显示支付成功提示
    wx.showToast({
      title: '支付成功',
      icon: 'success',
      duration: 2000
    });

    // 根据来源页面决定跳转方向
    setTimeout(() => {
      if (this.data.from === 'groupOrder') {
        // 如果是从拼单页面来，跳转到拼单详情页
        // 优先使用 groupOrderId，如果没有则使用 orderId
        const id = this.data.groupOrderId || this.data.orderId;
        wx.redirectTo({
          url: `/pages/groupOrderDetail/groupOrderDetail?id=${id}&status=paid`
        });
      } else {
        // 默认跳转到订单列表页
        wx.switchTab({
          url: '/pages/myOrders/myOrders'
        });
      }
    }, 1500);
  },

  // 支付失败处理 - 保留，以防将来需要
  handlePaymentFail: function() {
    wx.showToast({
      title: '支付失败',
      icon: 'none',
      duration: 2000
    });
  },

  // 返回上一页
  goBack: function() {
    wx.navigateBack({
      delta: 1
    });
  }
})