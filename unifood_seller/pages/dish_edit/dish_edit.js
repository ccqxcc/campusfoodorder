const { request } = require('../../utils/request'); // 假设request工具路径

Page({
  data: {
    dish: {
      id: null,
      name: '',
      price: '',
      category_id: '',
      category_name: '', // 用于显示
      description: '',
      image_url: '', // 服务器返回的图片路径或本地临时路径
      status: 1 // 默认为上架 (1: 上架, 0: 下架)
    },
    isEdit: false, // 标记是新增还是编辑
    categories: [], // 分类列表
    categoryIndex: -1, // 修改 categoryIndex 初始值为 -1，表示未选择或无有效分类
    tempImagePath: '', // 本地临时图片路径，用于预览和上传
    originalImage: '', // 编辑时原始的图片路径，用于判断图片是否更改
  },

  onLoad: function (options) {
    let isEdit = false;
    let initialCategoryId = null;
    let dishDataForState = { // 用于setData的dish对象
      id: null,
      name: '',
      price: '',
      category_id: '',
      category_name: '',
      description: '',
      image_url: '',
      status: 1
    };

    if (options.dish) {
      const passedDishData = JSON.parse(decodeURIComponent(options.dish));
      isEdit = true;
      initialCategoryId = passedDishData.category_id || null;
      
      // 合并传入的数据到 dishDataForState
      dishDataForState = {
        ...dishDataForState, // 先用默认值填充
        ...passedDishData,   // 然后用传入数据覆盖
        status: passedDishData.status !== undefined ? passedDishData.status : 1 // 确保status有值
      };

      // 兼容旧数据，如果有image字段但没有image_url字段
      if (passedDishData.image && !passedDishData.image_url) {
        dishDataForState.image_url = passedDishData.image;
      }

      this.setData({
        dish: dishDataForState,
        isEdit: true,
        originalImage: passedDishData.image_url || passedDishData.image || '',
        tempImagePath: passedDishData.image_url || passedDishData.image || ''
      });
      wx.setNavigationBarTitle({ title: '编辑菜品' });
    } else {
      wx.setNavigationBarTitle({ title: '添加菜品' });
      // 使用默认的 dishDataForState
      this.setData({
        dish: dishDataForState,
        isEdit: false,
        originalImage: '',
        tempImagePath: ''
      });
    }
    // 调用 loadCategories，并传入当前编辑状态和初始分类ID
    this.loadCategories(isEdit, initialCategoryId);
  },

  // 加载菜品分类
  loadCategories: function (isEditing, currentDishCategoryId) {
    request({
      url: '/merchant/food/categories',
      method: 'GET'
    })
    .then(response => {
      if (response && response.code === 200 && Array.isArray(response.data)) {
        const categoriesFromServer = response.data;
        this.setData({ categories: categoriesFromServer });

        let newCategoryIndex = -1;
        let dishCategoryIdToSet = '';
        let dishCategoryNameToSet = '';

        if (categoriesFromServer.length > 0) {
          if (isEditing && currentDishCategoryId) {
            newCategoryIndex = categoriesFromServer.findIndex(cat => cat.id === currentDishCategoryId);
          }
          if (newCategoryIndex === -1) {
            newCategoryIndex = 0;
          }
          if (newCategoryIndex >= 0 && newCategoryIndex < categoriesFromServer.length) {
            const selectedCategory = categoriesFromServer[newCategoryIndex];
            dishCategoryIdToSet = selectedCategory.id;
            dishCategoryNameToSet = selectedCategory.name;
          } else {
            newCategoryIndex = -1;
          }
        } else {
          // 分类列表为空，保持 newCategoryIndex = -1
        }
        
        this.setData({
          categoryIndex: newCategoryIndex,
          'dish.category_id': dishCategoryIdToSet,
          'dish.category_name': dishCategoryNameToSet
        });

      } else {
        // 响应格式不正确或code不是200或data不是数组
        console.error('加载分类失败，响应格式或状态码不正确:', response);
        wx.showToast({ title: '分类数据加载异常', icon: 'none' });
        this.setData({ categories: [], categoryIndex: -1 });
      }
    })
    .catch(err => {
      console.error('加载分类请求失败:', err);
      wx.showToast({ title: '分类加载请求失败', icon: 'none' });
      this.setData({ categories: [], categoryIndex: -1 });
    });
  },

  // 处理输入
  handleInput: function(e) {
    const field = e.currentTarget.dataset.field;
    let value = e.detail.value;
    // 对价格进行特殊处理，确保是数字或空字符串
    if (field === 'dish.price') {
      // 允许输入小数点，但要控制格式
      if (value !== '' && !/^\d*\.?\d{0,2}$/.test(value)) {
        // 如果输入不合法，可以还原上次的值或者给出提示
        // 这里简单地不更新，或者你可以 wx.showToast 提示
        return;
      }
    }
    this.setData({
      [field]: value
    });
  },

  // 分类选择变化
  onCategoryChange: function (e) {
    const index = parseInt(e.detail.value, 10); //确保是数字
    if (index >= 0 && index < this.data.categories.length) {
      const selectedCategory = this.data.categories[index];
      this.setData({
        categoryIndex: index,
        'dish.category_id': selectedCategory.id,
        'dish.category_name': selectedCategory.name
      });
    }
  },

  // 选择图片
  chooseImage: function () {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
      // 添加文件类型限制
      sizeType: ['original', 'compressed'],
      success: (res) => {
        const tempFilePath = res.tempFiles[0].tempFilePath;
        const fileSize = res.tempFiles[0].size;
        const fileType = tempFilePath.split('.').pop().toLowerCase();
        
        console.log('选择的图片信息:', {
          路径: tempFilePath,
          大小: (fileSize / 1024).toFixed(2) + 'KB',
          类型: fileType
        });
        
        // 检查文件大小限制（2MB）
        if (fileSize > 2 * 1024 * 1024) {
          wx.showToast({ 
            title: '图片大小不能超过2MB', 
            icon: 'none' 
          });
          return;
        }
        
        // 检查文件类型
        const allowedTypes = ['jpg', 'jpeg', 'png', 'gif'];
        if (!allowedTypes.includes(fileType)) {
          wx.showToast({ 
            title: '只支持JPG、PNG和GIF格式图片', 
            icon: 'none' 
          });
          return;
        }
        
        this.setData({
          tempImagePath: tempFilePath,
          'dish.image_url': tempFilePath // 更新dish.image_url用于预览和后续判断
        });
      },
      fail: (err) => {
        if (err.errMsg !== "chooseMedia:fail cancel") {
          wx.showToast({ title: '选择图片失败', icon: 'none' });
        }
      }
    });
  },

  // 移除图片
  removeImage: function() {
    this.setData({
      tempImagePath: '',
      'dish.image_url': '' // 如果服务器图片字段为空表示删除
    });
  },

  // 上下架状态改变
  onStatusChange: function(e) {
    this.setData({
      'dish.status': e.detail.value ? 1 : 0
    });
  },

  // 表单提交
  formSubmit: function (e) {
    const formData = this.data.dish;
    console.log('表单提交数据:', formData);

    // 数据校验
    if (!formData.name.trim()) {
      wx.showToast({ title: '请输入菜品名称', icon: 'none' });
      return;
    }
    if (formData.price === '' || isNaN(parseFloat(formData.price)) || parseFloat(formData.price) <= 0) {
      wx.showToast({ title: '请输入有效的价格', icon: 'none' });
      return;
    }
    if (!formData.category_id) {
      wx.showToast({ title: '请选择菜品分类', icon: 'none' });
      return;
    }
    // 图片不是必填，根据业务需求决定

    wx.showLoading({ title: '保存中...' });

    // 实际的图片上传逻辑
    const uploadImageIfNeeded = (callback) => {
      // 如果图片有变动 (tempImagePath 存在且不等于原始图片) 或者 是新增且选择了图片
      if (this.data.tempImagePath && this.data.tempImagePath !== this.data.originalImage) {
        console.log('需要上传图片:', this.data.tempImagePath);
        
        // 获取存储的token
        const token = wx.getStorageSync('token');
        if (!token) {
          callback('登录已过期，请重新登录');
          return;
        }
        
        // 尝试两种可能的API路径
        // 1. '/upload/image' (API文档中的路径)
        // 2. '/api/upload/image' (request.js自动添加/api前缀的路径)
        const baseUrl = getApp().globalData.apiBaseUrl;
        const apiUrl = baseUrl + '/api/upload/image'; // 先尝试这个路径
        
        console.log('准备上传图片到:', apiUrl);
        console.log('临时文件路径:', this.data.tempImagePath);
        
        // 使用微信上传文件API
        wx.uploadFile({
          url: apiUrl,
          filePath: this.data.tempImagePath,
          name: 'file', // 确保字段名为'file'，与API文档一致
          formData: {
            type: 'food'  // 指定图片类型为菜品图片
          },
          header: {
            'Authorization': `Bearer ${token}`, // 添加认证头
          },
          success: (uploadRes) => {
            console.log('图片上传状态码:', uploadRes.statusCode);
            console.log('图片上传结果:', uploadRes.data);
            
            // 解析返回的JSON字符串
            try {
              const result = JSON.parse(uploadRes.data);
              console.log('解析后的上传结果:', result);
              
              if (result.code === 200 && result.data && result.data.url) {
                // 上传成功，返回图片URL
                console.log('图片上传成功，URL:', result.data.url);
                
                // 确保返回完整的URL路径
                let imageUrl = result.data.url;
                if (imageUrl && !imageUrl.startsWith('http')) {
                  const baseUrl = getApp().globalData.apiBaseUrl;
                  if (imageUrl.startsWith('/')) {
                    imageUrl = baseUrl + imageUrl;
                  } else {
                    imageUrl = baseUrl + '/' + imageUrl;
                  }
                  console.log('修正后的图片URL:', imageUrl);
                }
                
                callback(null, imageUrl);
              } else {
                // 上传响应不符合预期
                console.error('上传失败详情:', result);
                
                // 如果第一个路径失败，尝试第二个路径
                if (apiUrl.includes('/api/')) {
                  const fallbackUrl = baseUrl + '/upload/image';
                  console.log('尝试备用上传路径:', fallbackUrl);
                  
                  wx.uploadFile({
                    url: fallbackUrl,
                    filePath: this.data.tempImagePath,
                    name: 'file',
                    formData: {
                      type: 'food'
                    },
                    header: {
                      'Authorization': `Bearer ${token}`
                    },
                    success: (res2) => {
                      console.log('备用路径上传状态码:', res2.statusCode);
                      try {
                        const result2 = JSON.parse(res2.data);
                        if (result2.code === 200 && result2.data && result2.data.url) {
                          console.log('备用路径上传成功，URL:', result2.data.url);
                          
                          // 确保返回完整的URL路径
                          let imageUrl = result2.data.url;
                          if (imageUrl && !imageUrl.startsWith('http')) {
                            if (imageUrl.startsWith('/')) {
                              imageUrl = baseUrl + imageUrl;
                            } else {
                              imageUrl = baseUrl + '/' + imageUrl;
                            }
                            console.log('修正后的备用图片URL:', imageUrl);
                          }
                          
                          callback(null, imageUrl);
                        } else {
                          console.error('备用路径上传也失败:', result2);
                          callback(result.message || '图片上传返回异常');
                        }
                      } catch (e) {
                        console.error('解析备用上传结果失败:', e);
                        callback('图片上传返回异常');
                      }
                    },
                    fail: (err2) => {
                      console.error('备用路径上传请求失败:', err2);
                      callback(result.message || '图片上传返回异常');
                    }
                  });
                } else {
                  callback(result.message || '图片上传返回异常');
                }
              }
            } catch (e) {
              console.error('解析上传结果失败:', e, uploadRes.data);
              callback('图片上传响应解析失败');
            }
          },
          fail: (err) => {
            console.error('图片上传请求失败:', err);
            callback('图片上传失败: ' + (err.errMsg || '未知错误'));
          }
        });
      } else if (!this.data.tempImagePath && this.data.isEdit && this.data.originalImage) {
        // 如果清空了图片（编辑模式下），则表示要删除服务器图片或置空
        callback(null, ''); // 传递空字符串表示清空图片
      } else {
        // 图片未更改或新增时未选择图片
        callback(null, this.data.originalImage); //保持原有图片或空
      }
    };

    uploadImageIfNeeded((err, imageUrl) => {
      if (err) {
        wx.hideLoading();
        wx.showToast({ title: err, icon: 'none' });
        return;
      }

      const finalDishData = {
        ...formData,
        image_url: imageUrl, // 使用上传成功后的图片URL
        price: parseFloat(formData.price).toFixed(2) //确保价格是两位小数的字符串
      };
      
      // 检查并修正图片URL
      if (finalDishData.image_url && !finalDishData.image_url.startsWith('http')) {
        // 如果图片URL不是绝对路径，添加服务器基础地址
        const baseUrl = getApp().globalData.apiBaseUrl;
        if (finalDishData.image_url.startsWith('/')) {
          finalDishData.image_url = baseUrl + finalDishData.image_url;
        } else {
          finalDishData.image_url = baseUrl + '/' + finalDishData.image_url;
        }
        console.log('修正后的图片URL:', finalDishData.image_url);
      }
      
      // 从 finalDishData 中移除 category_name，因为它不是后端需要的字段
      delete finalDishData.category_name;
      if (!this.data.isEdit) {
        delete finalDishData.id; // 新增时移除ID
      }

      console.log('最终提交到API的数据:', finalDishData);

      // 实际的API请求
      const apiUrl = this.data.isEdit ? `/merchant/food/items/${finalDishData.id}` : '/merchant/food/items';
      const apiMethod = this.data.isEdit ? 'PUT' : 'POST';

      request({
        url: apiUrl,
        method: apiMethod,
        data: finalDishData
      })
      .then(res => {
        wx.hideLoading();
        if (res && res.code === 200) {
          wx.showToast({ title: '保存成功', icon: 'success' });
          // 返回上一页并通知刷新
          const pages = getCurrentPages();
          const prevPage = pages[pages.length - 2];
          if (prevPage && prevPage.data.needRefresh !== undefined) {
             prevPage.setData({ needRefresh: true });
          }
          wx.navigateBack();
        } else {
          throw new Error(res.message || '保存失败');
        }
      })
      .catch(error => {
        wx.hideLoading();
        wx.showToast({ title: error.message || '保存失败', icon: 'none' });
      });
    });
  }
}); 