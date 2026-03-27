// miniprogram/pages/groupOrderDetail/groupOrderDetail.js
const auth = require('../../utils/auth'); // 引入auth模块
const GroupOrderService = require('../../services/GroupOrderService');

Page({
  data: {
    // 不使用假 id（否则请求失败时 `!groupOrder.id` 永远不成立，会一直显示占位「旧拼单」）
    groupOrder: {
      id: null,
      status: '',
      productName: '',
      productImage: '',
      merchantName: '',
      merchantId: null,
      groupPrice: '0.00',
      priceLabel: '',
      groupGoodsSubtotal: '0.00',
      merchantDeliveryFee: '0.00',
      deliveryPerPerson: '0.00',
      myGoodsSubtotal: '0.00',
      myNextUnpaidEstimatedPay: '',
      originalPrice: '0.00',
      currentPeople: 0,
      totalPeople: 0,
      timeLeft: '',
      endTime: null,
      description: ''
    },

    participants: [],

    // 是否已参与
    hasJoined: false,

    // 后端：未满员仍可参下一席；本人是否有未支付席位
    canJoinMore: false,
    hasMyUnpaidSlot: false,
    /** 最近一次 join 返回的 participant_id，支付时可传给后端 */
    pendingParticipantId: null,

    // 是否是拼单创建者
    isCreator: false,

    // 团长且拼单进行中：可取消整单（未有人支付时）
    showCreatorCancel: false,
    // 团长场景提示：仅本人席位 / 仅自己一人团
    captainNavTip: '',

    // 是否已支付
    isPaid: false,

    countdown: {
      hours: 0,
      minutes: 0,
      seconds: 0
    },

    // 分享参数
    shareParams: {
      title: "一起拼澳洲进口脐橙，还差2人",
      path: "/pages/groupOrderDetail/groupOrderDetail?id=1",
      imageUrl: "https://img.yzcdn.cn/vant/cat.jpeg"
    }
  },

  _parseGroupOrderIdFromOptions: function (options) {
    const raw = options && (options.id != null ? options.id : options.groupOrderId);
    if (raw === undefined || raw === null || raw === '') return '';
    const s = String(raw).trim();
    if (!s || s === 'undefined' || s === 'null') return '';
    const n = parseInt(s, 10);
    return Number.isFinite(n) && n > 0 ? String(n) : '';
  },

  onLoad: function (options) {
    const groupOrderId = this._parseGroupOrderIdFromOptions(options);
    console.log('加载拼单详情，拼单ID:', groupOrderId, 'raw options:', options);

    if (!groupOrderId) {
      wx.showToast({
        title: '缺少拼单编号，请从首页重新进入',
        icon: 'none',
        duration: 2500
      });
      setTimeout(() => wx.navigateBack({ fail: () => {} }), 400);
      return;
    }

    this._routeGroupOrderId = groupOrderId;

    // 记录当前用户信息
    const currentUser = auth.getUserInfo();
    console.log("当前登录用户信息:", currentUser);

    // 检查是否从支付页面返回，支付成功
    if (options.status === 'paid') {
      // 更新为已参与且已支付状态
      this.setData({
        hasJoined: true,
        isPaid: true
      });

      wx.showToast({
        title: '支付成功，已加入拼单',
        icon: 'success',
        duration: 2000
      });
    }

    this.fetchGroupOrderDetail(groupOrderId);
  },

  onShow: function () {
    // 从分享链接等进入时 options 在 onLoad 已处理；若栈中页面被复用且路由 id 变化则补拉
    try {
      const pages = getCurrentPages();
      const cur = pages[pages.length - 1];
      const opts = (cur && cur.options) || {};
      const oid = this._parseGroupOrderIdFromOptions(opts);
      if (oid && this._routeGroupOrderId && oid !== this._routeGroupOrderId) {
        this._routeGroupOrderId = oid;
        this.fetchGroupOrderDetail(oid);
      }
    } catch (e) {
      /* ignore */
    }
  },

  onUnload: function () {
    if (this._countdownTimer) {
      clearInterval(this._countdownTimer);
      this._countdownTimer = null;
    }
  },

  _applyGroupDetailErrorState: function (groupOrderId, title) {
    if (this._countdownTimer) {
      clearInterval(this._countdownTimer);
      this._countdownTimer = null;
    }
    const gid = groupOrderId != null ? parseInt(String(groupOrderId), 10) : null;
    this.setData({
      groupOrder: {
        id: Number.isFinite(gid) ? gid : null,
        status: title || '加载失败',
        productName: title || '加载失败',
        productImage: '',
        merchantName: '',
        merchantId: null,
        groupPrice: '0.00',
        priceLabel: '',
        groupGoodsSubtotal: '0.00',
        merchantDeliveryFee: '0.00',
        deliveryPerPerson: '0.00',
        myGoodsSubtotal: '0.00',
        myNextUnpaidEstimatedPay: '',
        originalPrice: '0.00',
        currentPeople: 0,
        totalPeople: 0,
        endTime: null,
        description: '请返回首页下拉刷新后重试，或检查网络与登录状态'
      },
      participants: [],
      canJoinMore: false,
      hasMyUnpaidSlot: false,
      isCreator: false,
      showCreatorCancel: false,
      captainNavTip: '',
      hasJoined: false,
      isPaid: false
    });
  },

  fetchGroupOrderDetail: async function(groupOrderId) {
    wx.showLoading({ title: '加载中...' });

    const gidStr = groupOrderId != null ? String(groupOrderId).trim() : '';
    const gidNum = parseInt(gidStr, 10);
    if (!gidStr || !Number.isFinite(gidNum) || gidNum <= 0) {
      wx.hideLoading();
      this._applyGroupDetailErrorState(null, '参数错误');
      return;
    }

    this.setData({
      groupOrder: {
        ...this.data.groupOrder,
        id: gidNum,
        status: '加载中',
        productName: '加载中…',
        productImage: '',
        merchantName: '',
        merchantId: null,
        groupPrice: '0.00',
        priceLabel: '加载中',
        groupGoodsSubtotal: '0.00',
        merchantDeliveryFee: '0.00',
        deliveryPerPerson: '0.00',
        myGoodsSubtotal: '0.00',
        myNextUnpaidEstimatedPay: '',
        currentPeople: 0,
        totalPeople: 0,
        description: ''
      },
      participants: []
    });

    try {
      const res = await GroupOrderService.getDetail(gidNum);

      if (res && res.code === 200 && res.data) {
        const groupDataFromApi = res.data;

        // 数据映射和转换
        let endTimeMs = null;
        if (groupDataFromApi.deadline) {
          const d = new Date(String(groupDataFromApi.deadline).replace(' ', 'T'));
          endTimeMs = d.getTime();
          if (Number.isNaN(endTimeMs)) endTimeMs = Date.now() + 3600000;
        } else {
          endTimeMs = Date.now() + 3600000;
        }

        const gGoods = groupDataFromApi.group_goods_subtotal != null
          ? parseFloat(groupDataFromApi.group_goods_subtotal)
          : (groupDataFromApi.total_price != null ? parseFloat(groupDataFromApi.total_price) : 0);
        const dMerc = groupDataFromApi.merchant_delivery_fee != null
          ? parseFloat(groupDataFromApi.merchant_delivery_fee)
          : 0;
        const dPer = groupDataFromApi.delivery_fee_per_person != null
          ? parseFloat(groupDataFromApi.delivery_fee_per_person)
          : 0;
        const myG = groupDataFromApi.my_goods_subtotal != null
          ? parseFloat(groupDataFromApi.my_goods_subtotal)
          : 0;
        const myNextUnpaid = groupDataFromApi.my_next_unpaid_estimated_pay != null
          ? parseFloat(groupDataFromApi.my_next_unpaid_estimated_pay)
          : null;

        const apiRole = groupDataFromApi.user_role_in_group || 'none';
        const canJoinMore = groupDataFromApi.can_join_more === true;
        const hasMyUnpaidSlot = groupDataFromApi.has_my_unpaid_slot === true;
        const isCreator = apiRole === 'creator';
        const hasJoined = apiRole === 'creator' || apiRole === 'participant';

        let headerPrice = '0.00';
        let priceLabel = '全团菜品合计';
        if (hasMyUnpaidSlot && myNextUnpaid != null && !Number.isNaN(myNextUnpaid)) {
          headerPrice = myNextUnpaid.toFixed(2);
          priceLabel = '本席预计支付';
        } else if (hasJoined) {
          headerPrice = Number.isNaN(myG) ? '0.00' : myG.toFixed(2);
          priceLabel = '我的菜品小计';
        } else {
          headerPrice = Number.isNaN(gGoods) ? '0.00' : gGoods.toFixed(2);
          priceLabel = '全团菜品合计';
        }

        const groupOrderForPage = {
          id: groupDataFromApi.id,
          // 将API返回的状态映射为我们需要的状态值
          status: this.mapStatusToDisplayStatus(groupDataFromApi.status, groupDataFromApi.status_text),
          productName: groupDataFromApi.merchant && groupDataFromApi.merchant.name ? groupDataFromApi.merchant.name + " 商品" : "商品信息缺失",
          productImage: groupDataFromApi.merchant && groupDataFromApi.merchant.logo ? groupDataFromApi.merchant.logo : 'https://img.yzcdn.cn/vant/cat.jpeg',
          merchantName: groupDataFromApi.merchant && groupDataFromApi.merchant.name ? groupDataFromApi.merchant.name : "未知商家",
          merchantId: groupDataFromApi.merchant && groupDataFromApi.merchant.id ? groupDataFromApi.merchant.id : null,
          groupPrice: headerPrice,
          priceLabel,
          groupGoodsSubtotal: Number.isNaN(gGoods) ? '0.00' : gGoods.toFixed(2),
          merchantDeliveryFee: Number.isNaN(dMerc) ? '0.00' : dMerc.toFixed(2),
          deliveryPerPerson: Number.isNaN(dPer) ? '0.00' : dPer.toFixed(2),
          myGoodsSubtotal: Number.isNaN(myG) ? '0.00' : myG.toFixed(2),
          myNextUnpaidEstimatedPay: (myNextUnpaid != null && !Number.isNaN(myNextUnpaid)) ? myNextUnpaid.toFixed(2) : '',
          originalPrice: groupDataFromApi.originalPrice ? parseFloat(groupDataFromApi.originalPrice).toFixed(2) : "0.00",
          currentPeople: groupDataFromApi.current_persons,
          totalPeople: groupDataFromApi.required_persons,
          endTime: endTimeMs,
          description: groupDataFromApi.note || "暂无描述",
        };

        const participantsForPage = groupDataFromApi.participants ? groupDataFromApi.participants.map(p => ({
          participantId: p.participant_id,
          id: p.participant_id,
          userId: p.user_id,
          avatar: p.avatar,
          nickname: p.nickname,
          isLeader: p.is_creator,
          isPaid: !!p.is_paid,
          joinTime: p.join_time || new Date().toLocaleString(),
          items: p.items,
          estimatedPay: p.estimated_pay != null && !Number.isNaN(parseFloat(p.estimated_pay))
            ? parseFloat(p.estimated_pay).toFixed(2)
            : null
        })) : [];

        // 提取第一个参与者的第一个商品作为主要商品信息 (如果适用)
        if (participantsForPage.length > 0 && participantsForPage[0].items && participantsForPage[0].items.length > 0) {
            const mainProduct = participantsForPage[0].items[0];
            groupOrderForPage.productName = mainProduct.food_name || "商品名称未知";
            groupOrderForPage.productImage = mainProduct.food_image || 'https://img.yzcdn.cn/vant/cat.jpeg';
        }

        let isPaid = hasJoined && !hasMyUnpaidSlot;

        // 如果从支付页面返回并标记为已支付，保持这个状态
        if (this.data.isPaid) {
          isPaid = true;
        }

        const me = auth.getUserInfo();
        console.log(
          '当前用户:',
          me && me.id != null ? me.id : 'not logged in',
          '是创建者:',
          isCreator,
          '已参与:',
          hasJoined,
          '已支付:',
          isPaid,
          '拼单状态:',
          groupOrderForPage.status,
          '拼单原始状态:',
          groupDataFromApi.status
        );

        const showCreatorCancel =
          isCreator && groupOrderForPage.status === '进行中';
        let captainNavTip = '';
        if (showCreatorCancel && me && me.id != null && participantsForPage.length > 0) {
          const onlyMe = participantsForPage.every((p) => p.userId === me.id);
          if (onlyMe && groupOrderForPage.currentPeople === 1 && hasMyUnpaidSlot) {
            captainNavTip =
              '可点左上角返回稍后再付；也可「去支付」或「取消订单」结束拼单。';
          } else if (onlyMe && groupOrderForPage.currentPeople === 1 && !hasMyUnpaidSlot) {
            captainNavTip =
              '可点左上角返回，继续等待他人参团；也可点击下方「取消订单」结束拼单。';
          } else if (onlyMe && groupOrderForPage.currentPeople > 1) {
            captainNavTip =
              '当前参团席位均为本人账号，可继续支付未付席位，或取消整单。';
          }
        }

        this.setData({
          groupOrder: groupOrderForPage,
          participants: participantsForPage,
          isCreator: isCreator,
          hasJoined: hasJoined,
          isPaid: isPaid,
          canJoinMore: canJoinMore,
          hasMyUnpaidSlot: hasMyUnpaidSlot,
          showCreatorCancel: showCreatorCancel,
          captainNavTip: captainNavTip,
          shareParams: {
            title: `一起拼${groupOrderForPage.productName}，还差${groupOrderForPage.totalPeople - groupOrderForPage.currentPeople}人`,
            path: `/pages/groupOrderDetail/groupOrderDetail?id=${groupOrderForPage.id}`,
            imageUrl: groupOrderForPage.productImage
          }
        });

        this.startCountdown(groupOrderForPage.endTime);
      } else {
        console.error('获取拼单详情失败或数据格式不正确:', res);
        this._applyGroupDetailErrorState(gidNum, res && res.message ? String(res.message) : '加载失败');
      }
    } catch (error) {
      console.error('获取拼单详情异常:', error);
      // request 内已对网络/业务失败做过 showToast，这里只刷新界面，避免重复弹层
      const msg =
        error && (error.message || error.errMsg)
          ? String(error.message || error.errMsg)
          : '加载失败';
      this._applyGroupDetailErrorState(gidNum, msg.indexOf('网络') >= 0 ? '网络异常' : msg);
    } finally {
      wx.hideLoading();
    }
  },

  // 启动倒计时，接收一个可选的 endTime (时间戳)
  startCountdown: function(endTime) {
    if (this._countdownTimer) {
      clearInterval(this._countdownTimer);
      this._countdownTimer = null;
    }

    const targetTime = endTime || new Date(this.data.groupOrder.endTime).getTime();
    if (Number.isNaN(targetTime)) {
      return;
    }
    const totalSec = Math.max(0, Math.floor((targetTime - Date.now()) / 1000));
    let hours = Math.floor(totalSec / 3600);
    let minutes = Math.floor((totalSec % 3600) / 60);
    let seconds = totalSec % 60;
    this.setData({ countdown: { hours, minutes, seconds } });

    const timer = setInterval(() => {
      let { hours, minutes, seconds } = this.data.countdown;

      if (hours === 0 && minutes === 0 && seconds === 0) {
        clearInterval(timer);
        this._countdownTimer = null;
        this.setData({
          'groupOrder.status': '已结束'
        });
        return;
      }

      // 更新倒计时
      if (seconds > 0) {
        seconds--;
      } else {
        seconds = 59;
        if (minutes > 0) {
          minutes--;
        } else {
          minutes = 59;
          if (hours > 0) {
            hours--;
          }
        }
      }

      this.setData({
        countdown: { hours, minutes, seconds }
      });
    }, 1000);
    this._countdownTimer = timer;
  },

  // 加入拼单
  joinGroupOrder: async function() {
    console.log("加入拼单");

    // 检查用户是否已登录
    const userInfo = auth.getUserInfo();
    if (!userInfo) {
      wx.showToast({
        title: '请先登录',
        icon: 'none',
        duration: 2000
      });

      // 跳转到登录页
      setTimeout(() => {
        wx.navigateTo({
          url: '/pages/login/login'
        });
      }, 1000);
      return;
    }

    // 显示加载中
    wx.showLoading({ title: '加入中...' });

    try {
      // 调用加入拼单API
      const groupOrderId = this.data.groupOrder.id;

      // 后端 join 逻辑要求 items 必须至少包含一个商品
      // 由于当前页面并没有让“参团者”重新选商品，这里默认使用拼单发起者(Leader)的商品清单
      const participants = this.data.participants || [];
      const leader = participants.find(p => p.isLeader) || participants[0];
      const leaderItems = (leader && leader.items) ? leader.items : [];

      const items = (leaderItems || []).map(it => ({
        food_id: it.food_id,
        quantity: it.quantity
      })).filter(x => x.food_id !== undefined && x.food_id !== null && x.quantity !== undefined);

      if (!items || items.length === 0) {
        // 避免把空 items 传给后端导致 400：加入拼单必须包含至少一个商品
        throw new Error('拼单商品缺失，无法参团');
      }

      const joinData = { items };

      console.log("调用加入拼单API，拼单ID:", groupOrderId, "参数:", joinData);

      // 调用API加入拼单
      const res = await GroupOrderService.join(groupOrderId, joinData);

      console.log("加入拼单API响应:", res);

      if (res && res.code === 200) {
        const pid = res.data && res.data.participant_id;
        this.setData({
          pendingParticipantId: pid != null ? pid : null,
        });

        wx.showToast({
          title: '已加入拼单，请确认信息后点「去支付」',
          icon: 'success',
          duration: 2200
        });

        await this.fetchGroupOrderDetail(String(groupOrderId));

        // 不自动进支付页：参团者需先看清详情再主动点底部「去支付」（避免一闪即跳）
      } else {
        // API调用成功但业务失败
        wx.showToast({
          title: res.message || '加入拼单失败',
          icon: 'none'
        });
      }
    } catch (error) {
      // API调用失败
      console.error("加入拼单API调用失败:", error);
      wx.showToast({
        title: '网络错误，请重试',
        icon: 'none'
      });
    } finally {
      wx.hideLoading();
    }
  },

  // 前往支付
  goToPay: function() {
    console.log("前往支付");

    const parts = this.data.participants || [];
    const pid = this.data.pendingParticipantId;
    let payAmount = this.data.groupOrder.groupPrice;
    if (pid != null && pid !== '') {
      const row = parts.find((p) => String(p.participantId) === String(pid));
      if (row && row.estimatedPay) payAmount = row.estimatedPay;
    } else {
      const me = auth.getUserInfo();
      if (me && me.id != null) {
        const row = parts.find((p) => p.userId === me.id && !p.isPaid);
        if (row && row.estimatedPay) payAmount = row.estimatedPay;
      }
    }

    // 构建支付页面URL（amount 仅作展示；实付以后端 /api/payment/create 为准）
    let paymentUrl = `/pages/payment/payment?` +
      `groupOrderId=${this.data.groupOrder.id}` +
      `&orderId=${this.data.groupOrder.id}` +
      `&amount=${encodeURIComponent(payAmount)}` +
      `&from=groupOrder` +
      `&productName=${encodeURIComponent(this.data.groupOrder.productName)}` +
      `&description=${encodeURIComponent('参与拼单')}`;
    if (this.data.pendingParticipantId != null && this.data.pendingParticipantId !== '') {
      paymentUrl += `&participantId=${encodeURIComponent(this.data.pendingParticipantId)}`;
    }

    console.log("支付页面URL:", paymentUrl);

    wx.navigateTo({
      url: paymentUrl
    });
  },

  // 查看商家详情
  viewMerchant: function() {
    wx.navigateTo({
      url: `/pages/merchantDetail/merchantDetail?id=${this.data.groupOrder.merchantId}`
    });
  },

  /** 团长取消整单（无人已支付时）；对接 POST /api/group_orders/:id/cancel */
  onCreatorCancelOrder: function () {
    if (!this.data.isCreator || !this.data.showCreatorCancel) return;
    const id = this.data.groupOrder.id;
    if (!id) return;
    wx.showModal({
      title: '取消订单',
      content:
        '确认取消该拼单？若无人完成支付，整单将关闭；若有席位已付请使用客服退款流程。',
      confirmText: '取消订单',
      cancelText: '再想想',
      success: async (res) => {
        if (!res.confirm) return;
        wx.showLoading({ title: '处理中…', mask: true });
        try {
          const apiRes = await GroupOrderService.cancel(id);
          wx.hideLoading();
          if (apiRes && apiRes.code === 200) {
            wx.showToast({ title: '已取消', icon: 'success', duration: 1500 });
            setTimeout(() => {
              wx.navigateBack({ fail: () => {
                wx.switchTab({ url: '/pages/home/home' });
              } });
            }, 400);
          } else {
            wx.showToast({
              title: (apiRes && apiRes.message) || '无法取消',
              icon: 'none',
              duration: 2800,
            });
          }
        } catch (e) {
          wx.hideLoading();
          // request() 在业务失败时会 reject（非断网）；仅断网/无响应时提示网络错误
          const code = e && e.code;
          const msg = (e && e.message) || '网络错误';
          if (code === 0 || code === undefined) {
            wx.showToast({ title: msg, icon: 'none', duration: 2800 });
          }
          // code !== 0 时 utils/api.js 已 showError，避免二次误导「网络错误」
        }
      },
    });
  },

  // 将API返回的状态映射为显示状态
  mapStatusToDisplayStatus: function(statusCode, statusText) {
    // 后端：0=拼单中 1=已满员待全员支付 2=已完成 3=已取消
    if (statusText) {
      if (statusText.includes('已取消')) return '已结束';
      if (statusText.includes('已完成') || statusText.includes('已成团')) return '已完成';
      if (statusText.includes('已满员') || statusText.includes('待全员支付')) return '进行中';
      if (statusText.includes('进行中') || statusText.includes('待成团') || statusText.includes('拼单中')) {
        return '进行中';
      }
    }
    switch (statusCode) {
      case 0:
      case '0':
      case 'pending':
        return '进行中';
      case 1:
      case '1':
        return '进行中';
      case 2:
      case '2':
        return '已完成';
      case 3:
      case '3':
      case 'cancelled':
      case 'expired':
        return '已结束';
      default:
        return '进行中';
    }
  },

  onShareAppMessage: function () {
    return this.data.shareParams;
  }
})