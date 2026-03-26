# 学生端 API 配置

- 默认环境在 `api.config.js` 中通过常量 **`ACTIVE`**（`dev` / `staging` / `prod`）切换。
- 各环境的 `apiRoot` 为**后端根地址**，**不要**带末尾 `/`，**不要**带 `/api`（例如 `http://192.168.1.5:5000`）。
- **真机调试**：将 `dev.apiRoot` 改为你电脑的局域网 IP；或在开发者工具本地存储写入 `apiBaseUrl` 覆盖（与商家端小程序相同 key，互不冲突）。
