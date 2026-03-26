# 用户端微信小程序API需求文档

## 基础信息

| 项目 | 说明 |
|------|------|
| 基础URL | `/api` |
| 路径约定 | 下文路径如无特殊说明均为「相对基础 URL」的 suffix，例如 `/user/login` 即请求 `.../api/user/login`；已写完整前缀的 `/api/...` 与之一致。 |
| 认证方式 | JWT Token认证（`Authorization: Bearer {token}`）；个别公开接口见各节说明 |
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

### 1.1 微信一键登录

- **路径**: `/user/login`
- **方法**: POST
- **描述**: 用户通过微信授权登录
- **请求参数**:

```json
{
  "code": "微信登录code",       // wx.login()获取的code (首次登录或openid失效时必须)
  "openid": "用户的OpenID",    // 可选，用户再次登录时由前端缓存回传
  "user_info": {                // 微信获取的用户信息，可选 (首次登录或创建新用户时建议提供)
    "nickname": "用户昵称",
    "avatar": "头像URL",
    "gender": 1                 // 性别：0未知，1男，2女
  }
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "登录成功",
  "data": {
    "token": "JWT令牌",
    "user": {
      "id": 1,
      "openid": "用户的OpenID",
      "nickname": "用户昵称",
      "avatar": "头像URL",
      "phone": "手机号",
      "is_new_user": false,
      "username": null
    },
    "wx_identity": {           // 新增：微信身份标识
      "openid": "用户的OpenID"
    }
  }
}
```

### 1.2 更新用户信息

- **路径**: `/user/info`
- **方法**: PUT
- **描述**: 更新用户个人信息
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "nickname": "新昵称",        // 可选
  "avatar": "新头像URL",       // 可选
  "gender": 1,                 // 可选，性别：0未知，1男，2女
  "phone": "手机号",           // 可选
  "campus": "所在校区"         // 可选
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "更新成功",
  "data": {
    "id": 1,
    "nickname": "新昵称",
    "avatar": "新头像URL",
    "gender": 1,
    "phone": "手机号",
    "campus": "所在校区"
  }
}
```

### 1.3 获取用户信息

- **路径**: `/user/info`
- **方法**: GET
- **描述**: 获取当前登录用户的详细信息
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
    "nickname": "用户昵称",
    "avatar": "头像URL",
    "gender": 1,
    "phone": "手机号",
    "campus": "所在校区",
    "created_at": "2023-01-01 12:00:00"
  }
}
```

### 1.4 检查Token有效性

- **路径**: `/user/check_token`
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
    "nickname": "用户昵称",
    "avatar": "头像URL"
  }
}
```

### 1.5 测试环境：用户名密码注册

仅当服务端开启 `ENABLE_TEST_USER_PASSWORD_AUTH` 时可用；生产环境通常关闭，将返回 `403`。

- **路径**: `/user/register/password`
- **方法**: POST
- **描述**: 使用用户名、密码注册本地测试账号（非微信openid体系，`openid` 由后端生成）
- **请求参数**:

```json
{
  "username": "test_user",
  "password": "至少6位",
  "nickname": "可选，默认同用户名"
}
```

- **成功响应**: 与 1.1 结构相同（`token`、`user`、`wx_identity`），`user.username` 为注册名。

### 1.6 测试环境：用户名密码登录

- **路径**: `/user/login/password`
- **方法**: POST
- **描述**: 测试账号登录；关闭开关时返回 `403`。
- **请求参数**:

```json
{
  "username": "test_user",
  "password": "密码"
}
```

- **成功响应**: 同 1.1（`is_new_user` 一般为 `false`）。

## 2. 地址管理API

### 2.1 获取地址列表

- **路径**: `/user/addresses`
- **方法**: GET
- **描述**: 获取当前用户的收货地址列表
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
      "name": "张三",
      "phone": "13800138000",
      "gender": 1,
      "campus": "东校区",
      "building": "1号宿舍楼",
      "room": "101",
      "address_detail": "东校区1号宿舍楼101室",
      "is_default": true
    },
    {
      "id": 2,
      "name": "张三",
      "phone": "13800138000",
      "gender": 1,
      "campus": "西校区",
      "building": "2号教学楼",
      "room": "201",
      "address_detail": "西校区2号教学楼201室",
      "is_default": false
    }
  ]
}
```

### 2.2 添加地址

