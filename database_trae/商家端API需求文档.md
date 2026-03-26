# 商家端微信小程序API需求文档

## 基础信息

| 项目 | 说明 |
|------|------|
| 基础URL | `/api` |
| 认证方式 | JWT Token认证 |
| 数据格式 | 所有请求和响应均采用JSON格式 |
| 状态码 | `200`: 成功<br>`400`: 请求参数错误<br>`401`: 未认证<br>`403`: 无权限<br>`404`: 资源不存在<br>`500`: 服务器错误 |

### 统一响应格式

```json
{
  "code": 200,         // 状态码：200成功，400失败
  "message": "操作结果描述",
  "data": {}           // 响应数据，成功时返回
}
```

## 1. 认证与账户管理API

### 1.1 商家注册

- **路径**: `/merchant/register`
- **方法**: POST
- **描述**: 新商家账户注册。此接口接收 `multipart/form-data`，允许同时提交商家信息和上传商家Logo图片。
- **请求头**:
  - `Content-Type: multipart/form-data`
- **请求参数 (表单字段)**:
  - `username`: 商家账号用户名 (string, 必须)
  - `password`: 密码 (string, 必须)
  - `name`: 商家名称 (string, 必须)
  - `address`: 商家地址 (string, 必须)
  - `phone`: 联系电话 (string, 必须)
  - `category`: 餐饮类别 (string, 必须)
  - `description`: 商家描述 (string, 可选)
  - `business_hours`: 营业时间 (string, 可选)
  - `min_price`: 起送价格 (number, 可选)
  - `delivery_fee`: 配送费 (number, 可选)
  - `logo`: 商家logo的URL (string, 可选, 如果不通过文件上传方式提供logo，则可在此处提供URL)
- **请求参数 (文件字段)**:
  - `logo_file`: 商家Logo图片文件 (file, 可选)
    - 如果提供了 `logo_file`，将优先使用此文件作为商家logo。服务器会保存该文件并生成对应的URL存入商家信息。
    - 如果同时提供了 `logo_file` 和 `logo` 表单字段，`logo_file` 会被优先处理。
- **响应**:

```json
{
  "code": 200,
  "message": "注册成功",
  "data": {
    "token": "JWT令牌",
    "merchant": {
      "id": 1,
      "name": "商家名称",
      "logo": "商家logo",
      "status": 1,
      "address": "商家地址",
      "phone": "联系电话",
      "category": "餐饮类别"
    }
  }
}
```

### 1.2 微信登录

- **路径**: `/merchant/login`
- **方法**: POST
- **描述**: 商家微信登录。该接口会获取微信用户的OpenID，并根据请求中是否包含`merchant_id`执行不同的逻辑。
- **请求参数**:

```json
{
  "code": "微信登录code",       // wx.login()获取的code, 必须
  "merchant_id": 1              // 商家ID，可选。
                                // 1. 首次登录或希望绑定新商家时传递。
                                // 2. 如果不传，则尝试使用微信OpenID直接登录已绑定的商家。
}
```

- **处理逻辑**:
    1.  **获取OpenID**: 无论请求中是否包含 `merchant_id`，接口首先通过 `code` 参数调用微信服务，获取当前微信用户的 `OpenID`。
    2.  **分支处理**:
        -   **情况一: 请求中包含 `merchant_id`**
            1.  根据 `merchant_id` 查询商家。
                -   若商家不存在，返回 `{"code": 404, "message": "商家ID不存在"}`。
            2.  若商家存在，检查其是否已关联 `openid`：
                -   **已关联 `openid`**:
                    -   若已关联的 `openid` 与当前用户 `OpenID` 一致，登录成功。
                    -   若不一致，返回 `{"code": 403, "message": "该商家ID已被其他微信账号绑定，无法登录"}`。
                -   **未关联 `openid`**:
                    -   将当前用户 `OpenID` 与该 `merchant_id` 关联（更新商家记录）。
                    -   登录成功。
        -   **情况二: 请求中不包含 `merchant_id`**
            1.  使用当前用户 `OpenID` 在商家表中查询。
                -   若找到已关联的商家，登录成功。
                -   若未找到，返回 `{"code": 401, "message": "当前微信未绑定任何商家账号，请输入商家ID后重试或注册新商家"}`。

