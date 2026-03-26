/**
 * 时间格式化
 */
const formatTime = date => {
  const year = date.getFullYear()
  const month = date.getMonth() + 1
  const day = date.getDate()
  const hour = date.getHours()
  const minute = date.getMinutes()
  const second = date.getSeconds()

  return [year, month, day].map(formatNumber).join('/') + ' ' + [hour, minute, second].map(formatNumber).join(':')
}

const formatNumber = n => {
  n = n.toString()
  return n[1] ? n : '0' + n
}

/**
 * 上传图片
 * @param {Object} params 参数对象
 * @param {string} params.type 图片类型，可以是 'logo' 或 'food' 等
 * @param {boolean} [params.requiresToken=true] 是否需要在header中添加Authorization Token，默认为true
 * @param {Object} [params.additionalFormData={}] 额外的formData参数
 * @param {function} params.success 成功回调，接收服务器返回的data部分 (e.g., {url, filename, ...})
 * @param {function} params.fail 失败回调，接收错误信息字符串
 * @param {function} [params.progress] 上传进度回调，接收进度对象
 */
const uploadImage = (params) => {
  const { 
    type, 
    requiresToken = true, // 默认为true
    additionalFormData = {}, 
    success, 
    fail, 
    progress 
  } = params;

  if (!type || !success || !fail) {
    console.error('uploadImage: type, success, fail parameters are required.');
    if (fail) fail('uploadImage调用参数不足');
    return;
  }

  wx.chooseImage({
    count: 1,
    sizeType: ['compressed'],
    sourceType: ['album', 'camera'],
    success: function(res) {
      const tempFilePath = res.tempFilePaths[0];
      
      const requestUrl = getApp().globalData.apiBaseUrl + '/upload/image';
      const requestHeaders = {};

      if (requiresToken) {
        const token = wx.getStorageSync('token');
        if (token) {
          requestHeaders['Authorization'] = 'Bearer ' + token;
        } else {
          // 如果需要token但本地没有，则调用失败回调
          console.warn('uploadImage: Token required but not found in storage.');
          if (fail) fail('上传操作需要登录，但未找到登录凭证');
          return;
        }
      }
      // 如果是表单提交图片，通常不需要手动设置Content-Type，wx.uploadFile会自动处理
      // requestHeaders['Content-Type'] = 'multipart/form-data'; // 通常不需要

      const uploadTask = wx.uploadFile({
        url: requestUrl,
        filePath: tempFilePath,
        name: 'file', // 与后端约定的文件字段名
        formData: {
          'type': type,
          ...additionalFormData // 合并额外的formData
        },
        header: requestHeaders,
        success: function(uploadRes) {
          try {
            const responseData = JSON.parse(uploadRes.data);
            if (responseData.code === 200 && responseData.data) {
              if (success) success(responseData.data, tempFilePath); // 将本地路径也传回去方便预览
            } else {
              if (fail) fail(responseData.message || '图片上传失败');
            }
          } catch(e) {
            console.error('uploadImage: Error parsing server response:', e, uploadRes.data);
            if (fail) fail('解析服务器响应失败');
          }
        },
        fail: function(err) {
          console.error('uploadImage: wx.uploadFile failed:', err);
          if (fail) fail(err.errMsg || '图片上传网络请求失败');
        }
      });

      if (progress && typeof progress === 'function') {
        uploadTask.onProgressUpdate((progressEvent) => {
          progress(progressEvent);
        });
      }
    },
    fail: function(err) {
      // wx.chooseImage本身也可能失败，例如用户取消选择
      if (err.errMsg && err.errMsg.includes('cancel')) {
        // 用户取消，不视为错误，可以不调用fail回调或传递特定类型
        console.log('uploadImage: User cancelled image selection.');
        // if (fail) fail('用户取消选择'); // 可选：如果需要通知调用者用户取消了
      } else {
        console.error('uploadImage: wx.chooseImage failed:', err);
        if (fail) fail(err.errMsg || '选择图片失败');
      }
    }
  });
};

module.exports = {
  formatTime,
  uploadImage
}
