"""
SQLAlchemy 模型（按领域拆分模块）。

导入本包即可注册所有模型到 metadata（须在 db.init_app 之后、create_all 之前）。
"""
from .campus import Building, Campus
from .cart import CartItem
from .favorite import UserFavoriteMerchant
from .group_order import GroupOrder, GroupOrderItem, GroupOrderParticipant
from .merchant import FoodCategory, FoodItem, Merchant
from .order import Order, OrderItem, OrderRating, OrderTimeline
from .order_settlement import OrderSettlement
from .system_setting import SystemSetting
from .user import Address, User

__all__ = [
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