- **响应 (成功)**:

```json
{
  "code": 200,
  "message": "登录成功",
  "data": {
    "token": "JWT令牌",
    "merchant": {
      "id": 1,
      "name": "商家名称",
      "logo": "商家logo URL",
      "status": 1
      // 可根据实际情况返回更多商家信息
    }
  }
}
```

- **响应 (失败示例)**:
  - `{"code": 400, "message": "缺少必要参数: code"}`
  - `{"code": 400, "message": "商家ID格式不正确"}` (如果merchant_id非数字)
  - `{"code": 401, "message": "当前微信未绑定任何商家账号，请输入商家ID后重试或注册新商家"}`
  - `{"code": 403, "message": "该商家ID已被其他微信账号绑定，无法登录"}`
  - `{"code": 404, "message": "商家ID不存在"}`
  - `{"code": 500, "message": "调用微信服务失败: ..."}` (实际调用微信API时可能发生)
  - `{"code": 500, "message": "获取openid失败"}` (实际调用微信API时可能发生)
  - `{"code": 500, "message": "数据库更新失败: ..."}`

### 1.3 用户名密码登录

- **路径**: `/merchant/login/password`
- **方法**: POST
- **描述**: 已注册商家使用 **用户名 + 密码** 登录（便于开发联调；生产环境可关闭或走网关限制）。与微信登录互为补充。
- **请求参数**:

```json
{
  "username": "商家注册时的用户名",
  "password": "密码"
}
```

- **响应 (成功)**：与 **1.2 微信登录** 成功响应结构一致（`token` + `merchant`，`merchant` 中可含 `id/name/logo/status/address/phone/category`）。

- **响应 (失败示例)**:
  - `{"code": 400, "message": "缺少必要参数: username 和 password"}`
  - `{"code": 401, "message": "用户名或密码错误"}`

### 1.4 检查Token有效性

- **路径**: `/merchant/check_token`
- **方法**: GET
- **描述**: 检查当前token是否有效
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "Token有效",
  "data": {
    "id": 1,
    "name": "商家名称",
    "logo": "商家logo",
    "status": 1
  }
}
```

## 2. 商家信息管理API

### 2.1 获取商家信息

- **路径**: `/merchant/info`
- **方法**: GET
- **描述**: 获取当前登录商家的详细信息
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "id": 1,
    "name": "餐厅名称",
    "logo": "logo URL",
    "description": "餐厅描述",
    "address": "餐厅地址",
    "phone": "联系电话",
    "business_hours": "09:00-22:00",
    "status": 1,
    "min_price": 15,
    "delivery_fee": 3,
    "category": "中式快餐",
    "created_at": "2023-01-01 12:00:00"
  }
}
```

### 2.2 更新商家信息

- **路径**: `/merchant/info`
- **方法**: PUT
- **描述**: 更新商家信息
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "新餐厅名称",
  "logo": "新logo URL",
  "description": "新餐厅描述",
  "address": "新餐厅地址",
  "phone": "新联系电话",
  "business_hours": "10:00-22:00",
  "min_price": 20,
  "delivery_fee": 5,
  "category": "西式快餐"
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "更新成功",
  "data": {
    "id": 1,
    "name": "新餐厅名称",
    "logo": "新logo URL",
    "description": "新餐厅描述",
    "address": "新餐厅地址",
    "phone": "新联系电话",
    "business_hours": "10:00-22:00",
    "status": 1
  }
}
```

### 2.3 今日经营概览

- **路径**: `/merchant/overview/today`
- **方法**: GET
- **描述**: 获取当前商家「今日」经营汇总（与订单列表使用相同的 **拼单可见性** 规则：拼单子单仅成团且全员付清后计入统计）。
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应 `data` 字段**:

| 字段 | 说明 |
|------|------|
| `total_orders_today` | 今日订单总数（以支付/入队时间计，全部状态） |
| `total_sales_today` | 今日销售额（`float`，口径：`status` 为 2、3、4 的订单金额合计） |
| `unpaid_orders_count` | 待支付订单数（`status=0`） |
| `pending_orders_count` | 待接单订单数（`status=1`） |
| `delivering_orders_count` | 已配送订单数（`status=3`） |

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "total_orders_today": 12,
    "total_sales_today": 886.5,
    "unpaid_orders_count": 0,
    "pending_orders_count": 4,
    "delivering_orders_count": 2
  }
}
```

