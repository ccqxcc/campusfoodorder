const { request } = require('../../utils/request');

Page({
  data: {
    categoryId: null, // 用于编辑模式
    categoryName: '',
    sortOrder: '', // 对应API的sort_order，让用户输入数字
    isEdit: false,
    loading: false
  },

  onLoad: function (options) {
    if (options.category) {
      try {
        const category = JSON.parse(decodeURIComponent(options.category));
        this.setData({
          isEdit: true,
          categoryId: category.id,
          categoryName: category.name || '',
          sortOrder: category.sort_order !== undefined ? String(category.sort_order) : ''
        });
        wx.setNavigationBarTitle({ title: '编辑分类' });
      } catch (e) {
        console.error('解析分类数据失败:', e);
        wx.showToast({ title: '加载分类数据失败', icon: 'none' });
        this.setData({ isEdit: false });
        wx.setNavigationBarTitle({ title: '添加分类' });
      }
    } else {
      this.setData({ isEdit: false });
      wx.setNavigationBarTitle({ title: '添加分类' });
    }
  },

  handleNameInput: function(e) {
    this.setData({ categoryName: e.detail.value });
  },

  handleSortOrderInput: function(e) {
    this.setData({ sortOrder: e.detail.value });
  },

  formSubmit: function() {
    if (this.data.loading) return;

    const { categoryName, sortOrder, isEdit, categoryId } = this.data;

    if (!categoryName.trim()) {
      wx.showToast({ title: '请输入分类名称', icon: 'none' });
      return;
    }

    let finalSortOrder = parseInt(sortOrder, 10);
    
    const requestData = {
      name: categoryName.trim()
    };

    // 根据API文档，sort_order 是请求参数。如果用户输入了有效的数字，则加入。
    // 如果sortOrder为空或非数字，后端是否接受，或有默认值？
    // 假设如果用户不输入或输入无效，我们不传递 sort_order，让后端处理默认值或报错。
    // 如果后端要求 sort_order 必须存在，哪怕是0，则需要调整这里的逻辑。
    if (!isNaN(finalSortOrder)) {
      requestData.sort_order = finalSortOrder;
    } else if (sortOrder.trim() !== '' && isNaN(finalSortOrder)) {
        // 用户输入了但不是有效数字
        wx.showToast({ title: '排序权重请输入有效数字', icon: 'none' });
        return;
    }
    // 如果sortOrder为空字符串，则不将 sort_order 加入 requestData

    this.setData({ loading: true });

    let apiUrl = '/merchant/food/categories';
    let apiMethod = 'POST';

    if (isEdit) {
      apiUrl = `/merchant/food/categories/${categoryId}`;
      apiMethod = 'PUT';
    }
    
    // console.log('提交数据:', requestData, 'URL:', apiUrl, 'Method:', apiMethod);

    request({
      url: apiUrl,
      method: apiMethod,
      data: requestData
    })
    .then(res => {
      console.log('API响应 res:', JSON.stringify(res));
      console.log('res.code 类型:', typeof res.code, 'res.code 值:', res.code);
      console.log('isEdit 值:', this.data.isEdit);

      if (res.code === 200) {
        wx.showToast({ title: this.data.isEdit ? '修改成功' : '添加成功', icon: 'success' });
        
        const pages = getCurrentPages();
        const prevPage = pages[pages.length - 2];
        if (prevPage) {
          if (prevPage.route === 'pages/dish_manage/dish_manage' && typeof prevPage.loadCategories === 'function') {
            prevPage.loadCategories(); 
          }
          if (prevPage.route === 'pages/dish_edit/dish_edit' && typeof prevPage.loadCategories === 'function') {
            prevPage.loadCategories();
          }
        }
        setTimeout(() => {
          wx.navigateBack();
        }, 1500);
      } else {
        console.log('进入 else 分支，res.message:', res.message);
        wx.showToast({ title: res.message || (this.data.isEdit ? '修改失败' : '添加失败'), icon: 'none' });
      }
    })
    .catch(err => {
      console.error('操作分类失败:', err);
      wx.showToast({ title: err.message || '操作失败，请重试' , icon: 'none' });
    })
    .finally(() => {
      this.setData({ loading: false });
    });
  }
}); 