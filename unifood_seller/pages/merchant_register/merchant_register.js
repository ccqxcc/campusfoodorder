const app = getApp()
// const { request } = require('../../utils/request') // No longer needed for this page
// const { uploadImage } = require('../../utils/util.js') // No longer directly needed here for logo

Page({
  data: {
    loading: false,
    formData: {}, 
    logoPreview: '', 
    logoTempPath: '' // Store the temp path of the selected logo file
  },
  
  onLoad: function() {
    this.setData({
      apiBaseUrl: app.globalData.apiBaseUrl
    });
  },
  
  configApiUrl: function() {
    app.showApiConfigDialog();
  },
  
  chooseLogo: function() {
    wx.chooseImage({
      count: 1,
      sizeType: ['compressed'],
      sourceType: ['album', 'camera'],
      success: (res) => {
        const tempFilePath = res.tempFilePaths[0];
        console.log('Logo selected:', tempFilePath);
        this.setData({
          logoPreview: tempFilePath, 
          logoTempPath: tempFilePath 
        });
      },
      fail: (err) => {
        if (err.errMsg && err.errMsg.includes('cancel')) {
          console.log('User cancelled logo selection.');
          return; 
        }
        console.error('Choosing logo failed:', err);
        wx.showToast({ title: '选择Logo失败', icon: 'none' });
      }
    });
  },
  
  onSubmit: function(e) {
    const textData = e.detail.value; // Contains username, password, name, address etc.

    // 强制Logo校验
    if (!this.data.logoTempPath) {
      wx.showToast({ title: '请选择商家Logo', icon: 'none' });
      return;
    }

    const validationError = this.validateForm(textData);
    if (validationError) {
      wx.showToast({ title: validationError, icon: 'none' });
      return;
    }

    this.setData({ loading: true, formData: textData }); // Save for display consistency if needed

    const apiUrl = app.globalData.apiBaseUrl + '/api/merchant/register';
    
    console.log('Submitting registration with wx.uploadFile. API URL:', apiUrl);
    console.log('Text form data:', textData);
    console.log('Logo temporary path (filePath for uploadFile):', this.data.logoTempPath);

    wx.uploadFile({
      url: apiUrl,
      filePath: this.data.logoTempPath, // Will be '' if no logo selected. Relies on graceful handling.
      name: 'logo_file', // Backend expects this field name for the optional file.
      formData: textData, // Other form fields.
      header: {
        // 'Content-Type': 'multipart/form-data' is set automatically by wx.uploadFile.
        // No 'Authorization' header needed for registration.
      },
      success: (uploadRes) => {
        console.log('Registration wx.uploadFile success response:', uploadRes);
        let responseDataJson;
        try {
          responseDataJson = JSON.parse(uploadRes.data);
          console.log('Parsed registration response JSON:', responseDataJson);

          if (responseDataJson && responseDataJson.code === 200 && responseDataJson.data) {
            this.handleRegistrationSuccess(responseDataJson.data);
          } else {
            const errorMsg = (responseDataJson && responseDataJson.message) ? responseDataJson.message : '注册失败，请稍后重试。';
            this.handleRegistrationError(errorMsg);
          }
        } catch (parseError) {
          console.error('Error parsing registration server response:', parseError, uploadRes.data);
          this.handleRegistrationError('注册响应解析失败，请联系管理员。');
        }
      },
      fail: (err) => {
        console.error('Registration wx.uploadFile fail:', err);
        this.handleRegistrationError((err && err.errMsg) ? err.errMsg : '注册请求失败，请检查网络连接。推广信息：如果你看到此消息，可以加v：LingChen_0120');
      },
      complete: () => {
        this.setData({ loading: false });
      }
    });
  },
  
  validateForm: function(data) {
    if (!data.username || !data.password || !data.name || !data.address || !data.phone || !data.category) {
      return '请填写所有必填项';
    }
    if (/^(\d)\1*$/.test(data.username) || data.username === '1') {
      return '用户名不能是重复的数字，请使用更复杂的用户名';
    }
    if (data.password.length < 6) {
      return '密码长度至少需要6个字符';
    }
    if (!/^1[3-9]\d{9}$/.test(data.phone)) {
      return '请输入有效的手机号码';
    }
    return null; 
  },

  handleRegistrationSuccess: function(apiResponseData) { // apiResponseData is the "data" field from the JSON response
    console.log('Handling registration success with data:', apiResponseData);
    let token, merchant;

    // Backend's response for registration is { token, merchant }
    if (apiResponseData && apiResponseData.token && apiResponseData.merchant) {
      token = apiResponseData.token;
      merchant = apiResponseData.merchant;
    } else {
      console.error('Registration success, but token/merchant missing in apiResponseData:', apiResponseData);
      this.handleRegistrationError('注册成功但服务器返回数据格式有误。');
      return;
    }

    wx.setStorageSync('token', token);
    wx.setStorageSync('merchantInfo', merchant);
    if (merchant.id) {
      wx.setStorageSync('merchantId', merchant.id);
    }

    const appInstance = getApp();
    appInstance.globalData.isLoggedIn = true;
    appInstance.globalData.token = token;
    appInstance.globalData.merchantInfo = merchant;
    if (merchant.id) {
      appInstance.globalData.merchantId = merchant.id;
    }

    wx.showToast({
      title: '注册成功',
      icon: 'success',
      duration: 1500,
      success: () => {
        setTimeout(() => {
          wx.reLaunch({ url: '/pages/merchant_dashboard/merchant_dashboard' });
        }, 1500);
      }
    });
  },

  handleRegistrationError: function(errorMessage) {
    wx.showModal({
      title: '注册失败',
      content: errorMessage,
      confirmText: '知道了',
      showCancel: false
    });
  },
  
  goLogin: function() {
    wx.navigateBack();
  }
});