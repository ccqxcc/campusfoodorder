# 商家订单管理API路由

from flask import Blueprint, request, g, jsonify

import datetime
from sqlalchemy import desc

from auth import api_response, merchant_required, token_required
from extensions import db
from models import Order, OrderItem, OrderTimeline
from order_visibility import apply_merchant_visible_orders_filter, is_order_visible_to_merchant

from realtime import notify_merchant, notify_user

bp = Blueprint("merchant_order", __name__)


# 获取订单列表
@bp.route('/api/merchant/orders', methods=['GET'])
@token_required
@merchant_required
def get_merchant_orders():
    merchant = g.current_user
    
    # 获取查询参数
    status = request.args.get('status', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    # 构建查询（拼单子单仅成团且全员付清后对商家可见）
    query = Order.query.filter_by(merchant_id=merchant.id)
    query = apply_merchant_visible_orders_filter(query)

    # 必须用 Order.status：查询已 outerjoin GroupOrder，二者均有 status 列，
    # filter_by(status=) 会歧义并可能落到 GroupOrder.status，导致「待接单」空、「已接单」却出现待接单单。
    if status is not None:
        query = query.filter(Order.status == status)

    # 排序：以主键 id 倒序为主（新写入订单一定排在最前，避免时间字段混用/为空导致「首页最新订单」错位）
    query = query.order_by(desc(Order.id))
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    orders = pagination.items
    
    result = []
    for order in orders:
        first_item_name = None
        total_item_count = 0
        if order.items:
            first_item_name = order.items[0].food_name
            total_item_count = sum(item.quantity for item in order.items)

        display_dt = order.paid_at or order.created_at
        result.append({
            'id': order.id,
            'order_no': order.order_no,
            'status': order.status,
            'status_text': order.status_text,
            'total_price': order.total_price,
            'user_info': {
                'nickname': order.user.nickname,
                'phone': order.user.phone
            },
            'delivery_address': order.address.address_detail,
            'created_at': display_dt.strftime('%Y-%m-%d %H:%M:%S') if display_dt else '',
            'first_item_name': first_item_name,
            'total_item_count': total_item_count
        })
    
    return api_response(message='获取成功', data={
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'orders': result
    })

# 获取订单详情
@bp.route('/api/merchant/orders/<int:order_id>', methods=['GET'])
@token_required
@merchant_required
def get_merchant_order_detail(order_id):
    merchant = g.current_user
    
    # 查找订单
    order = Order.query.filter_by(id=order_id, merchant_id=merchant.id).first()
    if not order:
        return api_response(404, '订单不存在')
    if not is_order_visible_to_merchant(order):
        return api_response(404, '订单不存在')

    # 订单项
    items = []
    for item in order.items:
        items.append({
            'id': item.id,
            'food_id': item.food_id,
            'food_name': item.food_name,
            'food_image': item.food_image,
            'price': item.price,
            'quantity': item.quantity,
            'subtotal': item.subtotal
        })
    
    # 订单时间线
    timeline = []
    for event in order.timeline:
        timeline.append({
            'status': event.status,
            'time': event.time.strftime('%Y-%m-%d %H:%M:%S'),
            'description': event.description
        })
    
    return api_response(message='获取成功', data={
        'id': order.id,
        'order_no': order.order_no,
        'status': order.status,
        'status_text': order.status_text,
        'total_price': order.total_price,
        'delivery_fee': order.delivery_fee,
        'user_info': {
            'nickname': order.user.nickname,
            'phone': order.user.phone,
            'avatar': order.user.avatar
        },
        'delivery_address': order.address.address_detail,
        'remark': order.remark,
        'items': items,
        'timeline': timeline,
        'created_at': (order.paid_at or order.created_at).strftime('%Y-%m-%d %H:%M:%S')
    })

# 接受订单
@bp.route('/api/merchant/orders/<int:order_id>/accept', methods=['POST'])
@token_required
@merchant_required
def accept_order(order_id):
    merchant = g.current_user
    
    # 查找订单
    order = Order.query.filter_by(id=order_id, merchant_id=merchant.id).first()
    if not order:
        return api_response(404, '订单不存在')
    if not is_order_visible_to_merchant(order):
        return api_response(400, '拼单尚未全员支付完成，暂不可接单')

    # 检查订单状态
    if order.status != 1:  # 待接单
        return api_response(400, '订单状态不正确，无法接单')
    
    # 更新订单状态
    order.status = 2  # 已接单
    
    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='accepted',
        description='商家已接单'
    )
    db.session.add(timeline)
    db.session.commit()

    # 推送商家：订单状态已变更（待接单 -> 已接单）
    notify_merchant(
        merchant.id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )
    notify_user(
        order.user_id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )
    
    return api_response(message='接单成功', data={
        'order_id': order.id,
        'status': order.status,
        'status_text': order.status_text
    })

# 拒绝订单
@bp.route('/api/merchant/orders/<int:order_id>/reject', methods=['POST'])
@token_required
@merchant_required
def reject_order(order_id):
    data = request.json or {}
    merchant = g.current_user
    
    # 查找订单
    order = Order.query.filter_by(id=order_id, merchant_id=merchant.id).first()
    if not order:
        return api_response(404, '订单不存在')
    if not is_order_visible_to_merchant(order):
        return api_response(400, '拼单尚未全员支付完成，暂不可操作')

    # 检查订单状态
    if order.status != 1:  # 待接单
        return api_response(400, '订单状态不正确，无法拒单')
    
    # 拒绝原因
    reason = data.get('reason', '商家拒绝接单')
    
    # 更新订单状态
    order.status = 5  # 已取消
    
    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='rejected',
        description=f'商家拒绝接单: {reason}'
    )
    db.session.add(timeline)
    db.session.commit()

    # 推送商家：订单已拒绝/取消
    notify_merchant(
        merchant.id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )
    notify_user(
        order.user_id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )
    
    return api_response(message='已拒绝订单', data={
        'order_id': order.id,
        'status': order.status,
        'status_text': order.status_text,
        'reason': reason
    })

# 商家标记已配送
@bp.route('/api/merchant/orders/<int:order_id>/complete', methods=['POST'])
@token_required
@merchant_required
def complete_order(order_id):
    merchant = g.current_user
    
    # 查找订单
    order = Order.query.filter_by(id=order_id, merchant_id=merchant.id).first()
    if not order:
        return api_response(404, '订单不存在')
    if not is_order_visible_to_merchant(order):
        return api_response(400, '拼单尚未全员支付完成，暂不可操作')

    # 检查订单状态
    if order.status != 2:  # 已接单
        return api_response(400, '订单状态不正确，无法标记已配送')
    
    # 更新订单状态：已配送（等待用户确认收到）
    order.status = 3
    
    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='delivered',
        description='商家已配送'
    )
    db.session.add(timeline)
    db.session.commit()

    # 推送商家：订单已配送
    notify_merchant(
        merchant.id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )
    notify_user(
        order.user_id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )
    
    return api_response(message='订单已配送', data={
        'order_id': order.id,
        'status': order.status,
        'status_text': order.status_text
    })