# 拼单超时：未满员或已满员但未全员付款 → 失败、关单、退款（模拟）、通知用户
from __future__ import annotations

import datetime

from extensions import db
from models import (
    GroupOrder,
    GroupOrderParticipant,
    Order,
    OrderTimeline,
)
from realtime import notify_merchant, notify_user


def get_group_order_timeout_hours() -> float:
    """统一读 services.app_settings（库 + catalog 默认）；无应用上下文时退回 catalog。"""
    try:
        from services.app_settings import get_setting

        return float(get_setting("group_order_timeout_hours"))
    except Exception:
        from settings_catalog import SETTINGS_CATALOG

        return float(SETTINGS_CATALOG["group_order_timeout_hours"]["default"])


def group_order_effective_expiry_at(
    group_order: GroupOrder, timeout_hours: float | None = None
) -> datetime.datetime:
    """
    有效截止时间：min(用户开团截止时间, 发起时间 + 系统配置的最大拼单时长)。
    """
    if timeout_hours is None:
        timeout_hours = get_group_order_timeout_hours()
    if group_order.created_at is None:
        cap = datetime.datetime.now()
    else:
        cap = group_order.created_at + datetime.timedelta(hours=float(timeout_hours))
    return min(group_order.deadline, cap)


def _cancel_group_after_timeout(group_order: GroupOrder) -> None:
    gid = group_order.id
    merchant_id = group_order.merchant_id

    participant_rows = (
        GroupOrderParticipant.query.filter_by(group_order_id=gid)
        .order_by(GroupOrderParticipant.id)
        .all()
    )
    user_ids: set[int] = {int(group_order.creator_id)}
    for p in participant_rows:
        user_ids.add(int(p.user_id))

    orders = Order.query.filter_by(group_order_id=gid).all()
    notify_merchant_update = False

    for o in orders:
        if o.status == 5:
            continue
        prev = int(o.status)
        o.group_order_participant_id = None
        o.status = 5
        db.session.add(
            OrderTimeline(
                order_id=o.id,
                status='cancelled',
                description='拼单超时未成团：订单已取消（系统模拟退款，生产需对接微信退款）',
            )
        )
        notify_user(
            int(o.user_id),
            'order_status_changed',
            {
                'order_id': o.id,
                'status': 5,
                'status_text': '已取消',
                'reason': 'group_timeout',
                'group_order_id': gid,
            },
        )
        if 1 <= prev <= 3:
            notify_merchant_update = True

    for p in participant_rows:
        for it in list(p.items):
            db.session.delete(it)
        db.session.delete(p)

    group_order.status = 3
    db.session.commit()

    for uid in user_ids:
        notify_user(
            uid,
            'group_order_expired',
            {
                'group_order_id': gid,
                'message': '拼单因超时未成团，已自动取消；已支付款项将在系统中按退款处理（当前为模拟环境）',
            },
        )

    if notify_merchant_update:
        try:
            notify_merchant(
                merchant_id,
                'order_stats_changed',
                {'reason': 'group_timeout_cancel', 'group_order_id': gid},
            )
        except Exception as ex:
            print(f'[group_timeout] notify_merchant failed: {ex}')


def expire_stale_group_orders() -> int:
    """
    扫描 status 0/1：超过有效截止且未成功 finalize → 关单。
    已满员且全员已付则尝试 finalize。
    返回本轮关闭的拼单数量。
    """
    # 延后 import，避免与 routes.user_group_order 循环依赖
    from routes.user_group_order import (
        all_participants_have_paid,
        try_finalize_group_order_when_ready,
    )

    hours = get_group_order_timeout_hours()
    # 与 join/create 中 deadline 比较一致，使用本地 naive 时间
    now = datetime.datetime.now()
    n_done = 0
    candidates = GroupOrder.query.filter(GroupOrder.status.in_([0, 1])).all()

    for go in candidates:
        try:
            eff = group_order_effective_expiry_at(go, hours)
            if now <= eff:
                continue

            pc = GroupOrderParticipant.query.filter_by(group_order_id=go.id).count()
            full = pc >= go.required_persons
            if full and all_participants_have_paid(go):
                try_finalize_group_order_when_ready(go.id)
                go_fresh = GroupOrder.query.get(go.id)
                if go_fresh and go_fresh.status == 2:
                    continue

            _cancel_group_after_timeout(go)
            n_done += 1
        except Exception as ex:
            db.session.rollback()
            print(f'[expire_stale_group_orders] group_order_id={go.id} failed: {ex}')

    return n_done