- **路径**: `/user/addresses`
- **方法**: POST
- **描述**: 添加新的收货地址
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "收货人姓名",
  "phone": "联系电话",
  "gender": 1,                 // 性别：0未知，1男，2女
  "campus": "校区名称",
  "building": "建筑名称",
  "room": "房间号",
  "is_default": false          // 是否默认地址
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "添加成功",
  "data": {
    "id": 3,
    "name": "收货人姓名",
    "phone": "联系电话",
    "gender": 1,
    "campus": "校区名称",
    "building": "建筑名称",
    "room": "房间号",
    "address_detail": "校区名称建筑名称房间号",
    "is_default": false
  }
}
```

### 2.3 更新地址

- **路径**: `/user/addresses/{address_id}`
- **方法**: PUT
- **描述**: 更新指定的收货地址
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "name": "新收货人姓名",
  "phone": "新联系电话",
  "gender": 2,
  "campus": "新校区名称",
  "building": "新建筑名称",
  "room": "新房间号",
  "is_default": true
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "更新成功",
  "data": {
    "id": 3,
    "name": "新收货人姓名",
    "phone": "新联系电话",
    "gender": 2,
    "campus": "新校区名称",
    "building": "新建筑名称",
    "room": "新房间号",
    "address_detail": "新校区名称新建筑名称新房间号",
    "is_default": true
  }
}
```

### 2.4 删除地址

- **路径**: `/user/addresses/{address_id}`
- **方法**: DELETE
- **描述**: 删除指定的收货地址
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

### 2.5 设置默认地址

- **路径**: `/user/addresses/{address_id}/default`
- **方法**: PUT
- **描述**: 设置指定地址为默认地址
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "设置成功",
  "data": {
    "id": 3,
    "is_default": true
  }
}
```

## 3. 商家浏览API

### 3.1 获取商家列表

- **路径**: `/merchants`
- **方法**: GET
- **描述**: 获取商家列表
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
category: 商家分类 (可选)
keyword: 搜索关键词 (可选)
campus: 校区 (可选)
page: 页码 (可选，默认1)
per_page: 每页数量 (可选，默认10)
```

> 说明：`campus` 参数当前后端未参与筛选（预留）。

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "total": 25,
    "page": 1,
    "per_page": 10,
    "merchants": [
      {
        "id": 1,
        "name": "餐厅名称",
        "logo": "https://yourdomain.com/uploads/xxxx.jpg",
        "description": "餐厅描述",
        "category": "中式快餐",
        "business_hours": "09:00-22:00",
        "min_price": 15,
        "delivery_fee": 3,
        "rating": 4.8,
        "monthly_sales": 1200
      }
    ]
  }
}
```

### 3.2 获取商家详情

- **路径**: `/merchants/{merchant_id}`
- **方法**: GET
- **描述**: 获取指定商家的详细信息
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
    "logo": "https://yourdomain.com/uploads/xxxx.jpg",
    "description": "餐厅描述",
    "address": "餐厅地址",
    "phone": "联系电话",
    "category": "中式快餐",
    "business_hours": "09:00-22:00",
    "min_price": 15,
    "delivery_fee": 3,
    "rating": 4.8,
    "total_comments": 350,
    "monthly_sales": 1200,
    "food_categories": [
      {
        "id": 1,
        "name": "热销套餐"
      },
      {
        "id": 2,
        "name": "招牌小吃"
      }
    ]
  }
}
```

### 3.3 获取商家菜品列表

- **路径**: `/merchants/{merchant_id}/foods`
- **方法**: GET
- **描述**: 获取指定商家的菜品列表。按分类组织，如果某个分类下没有商品，其 `foods` 字段会是一个空数组 `[]`。如果指定了 `category_id` 而该分类下无商品，仍会返回该分类信息及空的 `foods` 数组。
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
category_id: 分类ID (可选, 如果指定，则只返回该分类下的商品)
keyword: 搜索关键词 (可选, 在商品名称中搜索)
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "categories": [
      {
        "id": 1,
        "name": "热销套餐",
        "foods": [
          {
            "id": 1,
            "name": "宫保鸡丁",
            "description": "麻辣鲜香，口感丰富",
            "price": 28.5,
            "image_url": "菜品图片URL",
            "sales": 58,
            "rating": 4.9
          }
          // ...更多该分类下的商品...
        ]
      },
      {
        "id": 2,
        "name": "招牌小吃",
        "foods": [] // 示例：此分类下没有商品
      },
      {
        "id": 3,
        "name": "新品专区", // 示例：请求时若指定 category_id=3
        "foods": []      // 且该分类下无商品，则返回此分类及空foods
      }
      // ...如果商家没有分类，categories 数组将为空 []
    ]
  }
}
```

### 3.4 最近下过单的商家

- **路径**: `/user/merchants/recent`
- **方法**: GET
- **描述**: 当前用户最近下过单的商家（仅统计 **`status > 0`** 的订单），按「对该商家的最后一单时间」倒序；仅返回营业中商家（`merchant.status === 1`）。用于首页「最近买过」。
- **请求头**: `Authorization: Bearer {token}`
- **请求参数**:

```
limit: 返回条数 (可选，默认 2，范围 1～10)
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "merchants": [
      {
        "id": 1,
        "name": "餐厅名称",
        "logo": "已补全为可访问 URL 或相对路径",
        "description": "简介截断约 80 字",
        "rating": 5.0,
        "ratingCount": 0
      }
    ]
  }
}
```

## 4. 购物车API

### 4.1 获取购物车

- **路径**: `/cart`
- **方法**: GET
- **描述**: 获取用户购物车内容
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
    "merchant": {
      "id": 1,
      "name": "餐厅名称",
      "logo": "商家logo URL",
      "min_price": 15,
      "delivery_fee": 3
    },
    "items": [
      {
        "id": 1,
        "food_id": 1,
        "food_name": "宫保鸡丁",
        "food_image": "菜品图片URL",
        "price": 28.5,
        "quantity": 2,
        "subtotal": 57
      },
      {
        "id": 2,
        "food_id": 2,
        "food_name": "酸辣土豆丝",
        "food_image": "菜品图片URL",
        "price": 12.5,
        "quantity": 1,
        "subtotal": 12.5
      }
    ],
    "total_price": 69.5,
    "total_quantity": 3
  }
}
```

