# 拼单/订单 E2E 脚本说明

## 可行性（对应 4 步）

| 步骤 | 内容 | 实现方式 |
|------|------|----------|
| 1 | N 个商家 + 每家 M 道菜 | `POST /api/merchant/register`（表单）+ `POST /api/merchant/food/categories` + `POST /api/merchant/food/items` |
| 2 | 2N 个用户两两成团，对 N 家商家各下一单 2 人拼单 | `POST /api/user/register/password` + 地址 + `POST /api/group_orders` + `POST /api/group_orders/{id}/join` |
| 3 | 接单、配送 | `POST /api/merchant/orders/{id}/accept` + `.../complete` |
| 4 | 评价 | 先 `POST /api/orders/{id}/confirm`（已配送→已完成），再 `POST /api/orders/{id}/rate` |

**注意**：评价接口要求订单 `status==4`，因此必须在「商家已配送」后由学生先**确认收货**，再评价。

## Pytest 主链路（内存库，无需启动服务）

在 `database_trae` 目录下（建议使用项目 `venv`）：

```bash
python -m pytest tests -v
```

覆盖：用户密码登录 → 模拟支付下单 → 商家接单 → 用户订单列表；以及 `/api/orders/count` 字段完整性。

## 运行前

1. 启动后端：`python run.py`
2. 开启测试账号注册：`ENABLE_TEST_USER_PASSWORD_AUTH=1`（默认多为开启）
3. 安装依赖：`pip install requests`

## 命令示例

```bash
cd database_trae
# 小规模冒烟（2 对商家/用户）
python scripts/e2e_group_order_flow.py --base-url http://127.0.0.1:5000 --pairs 2

# 输出 JUnit 风格 JSON 报告（失败时仍会写入，便于 CI 归档）
python scripts/e2e_group_order_flow.py --base-url http://127.0.0.1:5000 --pairs 2 --report-json ./e2e-report.json

# 规模：10 商家、10×10 菜、10 对用户在约 1 分钟内并发开团
python scripts/e2e_group_order_flow.py --base-url http://127.0.0.1:5000 --pairs 10 --parallel-step2 --report-json ./e2e-report.json
```

## JSON 报告格式（`format: junit-json-1`）

- 根字段：`format`、`testsuites`
- `testsuites`：`name`、`hostname`、`timestamp`（UTC ISO8601）、`time`（总秒数）、`tests`、`failures`、`errors`、`skipped`、`testcase`（数组）
- 每条 `testcase`：
  - 通过：`status: "passed"`，可选 `properties`（如断言的 expected/actual）
  - 失败：`status: "failure"`，`failure.type`、`failure.message`，API 失败时含 `expected`（http_status、body.code）与 `actual`
  - 异常：`status: "error"`，`error.type`、`error.message`

退出码：有失败/错误用例时进程退出码为 `1`；未捕获异常为 `2`。

## 监控扩展建议

- 用 `time.monotonic()` 已为第 2 步打印耗时；可改为输出 JSON Lines 或写入 Prometheus pushgateway。
- CI：失败时非零退出码；可对关键接口加 `/api/health` 再测。
- 不要用小程序自动化测此链路：维护成本高；**HTTP 契约测试**更稳定。
