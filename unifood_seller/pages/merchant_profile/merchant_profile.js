const MerchantService = require('../../services/MerchantService')
const { uploadImage } = require('../../utils/util')

Page({
  data: {
    merchantInfo: {
      name: '',
      logo: '',
      description: '',
      address: '',
      phone: '',
      business_hours: '',
      category: '',
      min_price: null,
      delivery_fee: null,
      status: 0
    },
    logoPreview: '',
    loading: false,
    error: ''
  },
  onLoad() {
    this.getMerchantInfo();
  },
  onShow() {
    this.getMerchantInfo();
  },
  getMerchantInfo() {
    this.setData({ loading: true, error: '' });
    
    MerchantService.getInfo()
    .then(response => {
      if (response && response.code === 200 && response.data) {
        const merchantData = response.data;
        this.setData({ 
          merchantInfo: merchantData,
          logoPreview: merchantData.logo || '',
          loading: false
        });
      } else {
        throw new Error((response && response.message) || '获取商家信息响应格式错误');
      }
    })
    .catch(err => {
      this.setData({ 
        error: (err && err.message) ? err.message : '获取商家信息失败',
        loading: false
      });
    });
  },
  onInputChange(e) {
    const { field } = e.currentTarget.dataset;
    let value = e.detail.value;

    if (field === 'min_price' || field === 'delivery_fee') {
      value = parseFloat(value);
      if (isNaN(value)) {
        value = null;
      }
    }

    this.setData({
      [`merchantInfo.${field}`]: value
    });
  },
  chooseLogo() {
    uploadImage({
      type: 'logo',
      requiresToken: true,
      success: (responseData, tempFilePath) => {
        console.log('New logo uploaded:', responseData);
        this.setData({
          logoPreview: tempFilePath,
          'merchantInfo.logo': responseData.url
        });
        wx.showToast({ title: 'Logo已更新', icon: 'success' });
      },
      fail: (errMsg) => {
        wx.showToast({ title: errMsg || 'Logo上传失败', icon: 'none' });
      }
    });
  },
  submitProfile() {
    const { 
      name, logo, description, address, phone, 
      business_hours, category, min_price, delivery_fee 
    } = this.data.merchantInfo;
    
    if (!name || !phone || !address || !category ) {
      wx.showToast({
        title: '商家名称、电话、地址和类别不能为空',
        icon: 'none'
      });
      return;
    }
    
    this.setData({ loading: true, error: '' });
    
    const payload = {
      name,
      logo,
      description,
      address,
      phone,
      business_hours,
      category,
      min_price: min_price === null || isNaN(parseFloat(min_price)) ? undefined : parseFloat(min_price),
      delivery_fee: delivery_fee === null || isNaN(parseFloat(delivery_fee)) ? undefined : parseFloat(delivery_fee),
    };

    Object.keys(payload).forEach(key => payload[key] === undefined && delete payload[key]);

    MerchantService.updateInfo(payload)
    .then(response => {
      if (response && response.code === 200 && response.data) {
        const updatedMerchantData = response.data;
        wx.showToast({ 
          title: '保存成功', 
          icon: 'success' 
        });
        wx.setStorageSync('merchantInfo', updatedMerchantData);
        this.setData({
          merchantInfo: updatedMerchantData,
          logoPreview: updatedMerchantData.logo || '',
          loading: false 
        });
        
        const app = getApp();
        if (app && app.globalData) {
            app.globalData.merchantInfo = updatedMerchantData;
        }
      } else {
        throw new Error((response && response.message) || '保存失败，响应格式错误');
      }
    })
    .catch(err => {
      this.setData({ 
        error: (err && err.message) ? err.message : '保存失败',
        loading: false
      });
    });
  }
});