### 4.2 添加商品到购物车

- **路径**: `/cart/items`
- **方法**: POST
- **描述**: 添加商品到购物车
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "merchant_id": 1,
  "food_id": 3,
  "quantity": 1
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "添加成功",
  "data": {
    "cart_item": {
      "id": 3,
      "food_id": 3,
      "food_name": "鱼香肉丝",
      "food_image": "菜品图片URL",
      "price": 26.0,
      "quantity": 1,
      "subtotal": 26.0
    },
    "total_price": 95.5,
    "total_quantity": 4
  }
}
```

### 4.3 更新购物车商品数量

- **路径**: `/cart/items/{cart_item_id}`
- **方法**: PUT
- **描述**: 更新购物车中商品的数量
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "quantity": 2
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "更新成功",
  "data": {
    "cart_item": {
      "id": 3,
      "food_id": 3,
      "food_name": "鱼香肉丝",
      "food_image": "菜品图片URL",
      "price": 26.0,
      "quantity": 2,
      "subtotal": 52.0
    },
    "total_price": 121.5,
    "total_quantity": 5
  }
}
```

### 4.4 删除购物车商品

- **路径**: `/cart/items/{cart_item_id}`
- **方法**: DELETE
- **描述**: 从购物车中删除商品
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "删除成功",
  "data": {
    "total_price": 69.5,
    "total_quantity": 3
  }
}
```

### 4.5 清空购物车

- **路径**: `/cart/clear`
- **方法**: POST
- **描述**: 清空购物车
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "清空成功",
  "data": {
    "total_price": 0,
    "total_quantity": 0
  }
}
```

## 5. 拼单管理API

### 5.1 获取附近可加入的拼单

- **路径**: `/group_orders/nearby`
- **方法**: GET
- **描述**: 获取附近可加入的拼单
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
merchant_id: 商家ID (可选，限定商家)
campus: 校区 (可选)
building: 建筑物 (可选)
page: 页码 (可选，默认1)
per_page: 每页数量 (可选，默认10)
updated_since: (可选) ISO 8601格式的时间戳 (如 `2023-01-01T12:00:00Z` 或 Unix时间戳)。只返回此时间戳之后有更新的拼单。
exclude_ids: (可选) 逗号分隔的拼单ID列表 (如 `1,5,10`)。排除这些ID的拼单。
```

- **响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "total": 5,
    "page": 1,
    "per_page": 10,
    "group_orders": [
      {
        "id": 1,
        "merchant": {
          "id": 1,
          "name": "餐厅名称",
          "logo": "https://yourdomain.com/uploads/xxxx.jpg"
        },
        "creator": {
          "id": 2,
          "nickname": "发起人昵称",
          "avatar": "头像URL"
        },
        "current_persons": 2,
        "required_persons": 4,
        "delivery_address": "东校区1号宿舍楼",
        "deadline": "2023-05-01 12:30:00",
        "status": 0,
        "status_text": "拼单中",
        "remaining_time": 1500,  // 剩余秒数
        "total_price": 120.5,    // 注意: 这是整个拼单当前所有参与者商品的总价
        "main_item": {           // <-- 新增字段
          "name": "招牌xxx套餐",
          "image_url": "url/to/main_product_image.png",
          "price": 25.50 
        }
      }
    ]
  }
}
```

### 5.1.1 轻量级拼单状态查询 (新增)

