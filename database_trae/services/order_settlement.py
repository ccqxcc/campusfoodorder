"""
用户确认收货时的订单分账：菜价合计为基数计平台佣金（可配置比例），净额记入商家 balance。
"""
from __future__ import annotations

import datetime

from extensions import db
from models import Merchant, Order, OrderSettlement, OrderTimeline


def _resolve_historical_settlement_timestamp(order: Order) -> datetime.datetime:
    """补账时用：优先取「确认收货」时间线，否则订单创建时间。"""
    row = (
        OrderTimeline.query.filter_by(order_id=order.id, status="completed")
        .order_by(OrderTimeline.time.desc(), OrderTimeline.id.desc())
        .first()
    )
    if row and row.time:
        return row.time
    if order.created_at:
        return order.created_at
    return datetime.datetime.utcnow()


def _materialize_settlement_row(
    order: Order,
    *,
    created_at: datetime.datetime | None = None,
) -> OrderSettlement:
    """
    新建一条 order_settlement 并增加商家 balance；调用方需保证尚无同 order_id 记录。
    """
    from services.app_settings import get_setting

    food = order_food_subtotal(order)
    rate = float(get_setting("platform_commission_rate_percent"))
    commission = round(food * (rate / 100.0), 2)
    payable = round(food - commission, 2)

    ts = created_at if created_at is not None else datetime.datetime.utcnow()
    rec = OrderSettlement(
        order_id=order.id,
        merchant_id=order.merchant_id,
        food_subtotal=food,
        delivery_fee=float(order.delivery_fee or 0),
        order_total=float(order.total_price or 0),
        commission_rate_percent=rate,
        commission_amount=commission,
        merchant_payable=payable,
        created_at=ts,
    )
    db.session.add(rec)

    m = db.session.get(Merchant, order.merchant_id)
    if m is not None:
        m.balance = float(m.balance or 0) + payable

    return rec


def order_food_subtotal(order: Order) -> float:
    """订单菜价合计（行小计之和）；若无行项则回退 total_price - delivery_fee。"""
    items = list(order.items) if order.items is not None else []
    if items:
        return round(
            sum(float(it.price) * int(it.quantity) for it in items),
            2,
        )
    gross = float(order.total_price or 0) - float(order.delivery_fee or 0)
    return round(max(0.0, gross), 2)


def apply_settlement_on_confirm_receive(order: Order) -> OrderSettlement | None:
    """
    幂等：若已有 order_settlement 则不再扣佣与加余额，返回已有记录。
    须在订单仍为「可确认收货」的业务流程内调用，且与 status=4 同一事务提交。
    """
    existing = OrderSettlement.query.filter_by(order_id=order.id).first()
    if existing is not None:
        return existing

    return _materialize_settlement_row(order)


def backfill_missing_settlements_for_completed_orders(
    *, commit: bool = True, notify_console_flag: bool = False
) -> int:
    """
    为 status=4（已完成）但尚无 order_settlement 的订单补记分账并累计 balance。
    用于上线分账功能前的历史单；幂等，不会重复入账。
    佣金比例按当前全局配置计算。
    """
    have_subq = db.session.query(OrderSettlement.order_id).distinct()
    settled_ids = {int(r[0]) for r in have_subq.all()}
    n = 0
    for order in Order.query.filter(Order.status == 4).order_by(Order.id).all():
        if order.id in settled_ids:
            continue
        st = _materialize_settlement_row(
            order,
            created_at=_resolve_historical_settlement_timestamp(order),
        )
        settled_ids.add(order.id)
        n += 1
        if notify_console_flag:
            notify_console_settlement_updated(st)
    if commit:
        db.session.commit()
    return n


def settlement_dict_for_console(st: OrderSettlement) -> dict:
    """推送管理台 / 日志用的分账摘要（键名与账务页字段一致）。"""
    mname = ""
    if getattr(st, "merchant", None) is not None:
        mname = st.merchant.name or ""
    else:
        mer = db.session.get(Merchant, st.merchant_id)
        if mer is not None:
            mname = mer.name or ""
    return {
        "settlement_id": st.id,
        "order_id": st.order_id,
        "merchant_id": st.merchant_id,
        "merchant_name": mname,
        "merchant_price": float(st.food_subtotal),
        "student_paid": float(st.order_total),
        "delivery_share": float(st.delivery_fee or 0),
        "merchant_net": float(st.merchant_payable),
        "platform_commission": float(st.commission_amount),
        "commission_rate_percent": float(st.commission_rate_percent),
    }


def notify_console_settlement_updated(st: OrderSettlement | None) -> None:
    if st is None:
        return
    try:
        from realtime import notify_console

        notify_console(
            "order_settlement_updated",
            settlement_dict_for_console(st),
        )
    except Exception:
        pass
