"""
管理台：平台级订单统计（东八区日/周/月与时间库内 UTC naive 对齐）。
"""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, case, func

from extensions import db
from models import GroupOrder, Merchant, Order, User

MAX_CUSTOM_RANGE_DAYS = 732  # 约两年，防止一次查询过重

# 「查询汇总」起止均留空：全时间过滤上下界（UTC naive，与库字段比较）
ALL_HISTORY_START_UTC = datetime.datetime(2000, 1, 1)
ALL_HISTORY_END_UTC = datetime.datetime(2100, 12, 31, 23, 59, 59)

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None


def _shanghai_tz():
    if ZoneInfo is not None:
        try:
            return ZoneInfo("Asia/Shanghai")
        except Exception:
            pass
    return datetime.timezone(datetime.timedelta(hours=8))


def period_bounds_utc(period: str) -> tuple[datetime.datetime, datetime.datetime, str]:
    """
    返回 (start_utc, end_utc, 展示用周期文案)。
    period: day | week | month — 均为「当前」日历日/周/月（东八区）。
    """
    tz = _shanghai_tz()
    now_local = datetime.datetime.now(tz)
    if period == "week":
        d = now_local.date()
        monday = d - datetime.timedelta(days=d.weekday())
        start_local = datetime.datetime.combine(monday, datetime.time.min, tzinfo=tz)
        sunday = monday + datetime.timedelta(days=6)
        end_local = datetime.datetime.combine(
            sunday, datetime.time(23, 59, 59, 999999), tzinfo=tz
        )
        label = f"{monday.isoformat()} ～ {sunday.isoformat()}（本周）"
    elif period == "month":
        d = now_local.date()
        start_local = datetime.datetime(d.year, d.month, 1, 0, 0, 0, tzinfo=tz)
        if d.month == 12:
            next_m = datetime.date(d.year + 1, 1, 1)
        else:
            next_m = datetime.date(d.year, d.month + 1, 1)
        last_day = next_m - datetime.timedelta(days=1)
        end_local = datetime.datetime.combine(
            last_day, datetime.time(23, 59, 59, 999999), tzinfo=tz
        )
        label = f"{d.year}-{d.month:02d}（本月）"
    else:
        period = "day"
        start_local = now_local.replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        end_local = now_local.replace(
            hour=23, minute=59, second=59, microsecond=999999
        )
        label = f"{now_local.date().isoformat()}（本日）"

    start_utc = start_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    end_utc = end_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return start_utc, end_utc, label


def parse_custom_range_bounds_utc(
    start_date_str: str, end_date_str: str
) -> tuple[datetime.datetime, datetime.datetime, str]:
    """
    将 YYYY-MM-DD（东八区历日）转为与 Order.created_at 比较的 UTC naive 起止。
    起止均含当日整天。
    """
    tz = _shanghai_tz()
    d0 = datetime.datetime.strptime(start_date_str.strip(), "%Y-%m-%d").date()
    d1 = datetime.datetime.strptime(end_date_str.strip(), "%Y-%m-%d").date()
    if d0 > d1:
        raise ValueError("开始日期不能晚于结束日期")
    if (d1 - d0).days + 1 > MAX_CUSTOM_RANGE_DAYS:
        raise ValueError(f"查询跨度不得超过 {MAX_CUSTOM_RANGE_DAYS} 天")
    start_local = datetime.datetime.combine(d0, datetime.time.min, tzinfo=tz)
    end_local = datetime.datetime.combine(
        d1, datetime.time(23, 59, 59, 999999), tzinfo=tz
    )
    start_utc = start_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    end_utc = end_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    label = f"{d0.isoformat()} ～ {d1.isoformat()}（自定义查询）"
    return start_utc, end_utc, label


def utc_naive_to_shanghai_date(dt: datetime.datetime) -> datetime.date:
    """库内 naive 时间按 UTC 理解，转为东八区日历日（与 period 换算一致）。"""
    aware = dt.replace(tzinfo=datetime.timezone.utc)
    return aware.astimezone(_shanghai_tz()).date()


def utc_bounds_to_shanghai_date_strings(
    start_utc: datetime.datetime, end_utc: datetime.datetime
) -> tuple[str, str]:
    """用于管理台日期控件展示当前查询范围对应的东八区起止日期。"""
    return (
        utc_naive_to_shanghai_date(start_utc).isoformat(),
        utc_naive_to_shanghai_date(end_utc).isoformat(),
    )


# CASE 顺序：先「拼单招募中」的订单，再按订单状态；互不重叠
_BUCKET_CASE = case(
    (
        and_(Order.group_order_id.isnot(None), GroupOrder.status == 0),
        "pin_open",
    ),
    (Order.status == 0, "unpaid"),
    (Order.status == 1, "pending_accept"),
    (Order.status == 2, "accepted"),
    (Order.status == 3, "delivering"),
    (Order.status == 4, "done"),
    (Order.status == 5, "cancelled"),
    else_="other",
)

_BUCKET_LABELS: list[tuple[str, str]] = [
    ("pin_open", "拼单中（拼团招募中）"),
    ("unpaid", "待支付"),
    ("pending_accept", "待接单"),
    ("accepted", "已接单"),
    ("delivering", "已配送"),
    ("done", "已送达（确认收货）"),
    ("cancelled", "已取消"),
    ("other", "其它"),
]


def platform_entity_counts() -> dict[str, int]:
    return {
        "merchants": int(Merchant.query.count()),
        "users": int(User.query.count()),
    }


def order_distinct_entities_in_period(
    start_utc: datetime.datetime, end_utc: datetime.datetime
) -> dict[str, int]:
    """时间范围内至少有一笔订单的去重商家数、去重学生数。"""
    m = (
        db.session.query(func.count(func.distinct(Order.merchant_id)))
        .filter(Order.created_at >= start_utc, Order.created_at <= end_utc)
        .scalar()
    )
    u = (
        db.session.query(func.count(func.distinct(Order.user_id)))
        .filter(Order.created_at >= start_utc, Order.created_at <= end_utc)
        .scalar()
    )
    return {
        "merchants_with_orders": int(m or 0),
        "users_with_orders": int(u or 0),
    }


def orders_breakdown_in_period(
    start_utc: datetime.datetime, end_utc: datetime.datetime
) -> dict[str, Any]:
    q = (
        db.session.query(
            _BUCKET_CASE.label("bucket"),
            func.count(Order.id).label("cnt"),
            func.coalesce(func.sum(Order.total_price), 0.0).label("amt"),
        )
        .outerjoin(GroupOrder, Order.group_order_id == GroupOrder.id)
        .filter(Order.created_at >= start_utc, Order.created_at <= end_utc)
        .group_by(_BUCKET_CASE)
    )
    by_bucket = {row.bucket: (int(row.cnt), float(row.amt)) for row in q.all()}
    rows: list[dict[str, Any]] = []
    total_cnt = 0
    total_amt = 0.0
    for key, title in _BUCKET_LABELS:
        cnt, amt = by_bucket.get(key, (0, 0.0))
        total_cnt += cnt
        total_amt += amt
        rows.append({"key": key, "title": title, "count": cnt, "amount": amt})
    return {
        "rows": rows,
        "total_orders": total_cnt,
        "total_amount": total_amt,
    }