- **路径**: `/group_orders/status_updates`
- **方法**: GET
- **描述**: 获取指定拼单的状态更新，用于减少完整列表请求频率。
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
since_timestamp: (可选) 上次查询的时间戳 (ISO 8601格式，如 `2023-01-01T12:00:00Z` 或 Unix时间戳)。只返回此时间戳之后有更新的拼单状态。
ids: (可选) 逗号分隔的拼单ID列表 (如 `1,5,10`)。如果提供，则只查询这些ID的拼单状态。
```

- **成功响应 (HTTP 200 OK)**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "updated_orders": [
      {
        "id": 1,
        "current_persons": 3,
        "required_persons": 4,
        "status": 0,
        "status_text": "差1人成团",
        "remaining_time": 1200
      },
      {
        "id": 5,
        "current_persons": 4,
        "required_persons": 4,
        "status": 1,
        "status_text": "拼单成功",
        "remaining_time": 0
      }
      // ...更多更新的拼单状态...
    ]
  }
}
```

### 5.2 创建拼单

- **路径**: `/group_orders`
- **方法**: POST
- **描述**: 创建新的拼单
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "merchant_id": 1,
  "address_id": 1,
  "required_persons": 4,
  "deadline": "2023-05-01 12:30:00",
  "note": "拼单备注",
  "items": [
    {
      "food_id": 1,
      "quantity": 2
    },
    {
      "food_id": 2,
      "quantity": 1
    }
  ]
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "创建成功",
  "data": {
    "group_order_id": 1,
    "merchant": {
      "id": 1,
      "name": "餐厅名称"
    },
    "status": 0,
    "status_text": "拼单中",
    "deadline": "2023-05-01 12:30:00",
    "share_code": "GROUP123456",
    "current_persons": 1,
    "required_persons": 4
  }
}
```

### 5.3 加入拼单

- **路径**: `/group_orders/{group_order_id}/join`
- **方法**: POST
- **描述**: 加入现有拼单
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "items": [
    {
      "food_id": 3,
      "quantity": 1
    },
    {
      "food_id": 4,
      "quantity": 2
    }
  ]
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "加入成功",
  "data": {
    "group_order_id": 1,
    "status": 0,
    "status_text": "拼单中",
    "current_persons": 2,
    "required_persons": 4,
    "is_full": false
  }
}
```

### 5.4 根据分享码加入拼单

- **路径**: `/group_orders/join_by_code`
- **方法**: POST
- **描述**: 通过分享码加入拼单
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "share_code": "GROUP123456",
  "items": [
    {
      "food_id": 3,
      "quantity": 1
    }
  ]
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "加入成功",
  "data": {
    "group_order_id": 1,
    "status": 0,
    "status_text": "拼单中",
    "current_persons": 2,
    "required_persons": 4,
    "is_full": false
  }
}
```

### 5.5 获取拼单详情

- **路径**: `/group_orders/{group_order_id}`
- **方法**: GET
- **描述**: 获取拼单详情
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
    "share_code": "GROUP123456",
    "merchant": {
      "id": 1,
      "name": "餐厅名称",
      "logo": "https://yourdomain.com/uploads/xxxx.jpg"
    },
    "creator": {
      "id": 2,
      "nickname": "发起人昵称",
      "avatar": "头像URL"
    },
    "current_persons": 2,
    "required_persons": 4,
    "delivery_address": "东校区1号宿舍楼101室",
    "deadline": "2023-05-01 12:30:00",
    "status": 0,
    "status_text": "拼单中",
    "remaining_time": 1500,
    "total_price": 120.5,
    "participants": [
      {
        "user_id": 2,
        "nickname": "用户1",
        "avatar": "头像URL",
        "is_creator": true,
        "items": [
          {
            "food_id": 1,
            "food_name": "宫保鸡丁",
            "food_image": "菜品图片URL",
            "price": 28.5,
            "quantity": 2,
            "subtotal": 57
          }
        ],
        "total_price": 57
      },
      {
        "user_id": 3,
        "nickname": "用户2",
        "avatar": "头像URL",
        "is_creator": false,
        "items": [
          {
            "food_id": 3,
            "food_name": "鱼香肉丝",
            "food_image": "菜品图片URL",
            "price": 26.0,
            "quantity": 1,
            "subtotal": 26.0
          }
        ],
        "total_price": 26.0
      }
    ]
  }
}
```

### 5.6 取消拼单

- **路径**: `/group_orders/{group_order_id}/cancel`
- **方法**: POST
- **描述**: 取消拼单（仅拼单创建者可操作）
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "取消成功",
  "data": {
    "group_order_id": 1,
    "status": 3,
    "status_text": "已取消"
  }
}
```

### 5.7 退出拼单

- **路径**: `/group_orders/{group_order_id}/quit`
- **方法**: POST
- **描述**: 退出已加入的拼单（非创建者）
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "退出成功",
  "data": {
    "group_order_id": 1,
    "current_persons": 1,
    "required_persons": 4
  }
}
```

### 5.8 获取我的"拼单中"列表 (新增)

