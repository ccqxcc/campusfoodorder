# 商家统计数据API路由

from flask import Blueprint, request, g, jsonify

import datetime
from sqlalchemy import desc, func, or_

from auth import api_response, merchant_required, token_required
from extensions import db
from models import FoodItem, GroupOrder, Order, OrderItem
from order_visibility import apply_merchant_visible_orders_filter

bp = Blueprint("merchant_statistics", __name__)

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    ZoneInfo = None


def _business_today_utc_bounds():
    """
    Order.created_at 在库中为 UTC 的 naive datetime。
    「今日」按东八区自然日换算为 UTC 起止，再与 created_at 比较，避免本地服务器时区与 UTC 混用导致今日订单数为 0。
    """
    if ZoneInfo is not None:
        try:
            tz = ZoneInfo('Asia/Shanghai')
        except Exception:
            tz = datetime.timezone(datetime.timedelta(hours=8))
    else:
        tz = datetime.timezone(datetime.timedelta(hours=8))
    now_local = datetime.datetime.now(tz)
    start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    end_local = now_local.replace(hour=23, minute=59, second=59, microsecond=999999)
    start_utc = start_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    end_utc = end_local.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return start_utc, end_utc


def _sales_statistics_date_bounds(
    period: str, start_date_str, end_date_str
) -> tuple[datetime.date, datetime.date] | tuple[None, None]:
    """
    返回 (start_date, end_date) 日历日；period=all 且无起止时返回 (None,None) 表示用宽时间窗。
    """
    today = datetime.datetime.now().date()
    period = (period or "day").lower()

    if period == "all":
        if start_date_str and end_date_str:
            try:
                sd = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date()
                ed = datetime.datetime.strptime(end_date_str, "%Y-%m-%d").date()
                if sd > ed:
                    return None, None
                return sd, ed
            except ValueError:
                return None, None
        return None, None

    if start_date_str:
        try:
            start_date = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date()
        except ValueError:
            return None, None
    else:
        if period == "day":
            start_date = today - datetime.timedelta(days=6)
        elif period == "week":
            start_date = today - datetime.timedelta(weeks=4)
        elif period == "month":
            start_date = today.replace(day=1) - datetime.timedelta(days=1)
            start_date = start_date.replace(day=1)
            start_date = start_date - datetime.timedelta(days=1)
            start_date = start_date.replace(day=1)
        else:
            start_date = today.replace(month=1, day=1)

    if end_date_str:
        try:
            end_date = datetime.datetime.strptime(end_date_str, "%Y-%m-%d").date()
        except ValueError:
            return None, None
    else:
        end_date = today

    return start_date, end_date


def _sales_datetime_window(period: str, start_date_str, end_date_str):
    """销售/热销统计用的时间窗 [start_dt, end_dt]（naive datetime）。"""
    period = (period or "day").lower()
    bounds = _sales_statistics_date_bounds(period, start_date_str, end_date_str)
    if period == "all" and bounds[0] is None:
        return (
            datetime.datetime(2000, 1, 1, 0, 0, 0),
            datetime.datetime(2100, 12, 31, 23, 59, 59),
        )
    if bounds[0] is None or bounds[1] is None:
        today = datetime.datetime.now().date()
        return (
            datetime.datetime.combine(today, datetime.time.min),
            datetime.datetime.combine(today, datetime.time.max),
        )
    sd, ed = bounds
    return (
        datetime.datetime.combine(sd, datetime.time.min),
        datetime.datetime.combine(ed, datetime.time.max),
    )


def _validate_optional_range_strings(period: str, start_date_str, end_date_str):
    if period != "all":
        return None
    if bool(start_date_str) != bool(end_date_str):
        return "全部统计时若填写日期，须同时提供开始与结束（YYYY-MM-DD）"
    if not start_date_str:
        return None
    try:
        sd = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date()
        ed = datetime.datetime.strptime(end_date_str, "%Y-%m-%d").date()
        if sd > ed:
            return "开始日期不能晚于结束日期"
    except ValueError:
        return "日期格式错误，应为 YYYY-MM-DD"
    return None


