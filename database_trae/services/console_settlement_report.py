"""管理台：订单分账明细与周期汇总（按 OrderSettlement.created_at）"""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import func

from extensions import db
from models import Merchant, OrderSettlement


def settlements_detail_in_period(
    start_utc: datetime.datetime, end_utc: datetime.datetime
) -> list[dict[str, Any]]:
    """本周期内确认收货产生的分账行（新在前）。"""
    q = (
        db.session.query(OrderSettlement, Merchant.name)
        .join(Merchant, OrderSettlement.merchant_id == Merchant.id)
        .filter(
            OrderSettlement.created_at >= start_utc,
            OrderSettlement.created_at <= end_utc,
        )
        .order_by(OrderSettlement.created_at.desc())
    )
    rows = []
    for st, merchant_name in q.all():
        rows.append(
            {
                "id": st.id,
                "order_id": st.order_id,
                "merchant_id": st.merchant_id,
                "merchant_name": merchant_name or "",
                "merchant_price": float(st.food_subtotal),
                "student_paid": float(st.order_total),
                "delivery_share": float(st.delivery_fee or 0),
                "merchant_net": float(st.merchant_payable),
                "platform_commission": float(st.commission_amount),
                "commission_rate_percent": float(st.commission_rate_percent),
                "created_at": st.created_at,
            }
        )
    return rows


def settlements_totals_in_period(
    start_utc: datetime.datetime, end_utc: datetime.datetime
) -> dict[str, Any]:
    r = (
        db.session.query(
            func.count(OrderSettlement.id),
            func.coalesce(func.sum(OrderSettlement.food_subtotal), 0.0),
            func.coalesce(func.sum(OrderSettlement.order_total), 0.0),
            func.coalesce(func.sum(OrderSettlement.delivery_fee), 0.0),
            func.coalesce(func.sum(OrderSettlement.commission_amount), 0.0),
            func.coalesce(func.sum(OrderSettlement.merchant_payable), 0.0),
        )
        .filter(
            OrderSettlement.created_at >= start_utc,
            OrderSettlement.created_at <= end_utc,
        )
        .one()
    )
    return {
        "count": int(r[0] or 0),
        "sum_merchant_price": float(r[1] or 0),
        "sum_student_paid": float(r[2] or 0),
        "sum_delivery": float(r[3] or 0),
        "sum_commission": float(r[4] or 0),
        "sum_merchant_net": float(r[5] or 0),
    }