- **路径**: `/user/group_orders/pending`
- **方法**: GET
- **描述**: 获取当前登录用户发起或参与的、所有尚未成团的拼单列表。
- **请求头**:

  ```
  Authorization: Bearer {token}
  ```

- **请求参数 (分页)**:

  ```
  page: 页码 (可选，默认1)
  per_page: 每页数量 (可选，默认10)
  ```

- **成功响应 (HTTP 200 OK)**:
  响应体应包含分页信息和拼单列表。每个拼单对象应包含足够的信息以便在列表中展示，建议至少包含：
  * `id` (Number): 拼单的唯一ID。
  * `merchant` (Object): 商家信息。
    * `id` (Number): 商家ID。
    * `name` (String): 商家名称。
    * `logo` (String): 商家logo URL (可选)。
  * `creator` (Object): 拼单创建者信息。
    * `id` (Number): 创建者用户ID。
    * `nickname` (String): 创建者昵称。
    * `avatar` (String): 创建者头像URL (可选)。
  * `current_persons` (Number): 当前已参与人数。
  * `required_persons` (Number): 成团所需人数。
  * `deadline` (String ISO8601 DateTime): 拼单截止时间。
  * `status` (Number): 拼单本身的状态 (固定为0，表示进行中/未成团)。
  * `status_text` (String): 拼单状态的文本描述 (例如："差X人成团"、"拼单中")。
  * `note` (String): 拼单备注 (可选)。
  * `items` (Array of Objects): 拼单内的主要商品信息（通常是发起者的商品，或能代表该拼单的商品）。可以简化，比如只展示一个代表性商品。
    * `food_id` (Number): 商品ID。
    * `food_name` (String): 商品名称。
    * `food_image` (String): 商品图片URL。
    * `price` (Number): 商品价格。
    * `quantity` (Number): 商品数量。
  * `user_role_in_group` (String): 当前登录用户在此拼单中的角色 ('creator' 或 'participant')。
  * `created_at` (String ISO8601 DateTime): 拼单创建时间。

  ```json
  {
    "code": 200,
    "message": "获取成功",
    "data": {
      "total": 1, // 示例总数
      "page": 1,
      "per_page": 10,
      "group_orders": [
        {
          "id": 101,
          "merchant": {
            "id": 1,
            "name": "美味快餐店",
            "logo": "https://yourdomain.com/uploads/xxxx.jpg"
          },
          "creator": {
            "id": 25,
            "nickname": "拼单发起者A",
            "avatar": "https://yourdomain.com/uploads/avatar_a.jpg"
          },
          "current_persons": 2,
          "required_persons": 4,
          "deadline": "2023-12-31T18:30:00Z",
          "status": 0,
          "status_text": "差2人成团",
          "note": "尽快来拼哦！",
          "items": [
            {
              "food_id": 7,
              "food_name": "招牌鸡腿饭套餐",
              "food_image": "https://yourdomain.com/uploads/food_image.jpg",
              "price": 25.00,
              "quantity": 1
            }
          ],
          "user_role_in_group": "creator",
          "created_at": "2023-12-30T10:00:00Z"
        }
      ]
    }
  }
  ```

## 6. 订单管理API

**订单状态（`Order.status`，与用户端 Tab / 后端一致）**

| status | 含义 |
|--------|------|
| 0 | 待支付 |
| 1 | 待接单 |
| 2 | 已接单 |
| 3 | 已配送 |
| 4 | 已完成 |
| 5 | 已取消 |

### 6.1 获取订单列表

- **路径**: `/orders`
- **方法**: GET
- **描述**: 获取用户订单列表
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```
status: 订单状态 (可选)。单个整数，或逗号分隔多状态，如 1,2,3（与小程序多 Tab 筛选一致）
pending_rating: 传 1 时仅返回「已完成且未评价」的订单（此时不再按 `status` 查询参数筛选）
rated_only: 传 1 时仅返回「已完成且已评价」的订单（与 `pending_rating` 同理，优先于 `status`；二者同时为 1 时当前以后端实现为准：走待评价分支）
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
    "orders": [
      {
        "id": 1,
        "order_no": "ORDER2023050100001",
        "group_order_id": 1,
        "is_group_order": true,
        "merchant": {
          "id": 1,
          "name": "餐厅名称",
          "logo": "https://yourdomain.com/uploads/xxxx.jpg"
        },
        "status": 1,
        "status_text": "待接单",
        "total_price": 57.0,
        "items_count": 2,
        "items": [
          {
            "food_id": 1,
            "food_name": "宫保鸡丁",
            "food_image": "菜品图片URL",
            "price": 28.5,
            "quantity": 2
          }
        ],
        "is_rated": false,
        "group_order_info": {
          "id": 1,
          "status": 0,
          "required_persons": 4,
          "current_persons": 2
        },
        "created_at": "2023-05-01 12:30:00"
      }
    ]
  }
}
```