# 获取销售统计
@bp.route('/api/merchant/statistics/sales', methods=['GET'])
@token_required
@merchant_required
def get_sales_statistics():
    merchant = g.current_user
    
    period = (request.args.get('period') or 'day').lower()
    start_date_str = (request.args.get('start_date') or '').strip()
    end_date_str = (request.args.get('end_date') or '').strip()

    if period not in ("all", "day", "week", "month", "year"):
        period = "day"

    err = _validate_optional_range_strings(period, start_date_str, end_date_str)
    if err:
        return api_response(400, err)

    if period != "all":
        if start_date_str:
            try:
                datetime.datetime.strptime(start_date_str, "%Y-%m-%d")
            except ValueError:
                return api_response(400, '开始日期格式错误，应为YYYY-MM-DD')
        if end_date_str:
            try:
                datetime.datetime.strptime(end_date_str, "%Y-%m-%d")
            except ValueError:
                return api_response(400, '结束日期格式错误，应为YYYY-MM-DD')

    start_datetime, end_datetime = _sales_datetime_window(
        period, start_date_str, end_date_str
    )

    bd = _sales_statistics_date_bounds(period, start_date_str, end_date_str)
    if bd[0] is not None and bd[1] is not None:
        start_date, end_date = bd[0], bd[1]
    else:
        start_date = start_datetime.date()
        end_date = end_datetime.date()

    # 订单状态见 models/order.py status_text：
    # 0 待支付 1 待接单 2 已接单 3 已配送 4 已完成(已确认收货) 5 已取消
    #
    # 销售概览口径（统计周期内，按订单 created_at）：
    # - 销售额：商家已接单后的经营额，含 已接单/已配送/已完成，不含待接单与已取消
    # - 应收款：已配送(3)
    # - 已收款：已完成(4)，即已确认收货
    sales_pipeline_orders = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status.in_([2, 3, 4]),
            Order.created_at.between(start_datetime, end_datetime),
        )
    ).all()

    total_sales = sum(float(order.total_price or 0) for order in sales_pipeline_orders)
    total_orders = len(sales_pipeline_orders)
    group_order_count = sum(
        1 for o in sales_pipeline_orders if o.group_order_id is not None
    )
    average_order_value = (
        round(total_sales / total_orders, 2) if total_orders else 0.0
    )

    receivable_rows = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status == 3,
            Order.created_at.between(start_datetime, end_datetime),
        )
    ).all()
    receivable_amount = sum(float(o.total_price or 0) for o in receivable_rows)

    received_rows = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status == 4,
            Order.created_at.between(start_datetime, end_datetime),
        )
    ).all()
    received_amount = sum(float(o.total_price or 0) for o in received_rows)

    if period == "all":
        items = [
            {
                "date": "全部",
                "sales": float(total_sales),
                "orders": total_orders,
            }
        ]
    else:
        items = []
        current_date = start_date
        while current_date <= end_date:
            if period == "day":
                period_start = datetime.datetime.combine(
                    current_date, datetime.time.min
                )
                period_end = datetime.datetime.combine(
                    current_date, datetime.time.max
                )
                date_str = current_date.strftime("%Y-%m-%d")
                next_date = current_date + datetime.timedelta(days=1)
            elif period == "week":
                weekday = current_date.weekday()
                period_start = datetime.datetime.combine(
                    current_date - datetime.timedelta(days=weekday),
                    datetime.time.min,
                )
                period_end = datetime.datetime.combine(
                    period_start.date() + datetime.timedelta(days=6),
                    datetime.time.max,
                )
                date_str = f"{period_start.strftime('%Y-%m-%d')} ~ {period_end.strftime('%Y-%m-%d')}"
                next_date = current_date + datetime.timedelta(days=7)
            elif period == "month":
                period_start = datetime.datetime.combine(
                    current_date.replace(day=1), datetime.time.min
                )
                if current_date.month == 12:
                    next_month = current_date.replace(
                        year=current_date.year + 1, month=1, day=1
                    )
                else:
                    next_month = current_date.replace(
                        month=current_date.month + 1, day=1
                    )
                period_end = datetime.datetime.combine(
                    next_month - datetime.timedelta(days=1), datetime.time.max
                )
                date_str = current_date.strftime("%Y-%m")
                next_date = next_month
            else:
                period_start = datetime.datetime.combine(
                    current_date.replace(month=1, day=1), datetime.time.min
                )
                period_end = datetime.datetime.combine(
                    current_date.replace(month=12, day=31), datetime.time.max
                )
                date_str = current_date.strftime("%Y")
                next_date = current_date.replace(
                    year=current_date.year + 1, month=1, day=1
                )

            period_orders = [
                order
                for order in sales_pipeline_orders
                if period_start <= order.created_at <= period_end
            ]
            period_sales = sum(order.total_price for order in period_orders)
            period_order_count = len(period_orders)

            items.append(
                {
                    "date": date_str,
                    "sales": period_sales,
                    "orders": period_order_count,
                }
            )

            current_date = next_date
            if period == "year" and current_date.year > end_date.year:
                break

    return api_response(
        message="获取成功",
        data={
            "total_sales": float(total_sales),
            "total_orders": total_orders,
            "group_order_count": group_order_count,
            "average_order_value": average_order_value,
            "received_amount": float(received_amount),
            "receivable_amount": float(receivable_amount),
            "period": period,
            "items": items,
        },
    )

