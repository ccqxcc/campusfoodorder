const api = require('../../utils/api.js');
const util = require('../../utils/util.js'); // 引入工具库

Page({
  data: {
    formData: {
      id: null,
      name: '',
      phone: '',
      gender: 1, // 默认男
      campus: '',
      building: '',
      room: '',
      is_default: false
    },
    genderOptions: [
      { name: '男', value: 1 },
      { name: '女', value: 2 }
    ],
    allCampusData: [],
    campusList: [],
    campusIndex: 0,
    buildingList: [],
    buildingIndex: 0,
    isEditMode: false,
    pageReady: false // 用于控制页面主要内容是否渲染，防止数据未加载时picker等出现问题
  },

  onLoad: async function (options) {
    wx.showLoading({ title: '加载中...', mask: true });
    try {
      await this.loadCampusData(); // 首先确保校区数据加载完毕

      if (options.id) { // 编辑模式
        this.setData({ isEditMode: true, 'formData.id': options.id });
        wx.setNavigationBarTitle({ title: '编辑地址' });
        const res = await api.address.getAddressDetail(options.id);
        if (res.code === 200 && res.data) {
          this.setData({ formData: res.data });
          this.updatePickersForEdit(res.data); // 根据加载的地址数据更新picker
        } else {
          util.showToast(res.message || '加载地址信息失败', 'none');
          setTimeout(() => wx.navigateBack(), 1500);
          return; // 提前返回，不显示页面内容
        }
      } else { // 新增模式
        this.setData({ isEditMode: false });
        wx.setNavigationBarTitle({ title: '新增地址' });
        if (this.data.allCampusData.length > 0) {
          this.setData({ 'formData.campus': this.data.allCampusData[0].name });
          this.updateBuildingPicker(0);
        }
      }
      this.setData({ pageReady: true }); // 数据准备就绪，可以渲染页面
    } catch (error) {
      console.error("onLoad 处理失败:", error); // 这个catch可能由getAddressDetail的异常触发
      util.showToast('页面数据加载时发生错误', 'none');
      setTimeout(() => wx.navigateBack(), 1500);
    } finally {
      wx.hideLoading();
    }
  },

  loadCampusData: function () {
    return new Promise((resolve) => { // 修改：总是resolve
      api.config.getCampusList().then(res => {
        if (res.code === 200 && res.data && res.data.length > 0) {
          this.setData({
            allCampusData: res.data,
            campusList: res.data // picker的range直接使用完整对象数组，range-key="name"
          });
        } else {
          util.showToast('校区数据加载失败，请稍后重试或联系客服', 'none');
          this.setData({ allCampusData: [], campusList: [] });
        }
      }).catch(err => {
        console.error("加载校区数据失败(请求异常)", err);
        util.showToast('校区数据请求异常，请检查网络或联系客服', 'none');
        this.setData({ allCampusData: [], campusList: [] });
      }).finally(() => {
        resolve(); // 无论成功或失败，都resolve，让onLoad继续执行
      });
    });
  },
  
  // 编辑模式下，根据加载的地址数据更新picker的选中状态
  updatePickersForEdit: function(addressData) {
    if (!addressData || !this.data.allCampusData.length) return;

    const campusIdx = this.data.allCampusData.findIndex(c => c.name === addressData.campus);
    if (campusIdx !== -1) {
      this.setData({ campusIndex: campusIdx });
      this.updateBuildingPicker(campusIdx, () => {
        if (this.data.buildingList.length > 0) {
          const buildingIdx = this.data.buildingList.findIndex(b => b === addressData.building);
          if (buildingIdx !== -1) {
            this.setData({ buildingIndex: buildingIdx });
          }
        }
      });
    } else {
      // 如果找不到匹配的校区，默认选中第一个，并更新楼栋
      this.setData({ campusIndex: 0 });
      this.updateBuildingPicker(0);
    }
  },

  updateBuildingPicker: function(campusIdx, callback) {
    const selectedCampus = this.data.allCampusData[campusIdx];
    if (selectedCampus && selectedCampus.buildings) {
      this.setData({
        buildingList: selectedCampus.buildings,
        buildingIndex: 0 // 切换校区后，楼栋默认选第一个
      }, () => {
        // 更新formData中的building值，以防用户只选校区不选楼栋就保存
        if (this.data.buildingList.length > 0) {
            this.setData({ 'formData.building': this.data.buildingList[0]});
        }
        if (typeof callback === 'function') callback();
      });
    } else {
      this.setData({ buildingList: [], buildingIndex: 0, 'formData.building': '' });
      if (typeof callback === 'function') callback();
    }
  },

  onGenderChange: function(e) {
    this.setData({ 'formData.gender': parseInt(e.detail.value) });
  },

  onCampusChange: function(e) {
    const selectedCampusIndex = parseInt(e.detail.value);
    this.setData({
      campusIndex: selectedCampusIndex,
      'formData.campus': this.data.campusList[selectedCampusIndex].name
    });
    this.updateBuildingPicker(selectedCampusIndex);
  },

  onBuildingChange: function(e) {
    const selectedBuildingIndex = parseInt(e.detail.value);
    this.setData({
      buildingIndex: selectedBuildingIndex,
      'formData.building': this.data.buildingList[selectedBuildingIndex]
    });
  },

  onDefaultChange: function(e) {
    this.setData({ 'formData.is_default': e.detail.value });
  },

  validateForm: function(data) {
    if (!data.name.trim()) { util.showToast('请输入姓名', 'none'); return false; }
    
    // 对手机号进行处理和校验
    const phoneNumber = data.phone ? String(data.phone).trim() : '';
    if (!phoneNumber || !/^1[3-9]\d{9}$/.test(phoneNumber)) { util.showToast('手机号格式错误', 'none'); return false; }
    
    // 校区和楼栋暂时不作强校验，因为可能加载失败
    // if (!data.campus) { util.showToast('请选择校区', 'none'); return false; }
    if (!data.room.trim()) { util.showToast('请输入详细地址', 'none'); return false; }
    return true;
  },

  saveAddress: async function (e) {
    // 从wxml的form中获取的值，主要是input type=text的值
    const formInputValues = e.detail.value;

    // 构建完整的待提交数据，结合 picker, switch, radio-group 的data值
    const addressDataToSave = {
      id: this.data.formData.id, // 编辑时需要id
      name: formInputValues.name.trim(),
      phone: formInputValues.phone,
      gender: this.data.formData.gender,
      campus: (this.data.campusList && this.data.campusList[this.data.campusIndex]) ? this.data.campusList[this.data.campusIndex].name : '',
      building: (this.data.buildingList && this.data.buildingList.length > 0 && this.data.buildingList[this.data.buildingIndex]) ? this.data.buildingList[this.data.buildingIndex] : '',
      room: formInputValues.room.trim(),
      is_default: this.data.formData.is_default
    };

    if (!this.validateForm(addressDataToSave)) return;

    wx.showLoading({ title: '保存中...', mask: true });
    try {
      let response;
      if (this.data.isEditMode && addressDataToSave.id) {
        response = await api.address.updateAddress(addressDataToSave.id, addressDataToSave);
      } else {
        // 新增时，移除id字段，确保API接收纯净的addData
        const { id, ...addData } = addressDataToSave;
        response = await api.address.addAddress(addData); // 修改：使用 addAddress
      }

      if (response.code === 200) {
        util.showToast('保存成功', 'success');
        // 通知上一个页面刷新数据
        const pages = getCurrentPages();
        if (pages.length > 1) {
            const prevPage = pages[pages.length - 2];
            if (prevPage.route === 'pages/address/address' && typeof prevPage.loadAddressList === 'function') {
                prevPage.loadAddressList();
            }
        }
        setTimeout(() => wx.navigateBack(), 800); // 延迟一点返回，让toast显示完整
      } else {
        util.showToast(response.message || '保存失败', 'none');
      }
    } catch (error) {
      console.error("保存地址失败", error);
      util.showToast(error.message || '请求保存失败', 'none');
    } finally {
      wx.hideLoading();
    }
  },

  deleteAddressOnEditPage: function() {
    if (!this.data.formData.id) return;
    wx.showModal({
      title: '确认删除',
      content: '您确定要删除这条地址吗？',
      confirmColor: '#fa5151', // 与wxml中按钮颜色协调
      success: async (res) => {
        if (res.confirm) {
          wx.showLoading({ title: '删除中...', mask: true });
          try {
            const delRes = await api.address.deleteAddress(this.data.formData.id);
            if (delRes.code === 200) {
              util.showToast('删除成功', 'success');
              const pages = getCurrentPages();
              if (pages.length > 1) {
                  const prevPage = pages[pages.length - 2];
                  if (prevPage.route === 'pages/address/address' && typeof prevPage.loadAddressList === 'function') {
                      prevPage.loadAddressList();
                  }
              }
              setTimeout(() => wx.navigateBack(), 800);
            } else {
              util.showToast(delRes.message || '删除失败', 'none');
            }
          } catch (error) {
            console.error("请求删除地址失败", error);
            util.showToast(error.message || '请求删除失败', 'none');
          } finally {
            wx.hideLoading();
          }
        }
      }
    });
  }
}); 