> `group_order_info` 仅在拼单订单上返回；非拼单为 `null`。列表项中 `items` 不含 `subtotal`（详情接口含）。

### 6.2 获取订单详情

- **路径**: `/orders/{order_id}`
- **方法**: GET
- **描述**: 获取订单详情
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
    "group_order_id": 1,
    "is_group_order": true,
    "merchant": {
      "id": 1,
      "name": "餐厅名称",
      "logo": "https://yourdomain.com/uploads/xxxx.jpg",
      "phone": "联系电话"
    },
    "status": 1,
    "status_text": "待接单",
    "total_price": 57.0,
    "delivery_fee": 3.0,
    "payment_method": "微信支付",
    "paid_at": "2023-05-01 12:35:00",
    "delivery_address": {
      "name": "张三",
      "phone": "13800138000",
      "gender": 1,
      "address": "东校区1号宿舍楼101室"
    },
    "items": [
      {
        "food_id": 1,
        "food_name": "宫保鸡丁",
        "food_image": "菜品图片URL",
        "price": 28.5,
        "quantity": 2,
        "subtotal": 57.0
      }
    ],
    "timeline": [
      {
        "status": "created",
        "time": "2023-05-01 12:30:00",
        "description": "订单创建"
      },
      {
        "status": "paid",
        "time": "2023-05-01 12:35:00",
        "description": "订单支付"
      }
    ],
    "remark": "不要放辣椒",
    "created_at": "2023-05-01 12:30:00"
  }
}
```

### 6.3 取消订单

- **路径**: `/orders/{order_id}/cancel`
- **方法**: POST
- **描述**: 取消订单（**仅 `status=1` 待接单** 可取消）
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "reason": "取消原因"  // 可选
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "取消成功",
  "data": {
    "order_id": 1,
    "status": 5,
    "status_text": "已取消"
  }
}
```

### 6.4 确认收货

- **路径**: `/orders/{order_id}/confirm`
- **方法**: POST
- **描述**: 确认收货（**仅 `status=3` 已配送** 可确认；确认后变为已完成）
- **请求头**:

```
Authorization: Bearer {token}
```

- **响应**:

```json
{
  "code": 200,
  "message": "确认成功",
  "data": {
    "order_id": 1,
    "status": 4,
    "status_text": "已完成"
  }
}
```

### 6.5 评价订单

- **路径**: `/orders/{order_id}/rate`
- **方法**: POST
- **描述**: 评价订单（**仅 `status=4` 已完成** 且尚未评价过）
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "rating": 5,                 // 评分：1-5
  "content": "评价内容",        // 可选
  "anonymous": false           // 是否匿名评价，可选，默认false
}
```

- **响应**:

```json
{
  "code": 200,
  "message": "评价成功",
  "data": {
    "order_id": 1,
    "rating": 5,
    "content": "评价内容",
    "anonymous": false,
    "created_at": "2023-05-01 14:30:00"
  }
}
```

### 6.6 获取订单统计

- **路径**: `/orders/count`
- **方法**: GET
- **描述**: 获取当前用户的各类订单与拼单中数量统计。
- **请求头**: `Authorization: Bearer {token}`
- **响应** `data` 字段说明：

| 字段 | 含义 |
|------|------|
| `unpaid` | `status=0` 待支付 |
| `pending_accept` | `status=1` 待接单 |
| `pending_delivery` | `status=2` 已接单 |
| `delivering` | `status=3` 已配送（待用户确认收货） |
| `undelivered` | `status` 为 1、2、3 的订单数之和（兼容汇总） |
| `delivered` | 当前固定为 `0`（预留） |
| `completed` | `status=4` 已完成 |
| `awaiting_rating` | 已完成但未写评价的数量 |
| `cancelled` | `status=5` 已取消 |
| `grouping` | 用户发起或参与的、拼单仍为「进行中」的去重数量（`GroupOrder.status=0`） |

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "unpaid": 0,
    "undelivered": 3,
    "pending_accept": 1,
    "pending_delivery": 1,
    "delivering": 1,
    "delivered": 0,
    "completed": 10,
    "awaiting_rating": 2,
    "cancelled": 1,
    "grouping": 0
  }
}
```

## 7. 支付与上传API

### 7.1 创建支付订单

- **路径**: `/payment/create`
- **方法**: POST
- **描述**: 创建订单并**模拟支付成功**：写库后直接将订单置为 **`status=1` 待接单** 并写入支付时间线；**响应中不包含** `payment_params`。另见 **7.2**：仅当存在 **`status=0` 待支付** 订单时可用于拉取（模拟）调起支付参数。
- **请求头**:

```
Authorization: Bearer {token}
```

- **请求参数**:

