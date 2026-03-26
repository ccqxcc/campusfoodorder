const app = getApp()
const { request } = require('../../utils/request')

Page({
  data: {
    loading: true,
    error: null,
    dishList: [],
    categories: [{id: '', name: '全部分类'}], // 初始分类数据
    categoryIndex: 0, // 默认选中"全部分类"
    selectedCategoryId: '', // 当前选中的分类ID
    page: 1,
    perPage: 10,
    total: 0,
    needRefresh: false, // 添加一个刷新标记，用于从其他页面返回时指示是否需要刷新
    initialDataLoaded: false // 新增标记，用于控制首次数据加载
  },

  onLoad: function (options) {
    // onLoad 中主要进行一些不依赖登录状态的初始化，或设置参数
    // 核心数据加载移到 onShow 中，在登录检查之后执行
    console.log('DishManage onLoad: options:', options);
  },

  onShow: function () {
    const appInstance = getApp(); 

    if (!appInstance.getLoginStatus()) {
      console.log('DishManage onShow: 用户未登录。将调用 app.clearLoginInfo()。');
      appInstance.clearLoginInfo(); 
      return; 
    }

    console.log('DishManage onShow: 用户已登录，继续页面加载逻辑。');
    
    // 检查是否是首次加载数据，或者是否有刷新标记
    if (!this.data.initialDataLoaded) {
        console.log('DishManage onShow: 首次加载数据 (或登录后首次显示)');
        this.loadCategories();
        this.loadDishes();
        this.setData({ initialDataLoaded: true, needRefresh: false }); // 加载后，设置已加载，并清除刷新标记
    } else if (this.data.needRefresh) {
      console.log('DishManage onShow: 需要刷新数据 (needRefresh is true)');
      this.loadCategories(); 
      this.loadDishes();     
      this.setData({ needRefresh: false }); 
    }
    // 如果既不是首次加载，也不需要刷新，则不执行任何操作
  },

  // 加载菜品分类
  loadCategories: function () {
    request({
      url: '/merchant/food/categories',
      method: 'GET'
    })
    .then(response => {
      // 假设 request 函数已按方案一修改，response 是 {code, data, message}
      if (response && response.code === 200 && Array.isArray(response.data)) {
        const serverCategories = response.data;
        const allCategories = [{id: '', name: '全部分类'}, ...serverCategories];
        
        // 保持当前选中的分类（如果还在新的分类列表中）
        let currentCategoryStillExists = false;
        let newCategoryIndex = 0; // 默认回到"全部分类"
        if (this.data.selectedCategoryId) {
          const foundIndex = allCategories.findIndex(cat => cat.id === this.data.selectedCategoryId);
          if (foundIndex !== -1) {
            newCategoryIndex = foundIndex;
            currentCategoryStillExists = true;
          }
        }

        this.setData({
           categories: allCategories,
           categoryIndex: newCategoryIndex,
           // 如果之前的选中分类不在了，selectedCategoryId 应该重置为'' (全部分类)
           selectedCategoryId: currentCategoryStillExists ? this.data.selectedCategoryId : ''
        });

        // 如果之前的选中分类ID不存在了，并且当前不是"全部分类"，则需要重新加载菜品
        if (!currentCategoryStillExists && this.data.selectedCategoryId !== '') {
          this.loadDishes();
        }

      } else {
        console.error('加载分类数据格式不正确或失败:', response);
        // 保留至少有"全部分类"选项，或给出错误提示
        this.setData({ categories: [{id: '', name: '全部分类'}], categoryIndex: 0, selectedCategoryId: '' });
        // 可以选择是否toast提示
        // wx.showToast({ title: response.message || '分类加载异常', icon: 'none' });
      }
    })
    .catch(err => {
      console.error('加载分类请求失败:', err);
      this.setData({ categories: [{id: '', name: '全部分类'}], categoryIndex: 0, selectedCategoryId: '' });
      // wx.showToast({ title: '分类加载请求失败', icon: 'none' });
    });
  },

  // 加载菜品列表
  loadDishes: function () {
    this.setData({ loading: true, error: null })
    
    // 构建请求参数
    const params = {
      page: this.data.page,
      per_page: this.data.perPage
    }
    
    if (this.data.selectedCategoryId) {
      params.category_id = this.data.selectedCategoryId
    }
    
    request({
      url: '/merchant/food/items',
      method: 'GET',
      data: params
    })
    .then(response => {
      // 假设 request 返回的是 {code, data: {items, total}, message}
      if (response && response.code === 200 && response.data) {
        this.setData({
          dishList: response.data.items || [],
          total: response.data.total || 0,
          loading: false
        })
      } else {
         throw new Error(response.message || '加载菜品列表失败');
      }
    })
    .catch(err => {
      this.setData({
        error: err.message || '加载菜品失败',
        loading: false,
        dishList: [] // 清空列表以防显示旧数据
      })
      console.error('加载菜品失败', err)
    })
  },

  // 分类变更
  onCategoryChange: function (e) {
    const index = e.detail.value
    const selectedCategory = this.data.categories[index]
    
    this.setData({
      categoryIndex: index,
      selectedCategoryId: selectedCategory.id,
      page: 1 // 重置页码
    }, () => {
      this.loadDishes()
    })
  },

  // 切换菜品上下架状态
  toggleDishStatus: function (e) {
    const dishId = e.currentTarget.dataset.id
    const originalStatus = this.data.dishList.find(d => d.id === dishId)?.status
    const newStatus = e.detail.value ? 1 : 0 // 开关打开为1(上架)，关闭为0(下架)
    
    wx.showLoading({ title: '更新中...' })
    
    request({
      url: `/merchant/food/items/${dishId}/status`,
      method: 'PUT',
      data: {
        status: newStatus
      }
    })
    .then(response => {
      if (response && response.code === 200) {
        // 更新本地列表
        const dishList = this.data.dishList.map(dish => {
          if (dish.id === dishId) {
            return {
              ...dish,
              status: newStatus
            }
          }
          return dish
        })
        
        this.setData({ dishList })
        
        wx.showToast({
          title: newStatus === 1 ? '已上架' : '已下架',
          icon: 'success'
        })
      } else {
        throw new Error(response.message || '操作失败');
      }
    })
    .catch(err => {
      // 操作失败，尝试回滚Switch的状态（如果可以）或提示用户
      // 注意：直接修改 switch 的 checked 属性可能不会触发其 bindchange 事件
      // 最好的方式是刷新整个列表或者让用户手动校正
      wx.showToast({ title: err.message || '操作失败', icon: 'none' })
      // 为了UI上回滚，可以强制刷新数据或者找到对应dish，并将其status设回originalStatus再setData
      // 但这可能导致数据与服务器不一致，这里简单提示错误
      this.loadDishes() // 重新加载以获取服务器最新状态
    })
    .finally(() => {
      wx.hideLoading()
    })
  },

  // 添加分类
  addCategory: function () {
    wx.navigateTo({
      url: '/pages/category_edit/category_edit',
    })
  },

  // 添加菜品
  addDish: function () {
    // 传递当前选中的分类ID（如果不是"全部分类"）给添加菜品页，方便默认选中
    let url = '/pages/dish_edit/dish_edit';
    if (this.data.selectedCategoryId) {
      url += `?categoryId=${this.data.selectedCategoryId}`;
    }
    wx.navigateTo({
      url: url,
    })
  },

  // 编辑菜品
  editDish: function (e) {
    const dish = e.currentTarget.dataset.dish
    // 将菜品数据序列化为URL参数
    const dishData = encodeURIComponent(JSON.stringify(dish))
    wx.navigateTo({
      url: `/pages/dish_edit/dish_edit?dish=${dishData}`,
    })
  },

  // 删除菜品
  deleteDish: function (e) {
    const dishId = e.currentTarget.dataset.id
    
    wx.showModal({
      title: '确认删除',
      content: '确定要删除该菜品吗？此操作不可撤销',
      confirmColor: '#ff6b4a',
      success: (res) => {
        if (res.confirm) {
          wx.showLoading({ title: '删除中...' })
          
          request({
            url: `/merchant/food/items/${dishId}`,
            method: 'DELETE'
          })
          .then(response => {
            if (response && response.code === 200) {
              wx.showToast({
                title: response.message || '删除成功',
                icon: 'success'
              })
              // 优化：可以只从本地列表移除，或者重新加载当前页
              this.loadDishes() // 简单起见，重新加载整个列表
            } else {
              throw new Error(response.message || '删除失败');
            }
          })
          .catch(err => {
            wx.showToast({
              title: err.message || '删除操作失败',
              icon: 'none'
            })
          })
          .finally(() => {
            wx.hideLoading()
          })
        }
      }
    })
  },

  // 图片加载错误处理
  onImageError: function(e) {
    console.error('图片加载失败:', e);
    const index = e.currentTarget.dataset.index;
    
    // 如果图片URL是相对路径，尝试转换为绝对路径
    const dish = this.data.dishList[index];
    if (dish) {
      let imageUrl = dish.image_url || dish.image;
      
      if (imageUrl && !imageUrl.startsWith('http')) {
        // 尝试修复图片URL
        const baseUrl = getApp().globalData.apiBaseUrl;
        const fixedUrl = imageUrl.startsWith('/') ? 
                        baseUrl + imageUrl : 
                        baseUrl + '/' + imageUrl;
        
        console.log(`尝试修复图片URL: ${imageUrl} -> ${fixedUrl}`);
        
        // 更新列表中的图片URL
        const key = `dishList[${index}].image_url`;
        this.setData({
          [key]: fixedUrl
        });
      } else {
        // 如果URL已经是绝对路径但仍然失败，使用默认图片
        const key = `dishList[${index}].image_url`;
        this.setData({
          [key]: '/images/default-dish.png'
        });
      }
    }
  },

  // 返回首页
  goToDashboard: function () {
    wx.reLaunch({
      url: '/pages/merchant_dashboard/merchant_dashboard'
    })
  },

  // 跳转到编辑分类页面
  editCategory: function(e) {
    const categoryToEdit = e.currentTarget.dataset.category;
    if (!categoryToEdit || !categoryToEdit.id) {
      wx.showToast({ title: '无法编辑该分类', icon: 'none' });
      return;
    }
    wx.navigateTo({
      url: '/pages/category_edit/category_edit?category=' + encodeURIComponent(JSON.stringify(categoryToEdit))
    });
  },

  // 删除分类
  deleteCategory: function(e) {
    const categoryId = e.currentTarget.dataset.id;
    const categoryName = e.currentTarget.dataset.name;

    if (!categoryId) {
      wx.showToast({ title: '无效的分类ID', icon: 'none' });
      return;
    }

    wx.showModal({
      title: '确认删除',
      content: `确定要删除分类 " ${categoryName} " 吗？\n注意：如果分类下有菜品，可能无法删除。`,
      confirmColor: '#ff6b4a', // 主题色
      success: (res) => {
        if (res.confirm) {
          wx.showLoading({ title: '删除中...' });
          request({
            url: `/merchant/food/categories/${categoryId}`,
            method: 'DELETE'
          })
          .then(response => {
            if (response && response.code === 200) {
              wx.showToast({ title: response.message || '删除成功', icon: 'success' });
              // 从本地 categories 数组中移除
              const updatedCategories = this.data.categories.filter(cat => cat.id !== categoryId);
              // 检查当前选中的分类是否是被删除的分类
              let newCategoryIndex = this.data.categoryIndex;
              let newSelectedCategoryId = this.data.selectedCategoryId;

              if (this.data.selectedCategoryId === categoryId) {
                // 如果删除的是当前选中的分类，则重置为"全部分类"
                newCategoryIndex = 0;
                newSelectedCategoryId = '';
              } else {
                // 如果删除的不是当前选中分类，需要重新计算当前选中分类的index
                newCategoryIndex = updatedCategories.findIndex(cat => cat.id === this.data.selectedCategoryId);
                if(newCategoryIndex === -1) { // 以防万一，找不到就回到全部分类
                    newCategoryIndex = 0;
                    newSelectedCategoryId = '';
                }
              }

              this.setData({
                categories: updatedCategories,
                categoryIndex: newCategoryIndex,
                selectedCategoryId: newSelectedCategoryId,
                page: 1 // 重置菜品列表的页码，因为分类已变
              }, () => {
                this.loadDishes(); // 重新加载菜品列表，因为分类可能影响显示
              });

            } else {
              // 删除失败，显示后端返回的message
              throw new Error(response.message || '删除失败，请重试');
            }
          })
          .catch(err => {
            wx.showToast({ title: err.message || '删除操作失败', icon: 'none' });
          })
          .finally(() => {
            wx.hideLoading();
          });
        }
      }
    });
  },
})