## 3. 菜品分类管理API

### 3.1 获取所有菜品分类

- **路径**: `/merchant/food/categories`
- **方法**: GET
- **描述**: 获取当前商家的所有菜品分类
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": [
    {
      "id": 1,
      "name": "热销套餐",
      "sort_order": 1
    },
    {
      "id": 2,
      "name": "招牌小吃",
      "sort_order": 2
    }
  ]
}
```

### 3.2 添加菜品分类

- **路径**: `/merchant/food/categories`
- **方法**: POST
- **描述**: 添加新的菜品分类
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "新分类名称",
  "sort_order": 3
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "添加成功",
  "data": {
    "id": 3,
    "name": "新分类名称",
    "merchant_id": 1,
    "sort_order": 3
  }
}
```

### 3.3 更新菜品分类

- **路径**: `/merchant/food/categories/{category_id}`
- **方法**: PUT
- **描述**: 更新指定的菜品分类
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "修改后的分类名称",
  "sort_order": 4
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "更新成功",
  "data": {
    "id": 3,
    "name": "修改后的分类名称",
    "merchant_id": 1,
    "sort_order": 4
  }
}
```

### 3.4 删除菜品分类

- **路径**: `/merchant/food/categories/{category_id}`
- **方法**: DELETE
- **描述**: 删除指定的菜品分类（分类下不能有菜品）
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "删除成功"
}
```

## 4. 菜品管理API

### 4.1 获取菜品列表

- **路径**: `/merchant/food/items`
- **方法**: GET
- **描述**: 获取当前商家的菜品列表
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
category_id: 分类ID (可选)
status: 菜品状态 (可选，0:下架,1:上架)
page: 页码 (可选，默认1)
per_page: 每页数量 (可选，默认10)
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "total": 25,
    "page": 1,
    "per_page": 10,
    "items": [
      {
        "id": 1,
        "name": "宫保鸡丁",
        "description": "麻辣鲜香，口感丰富",
        "price": 28.5,
        "image_url": "菜品图片URL",
        "category_id": 1,
        "category_name": "热销套餐",
        "status": 1,
        "sales": 58
      }
    ]
  }
}
```

### 4.2 添加菜品

- **路径**: `/merchant/food/items`
- **方法**: POST
- **描述**: 添加新菜品
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "新菜品名称",
  "description": "菜品描述",
  "price": 32.5,
  "image_url": "菜品图片URL",
  "category_id": 1,
  "status": 1
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "添加成功",
  "data": {
    "id": 10,
    "name": "新菜品名称",
    "description": "菜品描述",
    "price": 32.5,
    "image_url": "菜品图片URL",
    "category_id": 1,
    "category_name": "热销套餐",
    "merchant_id": 1,
    "status": 1,
    "sales": 0
  }
}
```

### 4.3 更新菜品

- **路径**: `/merchant/food/items/{food_id}`
- **方法**: PUT
- **描述**: 更新菜品信息
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "修改后的菜品名称",
  "description": "修改后的描述",
  "price": 35.0,
  "image_url": "修改后的图片URL",
  "category_id": 2,
  "status": 1
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "更新成功",
  "data": {
    "id": 10,
    "name": "修改后的菜品名称",
    "description": "修改后的描述",
    "price": 35.0,
    "image_url": "修改后的图片URL",
    "category_id": 2,
    "category_name": "招牌小吃",
    "merchant_id": 1,
    "status": 1,
    "sales": 0
  }
}
```

### 4.4 菜品上下架

- **路径**: `/merchant/food/items/{food_id}/status`
- **方法**: PUT
- **描述**: 修改菜品上下架状态
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "status": 0  // 0:下架, 1:上架
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "状态更新成功",
  "data": {
    "id": 10,
    "status": 0,
    "status_text": "已下架"
  }
}
```

