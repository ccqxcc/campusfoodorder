"""
拼单子订单对商家的可见性：仅在 GroupOrder.status==2（全员已付并完成 convert）后
出现在商家列表/统计中，避免「人满但未付完」即被接单。
"""
from sqlalchemy import or_

from models import GroupOrder, Order


def apply_merchant_visible_orders_filter(query):
    """在已有 Order 查询上追加 outerjoin + filter（可多次 filter_by 后再调用）。"""
    return query.outerjoin(GroupOrder, Order.group_order_id == GroupOrder.id).filter(
        or_(
            Order.group_order_id.is_(None),
            GroupOrder.status == 2,
        )
    )


def is_order_visible_to_merchant(order):
    if not order.group_order_id:
        return True
    go = GroupOrder.query.get(order.group_order_id)
    return bool(go and go.status == 2)
