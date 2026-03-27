"""
全局业务配置键定义（单一事实来源，供库表 seed、校验、API 与后续 Web 管理台复用）。

说明：密钥类（SECRET_KEY、数据库连接、INTERNAL_CONFIG_KEY）仍仅用环境变量，不入库。
"""

# 每项：default 为字符串存储基准；type 为解析类型；可选 min/max/description
SETTINGS_CATALOG = {
    "app_name": {
        "default": "校园点餐外卖小程序",
        "type": "string",
        "max_len": 128,
        "description": "应用展示名称",
    },
    "app_version": {
        "default": "1.0.0",
        "type": "string",
        "max_len": 32,
        "description": "应用版本号（展示用）",
    },
    "contact_email": {
        "default": "support@example.com",
        "type": "string",
        "max_len": 128,
        "description": "联系邮箱",
    },
    "customer_service_phone": {
        "default": "400-123-4567",
        "type": "string",
        "max_len": 32,
        "description": "客服电话",
    },
    "api_base_url": {
        "default": "/api",
        "type": "string",
        "max_len": 256,
        "description": "API 相对根路径（前端拼接用）",
    },
    "features_json": {
        "default": '{"group_orders_enabled":true,"notifications_enabled":true}',
        "type": "json",
        "description": "功能开关 JSON，如 group_orders_enabled / notifications_enabled",
    },
    "payment_methods_json": {
        "default": '["wechat_pay"]',
        "type": "json",
        "description": "支付方式列表 JSON 数组",
    },
    "group_order_timeout_hours": {
        "default": "24",
        "type": "float",
        "min": 0.25,
        "max": 8760,
        "description": "拼单从发起起算的有效最长小时数（与开团 deadline 取早者）",
    },
    "group_expire_check_interval_sec": {
        "default": "120",
        "type": "int",
        "min": 10,
        "max": 86400,
        "description": "后端扫描拼单超时的最小间隔（秒）",
    },
    "platform_commission_rate_percent": {
        "default": "1",
        "type": "float",
        "min": 0,
        "max": 50,
        "description": "平台佣金占订单「菜价合计」（不含配送费）的百分比；确认收货入账时从应付商家金额中扣除",
    },
}


def catalog_keys():
    return list(SETTINGS_CATALOG.keys())