```json
{
  "group_order_id": 1,
  "group_order_participant_id": 12,
  "participant_id": 12,
  "merchant_id": 1,
  "address_id": 1,
  "items": [
    {
      "food_id": 1,
      "quantity": 2
    }
  ],
  "remark": "订单备注"
}
```

> **拼单支付**：需提供 `group_order_id`；同一用户多席位时可传 `group_order_participant_id` 或 `participant_id` 指定参与者记录。  
> **单独下单**：需提供 `merchant_id` 与非空 `items`。  
> 请求体中的 `payment_method` 等字段当前后端**未使用**。

- **成功响应（单独下单示例）**:

```json
{
  "code": 200,
  "message": "支付成功",
  "data": {
    "order_id": 1,
    "order_no": "ORDER2023050100001",
    "total_price": 57.0,
    "status": 1,
    "status_text": "待接单"
  }
}
```

- **拼单支付成功**：额外包含 `group_order_id`；若拼单已转换完毕可能返回提示「该拼单已自动转换为订单」及已有 `order_id` 等（见实现 `create_group_order_payment`）。

### 7.2 获取微信支付参数

- **路径**: `/payment/wx_params`
- **方法**: POST
- **描述**: 为**待支付**订单拉取小程序调起支付所需字段（当前为**模拟数据**，非真实微信下单）。
- **请求头**: `Authorization: Bearer {token}`
- **请求参数**:

```json
{
  "order_id": 1
}
```

- **约束**: 仅当订单属于当前用户且 **`status=0`** 时返回成功；否则 `400`。

- **成功响应**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "app_id": "wx123456789",
    "time_stamp": "1700000000",
    "nonce_str": "随机串",
    "package": "prepay_id=wx1700000000",
    "sign_type": "MD5",
    "pay_sign": "模拟签名"
  }
}
```

### 7.3 上传图片

- **路径**: `/upload/image`
- **方法**: POST
- **描述**: 上传图片（需登录，与用户/商家共用逻辑）。
- **请求头**: `Authorization: Bearer {token}`，`Content-Type: multipart/form-data`
- **表单字段**: `file`（必填，png/jpg/jpeg/gif）
- **成功响应**: `data` 仅含 `url`（如 `/uploads/YYYYMM/uuid_原名.jpg`），`message` 默认为「操作成功」。

## 8. 系统配置API

### 8.1 获取校区列表

- **路径**: `/config/campus`
- **方法**: GET
- **描述**: 获取系统配置的校区列表（需有效用户 Token）
- **请求头**:

```
Authorization: Bearer {token}
```

**成功响应 (HTTP 200 OK)**:

*   **响应体格式**: JSON
*   **数据结构**:
    响应体应该是一个JSON数组，数组中的每个元素代表一个校区对象。每个校区对象应包含以下字段：
    *   `id` (可选, Number/String): 校区的唯一标识符。
    *   `name` (String, 必需): 校区的名称。
    *   `buildings` (Array of Strings, 必需): 一个字符串数组，包含该校区下所有的楼栋名称或送餐点名称。如果某个校区暂时没有楼栋信息，`buildings` 可以是一个空数组。

*   **成功响应示例**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": [
    {
      "id": 1,
      "name": "紫金港校区",
      "buildings": [
        "启真湖生活区", 
        "丹阳宿舍楼A座", 
        "蓝田学园食堂",
        "月牙楼",
        "纳米楼",
        "化学实验中心",
        "图书馆"
      ]
    },
    {
      "id": 2,
      "name": "玉泉校区",
      "buildings": [
        "第一教学楼",
        "第二教学楼",
        "第三教学楼",
        "邵逸夫图书馆",
        "玉泉食堂"
      ]
    },
    {
      "id": 8,
      "name": "软件学院（宁波）",
      "buildings": []
    }
    // ... 其他校区 ...
  ]
}
```

**失败响应**:

*   服务器内部错误 (HTTP 500 Internal Server Error):
    如果后端在处理请求时发生内部错误，应返回相应的错误信息。
    ```json
    {
      "code": 500,
      "message": "获取校区配置失败，服务器内部错误"
    }
    ```

### 8.2 获取商家分类

- **路径**: `/config/merchant_categories`
- **方法**: GET
- **描述**: 从数据库中已有商家的 `category` 字段去重、排序后返回（用于首页分类导航）。**当前实现无需登录**，可不携带 `Authorization`。
- **响应** `data` 为数组，元素仅包含：

| 字段 | 说明 |
|------|------|
| `id` | 列表序号（从 1 递增），非库内主键 |
| `name` | 分类名称字符串 |

```json
{
  "code": 200,
  "message": "获取成功",
  "data": [
    { "id": 1, "name": "中式快餐" },
    { "id": 2, "name": "奶茶甜品" }
  ]
}
```

### 8.3 获取应用配置 (新增)

