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

# 获取销售统计
@bp.route('/api/merchant/statistics/sales', methods=['GET'])
@token_required
@merchant_required
def get_sales_statistics():
    merchant = g.current_user
    
    # 获取查询参数
    period = request.args.get('period', 'day')  # day, week, month, year
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    
    # 处理日期范围
    today = datetime.datetime.now().date()
    if start_date_str:
        try:
            start_date = datetime.datetime.strptime(start_date_str, '%Y-%m-%d').date()
        except ValueError:
            return api_response(400, '开始日期格式错误，应为YYYY-MM-DD')
    else:
        # 默认日期范围
        if period == 'day':
            start_date = today - datetime.timedelta(days=6)  # 最近7天
        elif period == 'week':
            start_date = today - datetime.timedelta(weeks=4)  # 最近4周
        elif period == 'month':
            start_date = today.replace(day=1) - datetime.timedelta(days=1)
            start_date = start_date.replace(day=1)  # 最近2个月
            start_date = start_date - datetime.timedelta(days=1)
            start_date = start_date.replace(day=1)
        else:  # year
            start_date = today.replace(month=1, day=1)  # 今年
    
    if end_date_str:
        try:
            end_date = datetime.datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            return api_response(400, '结束日期格式错误，应为YYYY-MM-DD')
    else:
        end_date = today
    
    # 转换为datetime
    start_datetime = datetime.datetime.combine(start_date, datetime.time.min)
    end_datetime = datetime.datetime.combine(end_date, datetime.time.max)
    
    # 订单状态以 app.py 的 Order.status_text 为准：
    # 0:待支付 1:待接单 2:已接单 3:已配送 4:已完成 5:已取消
    #
    # 销售统计口径：只统计已完成订单 (status=4)
    completed_orders = apply_merchant_visible_orders_filter(
        Order.query.filter(
            Order.merchant_id == merchant.id,
            Order.status == 4,
            Order.created_at.between(start_datetime, end_datetime),
        )
    ).all()
    
    # 计算总销售额和总订单数
    total_sales = sum(order.total_price for order in completed_orders)
    total_orders = len(completed_orders)
    
    # 按周期分组统计
    items = []
    current_date = start_date
    while current_date <= end_date:
        if period == 'day':
            # 当天的开始和结束时间
            period_start = datetime.datetime.combine(current_date, datetime.time.min)
            period_end = datetime.datetime.combine(current_date, datetime.time.max)
            date_str = current_date.strftime('%Y-%m-%d')
            next_date = current_date + datetime.timedelta(days=1)
        elif period == 'week':
            # 当周的开始（周一）和结束时间（周日）
            weekday = current_date.weekday()
            period_start = datetime.datetime.combine(current_date - datetime.timedelta(days=weekday), datetime.time.min)
            period_end = datetime.datetime.combine(period_start.date() + datetime.timedelta(days=6), datetime.time.max)
            date_str = f"{period_start.strftime('%Y-%m-%d')} ~ {period_end.strftime('%Y-%m-%d')}"
            next_date = current_date + datetime.timedelta(days=7)
        elif period == 'month':
            # 当月的开始和结束时间
            period_start = datetime.datetime.combine(current_date.replace(day=1), datetime.time.min)
            # 计算下个月的第一天，然后减去一天得到当月最后一天
            if current_date.month == 12:
                next_month = current_date.replace(year=current_date.year+1, month=1, day=1)
            else:
                next_month = current_date.replace(month=current_date.month+1, day=1)
            period_end = datetime.datetime.combine(next_month - datetime.timedelta(days=1), datetime.time.max)
            date_str = current_date.strftime('%Y-%m')
            next_date = next_month
        else:  # year
            # 当年的开始和结束时间
            period_start = datetime.datetime.combine(current_date.replace(month=1, day=1), datetime.time.min)
            period_end = datetime.datetime.combine(current_date.replace(month=12, day=31), datetime.time.max)
            date_str = current_date.strftime('%Y')
            next_date = current_date.replace(year=current_date.year+1, month=1, day=1)
        
        # 当前周期的订单
        period_orders = [order for order in completed_orders if period_start <= order.created_at <= period_end]
        period_sales = sum(order.total_price for order in period_orders)
        period_order_count = len(period_orders)
        
        items.append({
            'date': date_str,
            'sales': period_sales,
            'orders': period_order_count
        })
        
        current_date = next_date
        if period == 'year' and current_date.year > end_date.year:
            break
    
    return api_response(message='获取成功', data={
        'total_sales': total_sales,
        'total_orders': total_orders,
        'period': period,
        'items': items
    })

# 获取热销菜品
@bp.route('/api/merchant/statistics/hot_items', methods=['GET'])
@token_required
@merchant_required
def get_hot_items():
    merchant = g.current_user
    
    # 获取查询参数
    period = request.args.get('period', 'day')  # day, week, month, year
    limit = request.args.get('limit', 10, type=int)
    
    # 处理日期范围
    today = datetime.datetime.now().date()
    if period == 'day':
        start_date = today
    elif period == 'week':
        # 本周的开始（周一）
        weekday = today.weekday()
        start_date = today - datetime.timedelta(days=weekday)
    elif period == 'month':
        # 本月的开始
        start_date = today.replace(day=1)
    else:  # year
        # 本年的开始
        start_date = today.replace(month=1, day=1)
    
    # 转换为datetime
    start_datetime = datetime.datetime.combine(start_date, datetime.time.min)
    end_datetime = datetime.datetime.combine(today, datetime.time.max)
    
    # 查询已完成的订单项（仅 status=4）
    order_items = db.session.query(
        OrderItem.food_id,
        func.sum(OrderItem.quantity).label('sales_count'),
        func.sum(OrderItem.price * OrderItem.quantity).label('sales_amount')
    ).join(Order, Order.id == OrderItem.order_id).outerjoin(
        GroupOrder, Order.group_order_id == GroupOrder.id
    ).filter(
        Order.merchant_id == merchant.id,
        Order.status == 4,
        Order.created_at.between(start_datetime, end_datetime),
        or_(Order.group_order_id.is_(None), GroupOrder.status == 2),
    ).group_by(OrderItem.food_id).order_by(desc('sales_count')).limit(limit).all()
    
    # 获取菜品详情
    result = []
    for item in order_items:
        food = FoodItem.query.get(item.food_id)
        if food:
            result.append({
                'food_id': food.id,
                'food_name': food.name,
                'food_image': food.image_url,
                'sales_count': item.sales_count,
                'sales_amount': item.sales_amount
            })
    
    return api_response(message='获取成功', data={
        'period': period,
        'date': today.strftime('%Y-%m-%d'),
        'items': result
    })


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