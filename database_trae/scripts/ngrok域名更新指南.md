# Ngrok 域名更新指南

## 概述

Ngrok **免费隧道**在重启或会话变化后，公网域名常会变化。小程序请求合法域名也需与之一致。  
本仓库中「后端根地址」约定为：**含协议（`https://`），不含路径后缀，且不要写 `/api`**——业务代码会自动拼接 `/api/...`。

与脚本输出对应关系：

- 使用 `database_trae/scripts/dev_server_with_ngrok.py` 时，控制台会打印例如：`https://xxxx.ngrok-free.app/api`。  
- **写入小程序的应是** `https://xxxx.ngrok-free.app`（与打印内容相比**去掉**末尾的 `/api`）。

脚本可能在工作目录生成 `ngrok_url.txt`，可用来复制根地址（同样只取域名部分，不要多余 `/api`）。

---

## 一、用户端小程序（`wxapp`）

当前 **没有**「配置 API」弹窗入口，请用下面任一方式更新。

### 方式 A：改配置文件（推荐）

编辑 `wxapp/miniprogram/config/api.config.js`，将当前环境的 `apiRoot` 改为新的 Ngrok 根地址，例如：

```javascript
apiRoot: 'https://你的子域.ngrok-free.app'
```

保存后重新编译/预览小程序。

### 方式 B：开发者工具 Storage

1. 微信开发者工具 → **调试器 → Storage**  
2. 新增或修改键：**`apiBaseUrl`**  
3. 值：`https://你的子域.ngrok-free.app`（无尾斜杠、无 `/api`）

优先级见该文件注释：Storage 会覆盖配置文件中的默认 `apiRoot`。

### 方式 C：代码中临时默认（不推荐长期用）

`wxapp/miniprogram/app.js` 仅在启动时从 Storage / `api.config.js` 读取，**没有**在 `globalData` 里写死可生效的默认域名；仍以 **改 `api.config.js` 或 Storage** 为准。

---

## 二、商家端小程序（`unifood_seller`）

### 方式 A：页面内配置（若界面可用）

- **商家登录页**：调试区有 **「配置 API 地址」**，可填入新根地址并联调检测。  
- **商家仪表盘**等处也可能提供「配置 API」类按钮（以当前界面为准）。

根地址规则相同：**`https://...ngrok-free.app`**，不要带 `/api`。

### 方式 B：配置文件 + Storage

编辑 `unifood_seller/config/api.config.js` 中对应环境的根地址，或使用 Storage 键 **`apiBaseUrl`** 覆盖（与 `app.onLaunch` 逻辑一致）。

---

## 三、微信公众平台

1. **小程序后台 → 开发管理 → 开发设置 → 服务器域名**  
2. **request 合法域名**：添加 **`https://你的子域.ngrok-free.app`**（只填**域名**，不要带 `/api` 等路径）。  
3. 免费 Ngrok 子域变化后，需删除旧域名、添加新域名并重新保存。

---

## 四、连接异常排查

1. 本机 Flask 是否在 **5000** 端口监听（与 `dev_server_with_ngrok.py` 中 `setup_ngrok(port=5000)` 一致）。  
2. Ngrok 进程是否仍在运行、终端里的 **公网 URL 是否已变**。  
3. 小程序里配置的根地址是否与当前隧道一致，且 **未多写 `/api`**。  
4. 用户端可在首页等页面观察接口报错；商家端登录页可查看当前 **API 地址**调试信息与连通性检测。  
5. 使用免费 `*.ngrok-free.app` 时，浏览器首次访问可能出现拦截页；**小程序 `wx.request` 多数场景正常**，若遇 403 等可查阅 [Ngrok 文档](https://ngrok.com/docs) 中关于请求头/付费策略的说明。

---

## 五、示例

新隧道根地址示例：

```text
https://ab12-122-227-161-170.ngrok-free.app
```

- 用户端 `api.config.js` 的 `apiRoot` 或 Storage `apiBaseUrl` 填上式整串即可。  
- 实际请求会变为：`https://ab12-.../api/user/login` 等（由 `getStudentApiBaseUrl()` 或商家端请求封装拼接）。

---

## 六、注意事项（与当前实现对齐）

1. 根地址持久化在用户端为 **Storage `apiBaseUrl`**；商家端同样使用该键名时可与全局约定一致。  
2. 必须带 **`https://`**（本地局域网调试可用 `http://IP:5000`，与 Ngrok HTTPS 无关）。  
3. **不要**在根地址末尾加 `/api`——否则可能变成 `.../api/api/...` 重复。  
4. Authtoken、本地 `ngrok.exe` 路径等见同目录 `dev_server_with_ngrok.py`、`内网穿透配置指南.md`。