- **路径**: `/config/app`
- **方法**: GET
- **描述**: 获取应用全局配置信息。**需要有效 JWT**（`@token_required`），未强制校验用户角色。
- **请求头**:

```
Authorization: Bearer {token}
```

- **成功响应 (HTTP 200 OK)**:

```json
{
  "code": 200,
  "message": "获取成功",
  "data": {
    "app_name": "校园点餐外卖小程序",
    "version": "1.0.0",
    "contact_email": "support@example.com",
    "customer_service_phone": "400-123-4567",
    "api_base_url": "/api",
    "features": {
      "group_orders_enabled": true,
      "notifications_enabled": true
    },
    "payment_methods": ["wechat_pay"]
  }
}
```

- **失败响应**:
  - `401 Unauthorized`: Token无效或未提供。
  - `500 Internal Server Error`: 服务器内部错误。

## 9. 收藏夹API (新增)

### 9.1 添加商家到收藏夹

- **路径**: `/user/favorites/merchants`
- **方法**: POST
- **描述**: 将指定商家添加到当前登录用户的收藏夹。
- **请求头**: `Authorization: Bearer {token}`
- **请求参数**:
  ```json
  {
    "merchant_id": 123 
  }
  ```
- **成功响应 (HTTP 200 OK)**:
  ```json
  {
    "code": 200,
    "message": "收藏成功",
    "data": {
      "favorite_id": 1, 
      "merchant_id": 123,
      "created_at": "2023-10-27T10:00:00Z"
    }
  }
  ```
- **失败响应**:
  - `400 Bad Request`: `merchant_id` 无效或已收藏。
  - `401 Unauthorized`: 未登录。
  - `404 Not Found`: 商家不存在。

### 9.2 从收藏夹移除商家

- **路径**: `/user/favorites/merchants/{merchant_id}`
- **方法**: DELETE
- **描述**: 将指定商家从当前登录用户的收藏夹移除。
- **请求头**: `Authorization: Bearer {token}`
- **路径参数**:
  - `merchant_id` (Number): 要取消收藏的商家ID。
- **成功响应 (HTTP 200 OK)**:
  ```json
  {
    "code": 200,
    "message": "取消收藏成功"
  }
  ```
- **失败响应**:
  - `401 Unauthorized`: 未登录。
  - `404 Not Found`: 商家未被收藏或商家不存在。

### 9.3 检查商家是否已被收藏

- **路径**: `/user/favorites/merchants/{merchant_id}/status`
- **方法**: GET
- **描述**: 检查当前登录用户是否已收藏指定商家。
- **请求头**: `Authorization: Bearer {token}`
- **路径参数**:
  - `merchant_id` (Number): 要检查的商家ID。
- **成功响应 (HTTP 200 OK)**:
  ```json
  {
    "code": 200,
    "message": "查询成功",
    "data": {
      "merchant_id": 123,
      "is_favorited": true 
    }
  }
  ```
- **失败响应**:
  - `401 Unauthorized`: 未登录。
  - `404 Not Found`: 商家不存在。

### 9.4 获取用户收藏的商家列表

- **路径**: `/user/favorites/merchants`
- **方法**: GET
- **描述**: 获取当前登录用户收藏的所有商家列表。
- **请求头**: `Authorization: Bearer {token}`
- **请求参数 (分页)**:
  - `page` (Number, 可选, 默认1): 页码。
  - `per_page` (Number, 可选, 默认10): 每页数量。
- **成功响应 (HTTP 200 OK)**:
  ```json
  {
    "code": 200,
    "message": "获取成功",
    "data": {
      "total": 1, // 示例总数
      "page": 1,
      "per_page": 10,
      "merchants": [
        {
          "id": 123, 
          "name": "美味餐厅A",
          "logo": "https://yourdomain.com/uploads/logo_a.jpg",
          "description": "简介A",
          "category": "中餐",
          "rating": 4.5
        }
      ]
    }
  }
  ```
- **失败响应**:
  - `401 Unauthorized`: 未登录。

## 实施建议

1. **API优先级**：
   - 首要实现认证相关API（微信登录、Token检查）
   - 其次实现商家浏览与菜品浏览API
   - 然后实现购物车、拼单和订单管理API

2. **错误处理**：
   - 所有API都应返回统一格式的错误信息
   - 包含错误码、错误信息和详细说明

3. **安全考虑**：
   - 除文档标明公开的接口外，应携带有效 Token
   - 当前仓库中 `/payment/create` 为模拟支付成功；真实微信支付回调 URL 未在本文档对应实现
   - 关键操作应记录日志

4. **性能优化**：
   - 考虑对热门商家和菜品数据进行缓存
   - 大型列表数据应支持分页
   - 附近拼单查询应优化索引结构

5. **测试环境**：
   - 建议提供测试环境和API文档
   - 支持模拟数据，便于前端开发和测试