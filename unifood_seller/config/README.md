# 商家端 API 配置

- 默认环境见 `api.config.js` 中的 **`ACTIVE`** 与各环境 `apiRoot`。
- `apiRoot` 为后端根地址，**不含** `/api`（与 `utils/request.js` 自动拼接 `/api/...` 一致）。
- 可在应用内「API 配置」或 Storage 写入 `apiBaseUrl` 覆盖默认项。