### 4.5 删除菜品

- **路径**: `/merchant/food/items/{food_id}`
- **方法**: DELETE
- **描述**: 删除菜品
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "删除成功"
}
```

## 5. 订单管理API

**订单状态约定（与后端 `Order.status` 一致）**

| status | 含义 |
|--------|------|
| 0 | 待支付 |
| 1 | 待接单 |
| 2 | 已接单 |
| 3 | 已配送 |
| 4 | 已完成 |
| 5 | 已取消 |

**拼单可见性**：带有 `group_order_id` 的子订单仅在 **拼单成团且全员已支付并完成 convert**（拼单对商家可见）后才会出现在列表/详情中；未满员或未付清时接口可能返回「订单不存在」或「拼单尚未全员支付完成，暂不可接单/操作」，属预期行为。

### 5.1 获取订单列表

- **路径**: `/merchant/orders`
- **方法**: GET
- **描述**: 获取商家订单列表（可按状态筛选；不传 `status` 则返回当前可见的全部订单）
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
status: 订单状态 (可选，整数 0–5，含义见上表；不传则不限状态)
page: 页码 (可选，默认1)
per_page: 每页数量 (可选，默认10)
start_date / end_date: 可选，预留；当前后端可忽略
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "total": 25,
    "page": 1,
    "per_page": 10,
    "orders": [
      {
        "id": 1,
        "order_no": "ORDER2023050100001",
        "status": 1,
        "status_text": "待接单",
        "total_price": 68.5,
        "user_info": {
          "nickname": "用户昵称",
          "phone": "联系电话"
        },
        "delivery_address": "送餐地址",
        "created_at": "2023-05-01 12:30:00",
        "first_item_name": "宫保鸡丁",
        "total_item_count": 3
      }
    ]
  }
}
```

> `created_at` 展示为支付时间 `paid_at`（若已支付）否则为下单创建时间。列表项含 `first_item_name`、`total_item_count` 便于预览；无商品时可能为 `null` / `0`。

### 5.2 获取订单详情

- **路径**: `/merchant/orders/{order_id}`
- **方法**: GET
- **描述**: 获取订单详细信息
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "id": 1,
    "order_no": "ORDER2023050100001",
    "status": 1,
    "status_text": "待接单",
    "total_price": 68.5,
    "delivery_fee": 5,
    "user_info": {
      "nickname": "用户昵称",
      "phone": "联系电话",
      "avatar": "头像URL"
    },
    "delivery_address": "送餐地址",
    "remark": "订单备注",
    "items": [
      {
        "id": 1,
        "food_id": 10,
        "food_name": "宫保鸡丁",
        "food_image": "菜品图片URL",
        "price": 28.5,
        "quantity": 2,
        "subtotal": 57
      },
      {
        "id": 2,
        "food_id": 15,
        "food_name": "米饭",
        "food_image": "菜品图片URL",
        "price": 3.5,
        "quantity": 2,
        "subtotal": 7
      }
    ],
    "timeline": [
      {
        "status": "created",
        "time": "2023-05-01 12:30:00",
        "description": "订单创建"
      }
    ],
    "created_at": "2023-05-01 12:30:00"
  }
}
```

### 5.3 接受订单

- **路径**: `/merchant/orders/{order_id}/accept`
- **方法**: POST
- **描述**: 商家接受订单
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "接单成功",
  "data": {
    "order_id": 1,
    "status": 2,
    "status_text": "已接单"
  }
}
```

### 5.4 拒绝订单

- **路径**: `/merchant/orders/{order_id}/reject`
- **方法**: POST
- **描述**: 商家拒绝订单
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "reason": "拒绝原因"  // 可选
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "已拒绝订单",
  "data": {
    "order_id": 1,
    "status": 5,
    "status_text": "已取消",
    "reason": "拒绝原因"
  }
}
```

### 5.5 标记已配送

- **路径**: `/merchant/orders/{order_id}/complete`
- **方法**: POST
- **描述**: 商家将订单标记为 **已配送**（用户侧可随后确认收货进入「已完成」；仅当订单当前为「已接单」时可调用）
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "订单已配送",
  "data": {
    "order_id": 1,
    "status": 3,
    "status_text": "已配送"
  }
}
```

