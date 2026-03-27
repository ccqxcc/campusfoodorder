"""
校园外卖拼单平台 - 应用实例（薄封装）

模型与路由已拆至 `models/`、`routes/` + `app_factory.create_app`。
保留 `from app import app, db, User, ...` 以兼容脚本与工具。
"""

from app_factory import create_app
from extensions import db

app = create_app()

from auth import (  # noqa: E402
    api_response,
    merchant_required,
    token_required,
    user_required,
)
from models import (  # noqa: E402
    Address,
    Building,
    Campus,
    CartItem,
    FoodCategory,
    FoodItem,
    GroupOrder,
    GroupOrderItem,
    GroupOrderParticipant,
    Merchant,
    Order,
    OrderItem,
    OrderRating,
    OrderSettlement,
    OrderTimeline,
    SystemSetting,
    User,
    UserFavoriteMerchant,
)

__all__ = [
    "app",
    "db",
    "api_response",
    "token_required",
    "user_required",
    "merchant_required",
    "User",
    "Address",
    "Campus",
    "Building",
    "Merchant",
    "FoodCategory",
    "FoodItem",
    "CartItem",
    "GroupOrder",
    "GroupOrderParticipant",
    "GroupOrderItem",
    "Order",
    "OrderItem",
    "OrderTimeline",
    "OrderRating",
    "OrderSettlement",
    "SystemSetting",
    "UserFavoriteMerchant",
]
