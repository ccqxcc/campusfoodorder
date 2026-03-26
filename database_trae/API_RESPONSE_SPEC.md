# API 响应与错误码约定

适用于 `database_trae` 提供的 `/api/...` 接口，以及学生端（`wxapp`）、商家端（`unifood_seller`）请求封装。

## 1. 统一响应体（JSON）

所有业务接口**优先**返回以下结构：

```json
{
  "code": 200,
  "message": "操作成功",
  "data": null
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | number | **200** 表示业务成功；非 200 表示业务失败（与 HTTP 状态可能独立） |
| `message` | string | 人类可读说明，失败时展示给用户 |
| `data` | any / null | 成功时的载荷；无数据时用 `null` |

### 成功

- `code === 200`
- `data` 为对象、数组或 `null`（按接口语义）

### 业务失败

- `code` 常见取值：`400`（参数/业务规则）、`401`（未登录/令牌无效）、`403`（权限不足）、`404`（资源不存在）、`500`（服务器异常）
- `message` 必填（简短中文或英文均可，但需稳定）
- `data` 可为 `null` 或附带结构化错误信息

**实现入口**：`app.py` 中的 `api_response(code, message, data)`。

## 2. HTTP 状态码（与 body 的关系）

| 场景 | HTTP 状态 | 响应体 `code` |
|------|-----------|----------------|
| 多数成功路由 | 200 | 200 |
| `api_response(400, ...)` 等 | 200（当前实现） | 400 等 |
| `token_required` 未带 Token / 过期 | **401** | 401 |
| `user_required` / `merchant_required` | **403** | 403 |
| Flask `404` / `500` 错误处理器 | 200（当前实现） | 404 / 500 |

前端应同时处理：

- HTTP `401`：清除登录态并跳转登录（与 body 中 `code:401` 一致时合并处理）
- HTTP 2xx 但 `body.code !== 200`：按业务失败处理

## 3. 前端封装对齐（当前实现）

- **学生端** `miniprogram/utils/api.js`：以 `code === 200` 为 resolve；其余 reject，并统一补充 `data` 字段（缺省为 `null`）。
- **商家端** `utils/request.js`：与学生端相同约定；无 `code` 字段但 HTTP 2xx 时，包装为 `{ code:200, message, data }`。

## 4. 后续可优化（非必须）

- 为错误类响应统一设置对应 HTTP 状态码（如 400 请求返回 HTTP 400），便于网关与监控；需逐个路由评估兼容性。
- 收敛 `token_required` 等为 `api_response` + 显式 `status` 参数（若改造 `api_response`）。
