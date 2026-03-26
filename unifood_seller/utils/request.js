const apiConfig = require('../config/api.config.js');

/**
 * 发送网络请求
 * @param {Object} options 请求配置
 * @param {Number} retryCount 当前重试次数
 * @param {Number} maxRetry 最大重试次数
 */
function request({ url, method = "GET", data = {}, header = {} }, retryCount = 0, maxRetry = 2) {
  // 某些情况下（例如刚启动/模块加载时机），getApp() 可能返回 undefined
  // 为避免直接读取 globalData 导致页面崩溃，这里做兜底处理。
  let BASE_URL = '';
  try {
    const app = getApp && getApp();
    BASE_URL =
      (app && app.globalData && app.globalData.apiBaseUrl) ||
      wx.getStorageSync('apiBaseUrl') ||
      '';
  } catch (e) {
    BASE_URL = wx.getStorageSync('apiBaseUrl') || '';
  }

  // 与 config/api.config.js 中 ACTIVE 环境保持一致
  if (!BASE_URL) {
    BASE_URL = apiConfig.getDefaultApiRoot();
  }

  // 去掉末尾 /，避免拼接 fullUrl 出现 //api...
  if (typeof BASE_URL === 'string' && BASE_URL.endsWith('/')) {
    BASE_URL = BASE_URL.slice(0, -1);
  }
  
  // 处理URL路径，添加/api前缀
  let apiUrl = url;
  // 如果url不是以/api开头，则添加/api前缀
  if (!url.startsWith('/api') && !url.startsWith('/api/')) {
    // 确保url以/开头
    if (!url.startsWith('/')) {
      apiUrl = '/api/' + url;
    } else {
      // 检查是否merchant开头的路径，这些路径可能已经包含在/api下
      if (url.startsWith('/merchant/')) {
        console.log('检测到merchant路径，原始URL:', url);
        apiUrl = '/api' + url;
        console.log('处理后URL:', apiUrl);
      } else {
        apiUrl = '/api' + url;
      }
    }
  } else {
    console.log('URL已包含/api前缀，不做处理:', url);
  }
  
  // 打印URL转换日志
  console.log('URL转换:', {
    原始url: url,
    处理后apiUrl: apiUrl,
    是否以api开头: url.startsWith('/api') || url.startsWith('/api/'),
    是否以斜杠开头: url.startsWith('/')
  });

  
  const fullUrl = BASE_URL + apiUrl;
  
  // 添加微信登录请求的特殊日志
  if (url.includes('/merchant/login')) {
    console.log('[微信登录] 请求详情:', {
      url: fullUrl,
      method,
      data,
      完整请求地址: fullUrl
    });
  }
  
  console.log(`[请求] ${method} ${fullUrl}`, data);
  
  const storedToken = wx.getStorageSync("token");
  const authToken = storedToken ? `Bearer ${storedToken}` : "";
  console.log(`[Token调试] For URL: ${url}`);
  console.log(`[Token调试] wx.getStorageSync("token"):`, storedToken ? storedToken.substring(0,30) + '...' : 'null or empty');
  console.log(`[Token调试] Authorization Header to be sent:`, authToken ? authToken.substring(0,30) + '...': 'No Token');
  // --- 结束调试Token --- 

  const requestHeaders = {
    ...header, // 保留用户可能传入的其他header
    "Authorization": authToken,
  };

  // 如果是 GET 请求，则移除 Content-Type
  if (method.toUpperCase() === "GET") {
    delete requestHeaders["Content-Type"];
    delete requestHeaders["content-type"]; // 以防万一有小写形式
    console.log(`[Header处理] GET request, removed Content-Type. Current headers for ${url}:`, requestHeaders);
  } else {
    // 对于 POST, PUT 等请求，确保有 Content-Type
    // 如果外部传入的header中没有Content-Type，则默认为application/json
    if (!requestHeaders["Content-Type"] && !requestHeaders["content-type"]) {
      requestHeaders["Content-Type"] = "application/json";
    }
    console.log(`[Header处理] Non-GET request (${method}), ensured Content-Type. Current headers for ${url}:`, requestHeaders);
  }

  return new Promise((resolve, reject) => {
    // GET 请求的 data 会序列化为 query string 拼接到 url；POST 等作为请求体
    const finalData = data;
    console.log(`[Data处理] For ${method} ${url}, original data:`, data, ', final data for wx.request:', finalData);

    const requestTask = wx.request({
      url: fullUrl,
      method,
      data: finalData, // 使用 finalData
      header: requestHeaders, 
      timeout: 30000, // 增加超时时间到30秒
      success(res) {
        console.log(`[响应] ${method} ${url}`, res);
        
        // 首先检查 HTTP 状态码
        if (res.statusCode === 401) {
          console.warn(`[401 未授权] ${method} ${url}，将清除登录信息并跳转到登录页。`);
          const appInst = typeof getApp === 'function' ? getApp() : null;
          if (appInst && typeof appInst.clearLoginInfo === 'function') {
            appInst.clearLoginInfo();
          } else {
            // Fallback: 如果 app.clearLoginInfo 不可用，尝试基础的跳转
            console.error("app.clearLoginInfo is not available. Performing basic redirect.");
            wx.removeStorageSync('token'); // 清除token
            const currentPages = getCurrentPages();
            if (currentPages.length > 0) { 
                const currentPage = currentPages[currentPages.length - 1];
                if (currentPage && currentPage.route !== 'pages/merchant_login/merchant_login') {
                     wx.redirectTo({ url: '/pages/merchant_login/merchant_login' });
                }
            } else { 
                 wx.redirectTo({ url: '/pages/merchant_login/merchant_login' });
            }
          }
          reject({
            code: 401,
            message: '会话已过期或未登录，请重新登录',
            data: null,
            statusCode: 401,
            originalRes: res
          });
          return;
        }

        const payload = res.data;
        // 与后端约定及学生端 api.js 对齐：{ code, message, data }，code===200 成功
        if (payload && typeof payload === 'object' && payload.code !== undefined) {
          const c = Number(payload.code);
          if (c === 200) {
            resolve({
              code: 200,
              message: payload.message != null ? payload.message : '操作成功',
              data: payload.data !== undefined ? payload.data : null
            });
          } else {
            const errorMsg = payload.message || '请求处理失败';
            let displayMsg = errorMsg;
            if (errorMsg.includes('invalid appid')) {
              displayMsg = '应用ID无效，请联系管理员处理';
            } else if (errorMsg.includes('未找到关联的商家')) {
              displayMsg = '未找到关联的商家账号，请先注册或输入商家ID';
            }
            wx.showToast({
              title: displayMsg,
              icon: 'none',
              duration: 2000
            });
            reject({
              code: c,
              message: displayMsg,
              data: payload.data !== undefined ? payload.data : null,
              originalMessage: errorMsg,
              statusCode: res.statusCode
            });
          }
        } else {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            console.warn(
              `[响应异常] ${method} ${url}: HTTP ${res.statusCode} 但无业务 code 字段，已按成功包装`,
              res.data
            );
            resolve({
              code: 200,
              message: 'success',
              data: payload
            });
          } else {
            const errorMsg = `服务器返回错误，状态码: ${res.statusCode}`;
            console.error(`[响应错误] ${method} ${url}: ${errorMsg}`, res);
            wx.showToast({
              title: errorMsg,
              icon: 'none',
              duration: 2000
            });
            reject({
              code: res.statusCode,
              message: errorMsg,
              data: payload,
              statusCode: res.statusCode
            });
          }
        }
      },
      fail(err) {
        console.error(`[请求失败] ${method} ${url}`, err);
        
        let errorMsg = "网络错误"; // Default error message
        let detailForLog = (err && err.errMsg) ? err.errMsg : "无详细错误信息";

        if (err && err.errMsg) {
          const errMsgStr = err.errMsg;
          if (errMsgStr.includes('timeout')) {
            errorMsg = "请求超时，请检查网络连接或稍后重试";
          } else if (errMsgStr.includes('SSL') || errMsgStr.includes('证书') || errMsgStr.includes('解密')) { // Corrected: one less closing parenthesis
            errorMsg = "SSL安全连接失败，请尝试更新API地址";
            detailForLog += "\n\n这通常是由于ngrok地址过期或SSL证书问题导致的。";
          } else if (errMsgStr.includes('abort')) {
            errorMsg = "请求已取消";
          } else if (errMsgStr.includes('fail') && !errMsgStr.includes('timeout')) { // General connection fail
            if (BASE_URL.includes('ngrok')) {
              errorMsg = "服务器连接失败，ngrok地址可能已过期，请更新API地址";
              detailForLog += "\n\nngrok地址通常有效期有限，如果您使用的是临时隧道，请确保更新最新的URL地址。";
              
              setTimeout(() => {
                const appInstance = getApp();
                if (appInstance) { 
                    if (typeof appInstance.promptForNewApiUrl === 'function') {
                        appInstance.promptForNewApiUrl();
                    } else if (typeof appInstance.showApiConfigDialog === 'function') {
                        appInstance.showApiConfigDialog();
                    } else {
                        console.warn("appInstance.promptForNewApiUrl or appInstance.showApiConfigDialog not found for ngrok error.");
                    }
                } else {
                    console.warn("getApp() returned null or undefined in setTimeout for ngrok error.");
                }
              }, 1500);
            } else {
              errorMsg = "服务器连接失败，请检查网络连接或确认服务器是否正常";
            }
          }
        }
        
        // 确保 detailForLog 在拼接前是字符串
        if (typeof detailForLog !== 'string') {
            detailForLog = String(detailForLog);
        }
        detailForLog += `\n\n当前API地址: ${BASE_URL}`;
        detailForLog += `\n完整请求地址: ${fullUrl}`;
        
        wx.showToast({ 
          title: errorMsg, 
          icon: "none",
          duration: 2000
        });

        const rejectionError = {
          code: 0,
          message: errorMsg,
          data: null,
          detail: detailForLog,
          originalError: err
        };
        
        reject(rejectionError);
      }
    });
    
    // return requestTask; // 这行是不需要的，因为 new Promise 的执行函数 wx.request 本身会返回 task
                       // 但我们是在 Promise 构造函数内部，所以不需要返回 requestTask
                       // Promise 本身就是这个异步操作的代理
  });
}

module.exports = {
  request
};