def _hot_items_agg_base(merchant_id, start_datetime, end_datetime):
    return (
        db.session.query(
            OrderItem.food_id,
            func.sum(OrderItem.quantity).label("sales_count"),
            func.sum(OrderItem.price * OrderItem.quantity).label("sales_amount"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .outerjoin(GroupOrder, Order.group_order_id == GroupOrder.id)
        .filter(
            Order.merchant_id == merchant_id,
            Order.status == 4,
            Order.created_at.between(start_datetime, end_datetime),
            or_(Order.group_order_id.is_(None), GroupOrder.status == 2),
        )
        .group_by(OrderItem.food_id)
    )


def _hot_rows_to_list(rows):
    out = []
    for row in rows:
        food = FoodItem.query.get(row.food_id)
        if not food:
            continue
        out.append(
            {
                "food_id": food.id,
                "food_name": food.name,
                "food_image": food.image_url,
                "sales_count": int(row.sales_count or 0),
                "sales_amount": float(row.sales_amount or 0),
            }
        )
    return out


# 获取热销菜品
@bp.route('/api/merchant/statistics/hot_items', methods=['GET'])
@token_required
@merchant_required
def get_hot_items():
    merchant = g.current_user

    period = (request.args.get("period") or "day").lower()
    start_date_str = (request.args.get("start_date") or "").strip()
    end_date_str = (request.args.get("end_date") or "").strip()
    limit = request.args.get("limit", 3, type=int) or 3
    limit = max(1, min(limit, 50))

    if period not in ("all", "day", "week", "month", "year"):
        period = "day"

    err = _validate_optional_range_strings(period, start_date_str, end_date_str)
    if err:
        return api_response(400, err)

    if period != "all":
        if start_date_str:
            try:
                datetime.datetime.strptime(start_date_str, "%Y-%m-%d")
            except ValueError:
                return api_response(400, "开始日期格式错误，应为YYYY-MM-DD")
        if end_date_str:
            try:
                datetime.datetime.strptime(end_date_str, "%Y-%m-%d")
            except ValueError:
                return api_response(400, "结束日期格式错误，应为YYYY-MM-DD")

    start_datetime, end_datetime = _sales_datetime_window(
        period, start_date_str, end_date_str
    )

    base = _hot_items_agg_base(merchant.id, start_datetime, end_datetime)
    rows_by_amount = base.order_by(desc("sales_amount")).limit(limit).all()
    rows_by_quantity = (
        _hot_items_agg_base(merchant.id, start_datetime, end_datetime)
        .order_by(desc("sales_count"))
        .limit(limit)
        .all()
    )

    top_by_amount = _hot_rows_to_list(rows_by_amount)
    top_by_quantity = _hot_rows_to_list(rows_by_quantity)

    return api_response(
        message="获取成功",
        data={
            "period": period,
            "start_date": start_date_str or None,
            "end_date": end_date_str or None,
            "top_by_amount": top_by_amount,
            "top_by_quantity": top_by_quantity,
            # 兼容旧版：与原先一致，按销量排序
            "items": top_by_quantity,
        },
    )


# 获取今日概览数据
@bp.route('/api/merchant/overview/today', methods=['GET'])
@token_required
@merchant_required
def get_today_overview():
    merchant = g.current_user
    today_start, today_end = _business_today_utc_bounds()

    eff_ts = func.coalesce(Order.paid_at, Order.created_at)

    # 今日订单总数 (所有状态)；与商家列表一致按「支付/入队时间」计入今日
    total_orders_today = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            eff_ts.between(today_start, today_end),
        )
    ).count()

    # 订单状态以 app.py 的 Order.status_text 为准：
    # 0:待支付 1:待接单 2:已接单 3:已配送 4:已完成 5:已取消
    #
    # 今日销售总额（商家经营口径）：
    # 已接单(2) + 已配送(3) + 已完成(4)
    _sales_rows = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status.in_([2, 3, 4]),
            eff_ts.between(today_start, today_end),
        )
    ).all()
    total_sales_today = sum(row.total_price for row in _sales_rows)

    # 待付款订单数 (status=0) - 商家不可干预，但为了概览展示单独统计
    unpaid_orders_count = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status == 0,
        )
    ).count()

    # 待接单订单数 (status=1) - 商家可操作的“待处理”
    pending_orders_count = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status == 1,
        )
    ).count()

    # 与商家端订单管理 Tab「已配送」一致：仅统计 status=3（已接单 status=2 在 Tab「已接单」）
    delivering_orders_count = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status == 3,
        )
    ).count()

    return api_response(message='获取成功', data={
        'total_orders_today': total_orders_today,
        'total_sales_today': float(total_sales_today),
        'unpaid_orders_count': unpaid_orders_count,
        'pending_orders_count': pending_orders_count,
        'delivering_orders_count': delivering_orders_count
    })