## 6. 统计数据API

### 6.1 获取销售统计

- **路径**: `/merchant/statistics/sales`
- **方法**: GET
- **描述**: 获取销售统计数据
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
period: 统计周期 (day, week, month, year, 默认day)
start_date: 开始日期 (YYYY-MM-DD格式，可选)
end_date: 结束日期 (YYYY-MM-DD格式，可选)
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "total_sales": 8820.5,
    "total_orders": 320,
    "period": "day",
    "items": [
      {
        "date": "2023-05-01",
        "sales": 2650.5,
        "orders": 95
      },
      {
        "date": "2023-05-02",
        "sales": 3120.0,
        "orders": 110
      },
      {
        "date": "2023-05-03",
        "sales": 3050.0,
        "orders": 115
      }
    ]
  }
}
```

### 6.2 获取热销菜品

- **路径**: `/merchant/statistics/hot_items`
- **方法**: GET
- **描述**: 获取热销菜品统计
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
period: 统计周期 (day, week, month, year, 默认day)
limit: 返回数量 (默认10)
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "period": "day",
    "date": "2023-05-03",
    "items": [
      {
        "food_id": 10,
        "food_name": "宫保鸡丁",
        "food_image": "菜品图片URL",
        "sales_count": 58,
        "sales_amount": 1653.0
      },
      {
        "food_id": 15,
        "food_name": "回锅肉",
        "food_image": "菜品图片URL",
        "sales_count": 45,
        "sales_amount": 1440.0
      }
    ]
  }
}
```

## 7. 图片上传API

### 7.1 上传图片

- **路径**: `/upload/image`（完整路径为 `{基础URL}/upload/image`，即 `/api/upload/image`）
- **方法**: POST
- **描述**: 上传图片（商家 logo、菜品图片等）。需已登录（与普通用户共用的上传接口，携带有效 JWT 即可）。
- **请求头**:

```
Authorization: Bearer {token}
Content-Type: multipart/form-data
```

- **请求参数**:

```
file: 图片文件（必填，png/jpg/jpeg/gif）
type: 可选；预留字段，当前后端不校验、可忽略
```

- **响应**:

```json
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "url": "/uploads/YYYYMM/xxx_originalname.jpg"
  }
}
```

> 成功时 `data` **仅包含 `url`**（相对路径，需按部署域名拼接为可访问地址）；不包含 `filename`、`size`、`mime_type` 等字段。

## 8. 微信相关API

当前后端 **未提供** 商家端专用的「获取微信支付参数」接口；用户下单支付使用 **用户端** 接口 **`POST /api/payment/wx_params`**（请求体、鉴权与用户订单一致），详见 **用户端 API 文档**。商家端小程序无需、也不应调用已废弃或不存在的 `/merchant/wx/payment_params`。

## 实施建议

1. **API优先级**：
   - 首要实现认证相关API（注册、登录、Token检查）
   - 其次实现商家信息管理API
   - 然后实现菜品和订单管理API

2. **错误处理**：
   - 所有API都应返回统一格式的错误信息
   - 包含错误码、错误信息和详细说明

3. **安全考虑**：
   - 所有API都应验证Token有效性
   - 密码应进行加密存储
   - 关键操作应记录日志
   - **商家登录时，务必校验微信OpenID与`merchant_id`的关联关系，确保数据安全。**

4. **性能优化**：
   - 考虑对频繁访问的API进行缓存
   - 大型列表数据应支持分页

5. **测试环境**：
   - 建议提供测试环境和API文档
   - 支持模拟数据，便于前端开发和测试

6. **数据库建议**:
   - **商家表（例如 `merchants`）应包含一个字段用于存储绑定的微信用户 OpenID (例如 `openid TEXT` 或 `VARCHAR`)。考虑为该字段建立索引以优化查询性能。** 