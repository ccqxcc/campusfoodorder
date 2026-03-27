# 用户订单管理API路由

from flask import Blueprint, request, g, jsonify

import datetime
import uuid
from sqlalchemy import desc, func, or_

from auth import api_response, token_required, user_required
from extensions import db
from models import (
    Address,
    FoodItem,
    GroupOrder,
    GroupOrderItem,
    GroupOrderParticipant,
    Merchant,
    Order,
    OrderItem,
    OrderRating,
    OrderTimeline,
)

from realtime import notify_merchant
from routes.merchant_statistics import (
    _sales_datetime_window,
    _validate_optional_range_strings,
)

bp = Blueprint("user_order", __name__)

def serialize_order_for_merchant_ws(order):
    """
    给商家 WebSocket 的 order_created 使用的“列表项字段”。
    尽量与 /api/merchant/orders 返回结构对齐，避免前端展示字段缺失。
    """
    first_item_name = None
    total_item_count = 0
    if getattr(order, "items", None):
        try:
            items = order.items or []
            if items:
                first_item_name = items[0].food_name
                total_item_count = sum(i.quantity for i in items)
        except Exception:
            first_item_name = None
            total_item_count = 0

    _dt = getattr(order, "paid_at", None) or getattr(order, "created_at", None)
    created_at = _dt.strftime('%Y-%m-%d %H:%M:%S') if _dt else None

    user_info = {}
    if getattr(order, "user", None):
        user_info = {
            "nickname": getattr(order.user, "nickname", "") or "",
            "phone": getattr(order.user, "phone", "") or ""
        }

    delivery_address_detail = None
    if getattr(order, "address", None):
        delivery_address_detail = getattr(order.address, "address_detail", None)

    return {
        "id": order.id,
        "order_no": order.order_no,
        "status": order.status,
        "status_text": order.status_text,
        "total_price": order.total_price,
        "user_info": user_info,
        "delivery_address": delivery_address_detail,
        "created_at": created_at,
        "first_item_name": first_item_name,
        "total_item_count": total_item_count,
    }

def _parse_status_filter(status_raw):
    """
    支持 status=1 或 status=1,2,3（逗号分隔，与小程序 tab 多状态筛选一致）
    """
    if status_raw is None or status_raw == '':
        return None
    if isinstance(status_raw, int):
        return [status_raw]
    s = str(status_raw).strip()
    ids = []
    for part in s.split(','):
        part = part.strip()
        if not part:
            continue
        try:
            ids.append(int(part))
        except ValueError:
            continue
    return ids if ids else None


# 获取订单列表
@bp.route('/api/orders', methods=['GET'])
@token_required
@user_required
def get_user_orders():
    user = g.current_user

    # 获取查询参数
    status_raw = request.args.get('status')
    pending_rating = request.args.get('pending_rating', type=int)
    rated_only = request.args.get('rated_only', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    # 构建查询
    query = Order.query.filter_by(user_id=user.id)

    if pending_rating == 1:
        query = query.outerjoin(OrderRating, Order.id == OrderRating.order_id).filter(
            Order.status == 4,
            OrderRating.id.is_(None),
        )
    elif rated_only == 1:
        query = query.join(OrderRating, Order.id == OrderRating.order_id).filter(Order.status == 4)
    else:
        status_ids = _parse_status_filter(status_raw)
        if status_ids is not None:
            if len(status_ids) == 1:
                query = query.filter_by(status=status_ids[0])
            else:
                query = query.filter(Order.status.in_(status_ids))

    # 按创建时间倒序排序
    query = query.order_by(desc(Order.created_at))

    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    orders = pagination.items

    result = []
    for order in orders:
        # 计算商品总数
        items_count = sum(item.quantity for item in order.items)
        is_rated = OrderRating.query.filter_by(order_id=order.id).first() is not None

        items = []
        for item in order.items:
            items.append({
                'food_id': item.food_id,
                'food_name': item.food_name,
                'food_image': item.food_image,
                'price': item.price,
                'quantity': item.quantity,
            })

        group_order_info = None
        if order.group_order_id and order.group_order:
            go = order.group_order
            group_order_info = {
                'id': go.id,
                'status': go.status,
                'required_persons': go.required_persons,
                'current_persons': len(go.participants) if go.participants else 0,
            }

        result.append({
            'id': order.id,
            'order_no': order.order_no,
            'group_order_id': order.group_order_id,
            'is_group_order': order.is_group_order,
            'merchant': {
                'id': order.merchant.id,
                'name': order.merchant.name,
                'logo': order.merchant.logo
            },
            'status': order.status,
            'status_text': order.status_text,
            'total_price': order.total_price,
            'items_count': items_count,
            'items': items,
            'is_rated': is_rated,
            'group_order_info': group_order_info,
            'created_at': order.created_at.strftime('%Y-%m-%d %H:%M:%S')
        })

    return api_response(message='获取成功', data={
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'orders': result
    })


@bp.route('/api/user/merchants/recent', methods=['GET'])
@token_required
@user_required
def get_user_recent_merchants():
    """
    当前用户最近下过单的商家（按「对该商家的最后一单时间」倒序），用于首页「最近买过」。
    仅统计已非待支付的订单（status > 0）；仅返回营业中的商家。
    """
    user = g.current_user
    limit = request.args.get('limit', 2, type=int)
    limit = min(max(limit, 1), 10)

    rows = db.session.query(
        Order.merchant_id,
        func.max(Order.created_at).label('last_at')
    ).filter(
        Order.user_id == user.id,
        Order.status > 0
    ).group_by(Order.merchant_id).order_by(desc(func.max(Order.created_at))).limit(limit).all()

    result = []
    for merchant_id, _last_at in rows:
        m = Merchant.query.get(merchant_id)
        if not m or m.status != 1:
            continue
        logo_url = m.logo or ''
        if logo_url and not logo_url.startswith(('http://', 'https://')):
            base_url = request.host_url.rstrip('/')
            logo_url = f"{base_url}{logo_url if logo_url.startswith('/') else '/' + logo_url}"
        result.append({
            'id': m.id,
            'name': m.name,
            'logo': logo_url,
            'description': (m.description or '')[:80],
            'rating': 5.0,
            'ratingCount': 0
        })

    return api_response(message='获取成功', data={'merchants': result})


# 获取订单详情
@bp.route('/api/orders/<int:order_id>', methods=['GET'])
@token_required
@user_required
def get_user_order_detail(order_id):
    user = g.current_user

    # 查找订单
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if not order:
        return api_response(404, '订单不存在')

    # 订单项
    items = []
    for item in order.items:
        items.append({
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
        'group_order_id': order.group_order_id,
        'is_group_order': order.is_group_order,
        'merchant': {
            'id': order.merchant.id,
            'name': order.merchant.name,
            'logo': order.merchant.logo,
            'phone': order.merchant.phone
        },
        'status': order.status,
        'status_text': order.status_text,
        'total_price': order.total_price,
        'delivery_fee': order.delivery_fee,
        'payment_method': order.payment_method,
        'paid_at': order.paid_at.strftime('%Y-%m-%d %H:%M:%S') if order.paid_at else None,
        'delivery_address': {
            'name': order.address.name,
            'phone': order.address.phone,
            'gender': order.address.gender,
            'address': order.address.address_detail
        },
        'items': items,
        'timeline': timeline,
        'remark': order.remark,
        'created_at': order.created_at.strftime('%Y-%m-%d %H:%M:%S')
    })

# 取消订单
@bp.route('/api/orders/<int:order_id>/cancel', methods=['POST'])
@token_required
@user_required
def cancel_order(order_id):
    data = request.json or {}
    user = g.current_user

    # 查找订单
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if not order:
        return api_response(404, '订单不存在')

    # 检查订单状态
    if order.status != 1:  # 只有待接单状态可以取消
        return api_response(400, '该订单状态不允许取消')

    # 取消原因
    reason = data.get('reason', '用户取消订单')

    # 更新订单状态
    order.status = 5  # 已取消

    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='cancelled',
        description=f'用户取消订单: {reason}'
    )
    db.session.add(timeline)
    db.session.commit()

    return api_response(message='取消成功', data={
        'order_id': order.id,
        'status': order.status,
        'status_text': order.status_text
    })

# 确认收货
@bp.route('/api/orders/<int:order_id>/confirm', methods=['POST'])
@token_required
@user_required
def confirm_order(order_id):
    user = g.current_user

    # 查找订单
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if not order:
        return api_response(404, '订单不存在')

    # 检查订单状态
    if order.status != 3:  # 只有已配送状态可以确认收货
        return api_response(400, '该订单状态不允许确认收货')

    # 更新订单状态
    order.status = 4  # 已完成

    from services.order_settlement import apply_settlement_on_confirm_receive

    settlement = apply_settlement_on_confirm_receive(order)

    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='completed',
        description='用户确认收货'
    )
    db.session.add(timeline)
    db.session.commit()

    if settlement is not None:
        from services.order_settlement import notify_console_settlement_updated

        notify_console_settlement_updated(settlement)

    st_payload = None
    if settlement is not None:
        st_payload = {
            'food_subtotal': settlement.food_subtotal,
            'commission_rate_percent': settlement.commission_rate_percent,
            'commission_amount': settlement.commission_amount,
            'merchant_credited': settlement.merchant_payable,
        }

    # 推送商家：用户确认收到，订单状态变更为已完成
    notify_merchant(
        order.merchant_id,
        "order_status_changed",
        {"order_id": order.id, "status": order.status, "status_text": order.status_text},
    )

    return api_response(message='确认成功', data={
        'order_id': order.id,
        'status': order.status,
        'status_text': order.status_text,
        'settlement': st_payload,
    })

# 评价订单
@bp.route('/api/orders/<int:order_id>/rate', methods=['POST'])
@token_required
@user_required
def rate_order(order_id):
    data = request.json
    if not data or 'rating' not in data:
        return api_response(400, '缺少必要参数')

    user = g.current_user
    rating = data.get('rating')
    content = data.get('content', '')
    anonymous = data.get('anonymous', False)

    # 验证评分
    if not isinstance(rating, int) or rating < 1 or rating > 5:
        return api_response(400, '评分必须是1-5的整数')

    # 查找订单
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if not order:
        return api_response(404, '订单不存在')

    # 检查订单状态
    if order.status != 4:  # 只有已完成状态可以评价
        return api_response(400, '该订单状态不允许评价')

    # 检查是否已评价
    existing_rating = OrderRating.query.filter_by(order_id=order_id).first()
    if existing_rating:
        return api_response(400, '该订单已评价')

    # 创建评价
    order_rating = OrderRating(
        order_id=order_id,
        user_id=user.id,
        merchant_id=order.merchant_id,
        rating=rating,
        content=content,
        anonymous=anonymous
    )
    db.session.add(order_rating)

    # 更新商品评分
    # 这里简化处理，实际项目中应该有更复杂的计算逻辑
    for item in order.items:
        food = FoodItem.query.get(item.food_id)
        if food:
            # 简单平均计算
            food.rating = (food.rating + rating) / 2

    db.session.commit()

    return api_response(message='评价成功', data={
        'order_id': order_id,
        'rating': rating,
        'content': content,
        'anonymous': anonymous,
        'created_at': order_rating.created_at.strftime('%Y-%m-%d %H:%M:%S')
    })

# 创建支付订单
@bp.route('/api/payment/create', methods=['POST'])
@token_required
@user_required
def create_payment():
    data = request.json
    if not data:
        return api_response(400, '缺少必要参数')

    user = g.current_user
    group_order_id = data.get('group_order_id')  # 拼单ID（拼单支付）
    merchant_id = data.get('merchant_id')  # 商家ID（单独下单）
    address_id = data.get('address_id')  # 地址ID
    items = data.get('items', [])  # 商品列表（单独下单时必填）
    remark = data.get('remark', '')  # 备注

    # 验证地址
    address = Address.query.filter_by(id=address_id, user_id=user.id).first()
    if not address:
        return api_response(404, '地址不存在')

    # 拼单支付（可选 group_order_participant_id / participant_id 指定席位，多席同用户时使用）
    if group_order_id:
        pid = data.get("group_order_participant_id") or data.get("participant_id")
        return create_group_order_payment(
            user, group_order_id, address_id, remark, participant_id_hint=pid
        )

    # 单独下单
    if not merchant_id or not items:
        return api_response(400, '单独下单时必须提供商家ID和商品列表')

    # 验证商家
    merchant = Merchant.query.get(merchant_id)
    if not merchant:
        return api_response(404, '商家不存在')

    # 验证商品列表
    if not isinstance(items, list) or not items:
        return api_response(400, '商品列表格式错误')

    # 生成订单号
    order_no = f"ORDER{datetime.datetime.now().strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}"

    # 计算总价和配送费
    total_price = 0
    delivery_fee = merchant.delivery_fee

    # 创建订单
    order = Order(
        order_no=order_no,
        user_id=user.id,
        merchant_id=merchant_id,
        address_id=address_id,
        status=0,  # 待支付
        total_price=0,  # 临时值，后面更新
        delivery_fee=delivery_fee,
        remark=remark
    )
    db.session.add(order)
    db.session.flush()  # 获取order.id

    # 添加订单项
    for item_data in items:
        food_id = item_data.get('food_id')
        quantity = item_data.get('quantity', 1)

        # 验证商品
        food = FoodItem.query.filter_by(id=food_id, merchant_id=merchant_id, status=1).first()
        if not food:
            db.session.rollback()
            return api_response(404, f'商品ID {food_id} 不存在或已下架')

        # 添加订单项
        order_item = OrderItem(
            order_id=order.id,
            food_id=food_id,
            food_name=food.name,
            food_image=food.image_url,
            price=food.price,
            quantity=quantity
        )
        db.session.add(order_item)

        # 累计总价
        total_price += food.price * quantity

    # 更新订单总价
    order.total_price = total_price + delivery_fee

    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='created',
        description='订单创建'
    )
    db.session.add(timeline)

    # 模拟支付成功
    order.status = 1  # 待接单
    order.paid_at = datetime.datetime.utcnow()

    # 添加支付时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='paid',
        description='订单支付'
    )
    db.session.add(timeline)

    db.session.commit()

    # 返回支付参数（实际项目中应该调用微信支付接口）
    return api_response(message='支付成功', data={
        'order_id': order.id,
        'order_no': order_no,
        'total_price': order.total_price,
        'status': order.status,
        'status_text': order.status_text
    })

# 拼单支付（内部函数）
def create_group_order_payment(
    user, group_order_id, address_id, remark, participant_id_hint=None
):
    from routes.user_group_order import (
        get_order_for_group_participant,
        resolve_group_participant_for_payment,
        try_finalize_group_order_when_ready,
    )

    # 查找拼单
    group_order = GroupOrder.query.get(group_order_id)
    if not group_order:
        return api_response(404, '拼单不存在')

    # 检查拼单状态
    if group_order.status == 2:  # 如果拼单已完成（已经被自动转换为订单）
        rows = (
            GroupOrderParticipant.query.filter_by(
                group_order_id=group_order_id, user_id=user.id
            )
            .order_by(GroupOrderParticipant.id)
            .all()
        )
        for p in rows:
            existing_order = get_order_for_group_participant(p)
            if existing_order:
                return api_response(
                    message="该拼单已自动转换为订单",
                    data={
                        "order_id": existing_order.id,
                        "order_no": existing_order.order_no,
                        "total_price": existing_order.total_price,
                        "status": existing_order.status,
                        "status_text": existing_order.status_text,
                        "group_order_id": group_order_id,
                    },
                )
        return api_response(400, "该拼单已完成，但未找到您的订单记录")

    if group_order.status == 3:  # 已取消
        return api_response(400, '该拼单已取消，无法支付')

    from services.group_order_expiry import (
        get_group_order_timeout_hours,
        group_order_effective_expiry_at,
    )

    eff = group_order_effective_expiry_at(
        group_order, get_group_order_timeout_hours()
    )
    if datetime.datetime.now() > eff:
        return api_response(400, '拼单已超过有效时间，无法支付')

    participant = resolve_group_participant_for_payment(
        user.id, group_order_id, participant_id_hint
    )

    if not participant:
        return api_response(404, '您未参与该拼单或所有席位均已支付')

    # 防呆：参与者必须有拼单商品，否则不允许生成订单（避免商家侧出现金额为0、无商品的空订单）
    if not participant.items or len(participant.items) == 0:
        return api_response(400, '拼单商品为空，无法支付，请重新选择商品后再试')

    existing_order = get_order_for_group_participant(participant)

    # 生成订单号
    order_no = f"GROUP{datetime.datetime.now().strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}"

    # 计算总价和配送费（以 DB 人数为准，避免 relationship 过期）
    n = GroupOrderParticipant.query.filter_by(group_order_id=group_order_id).count()
    if n <= 0:
        return api_response(400, '拼单参与者数据异常')
    delivery_fee = group_order.merchant.delivery_fee / n

    if existing_order:
        order = existing_order
        # 保证地址与备注为最新
        order.group_order_participant_id = participant.id
        order.address_id = address_id
        order.remark = remark
        order.delivery_fee = delivery_fee
    else:
        # 创建订单
        order = Order(
            order_no=order_no,
            user_id=user.id,
            merchant_id=group_order.merchant_id,
            group_order_id=group_order_id,
            group_order_participant_id=participant.id,
            address_id=address_id,
            status=0,  # 待支付
            total_price=0,  # 临时值，后面更新
            delivery_fee=delivery_fee,
            remark=remark
        )
        db.session.add(order)
        db.session.flush()  # 获取order.id

    # 重建订单项（从拼单项中获取），避免空订单/重复订单项
    db.session.query(OrderItem).filter_by(order_id=order.id).delete()
    total_price = 0
    for group_item in participant.items:
        order_item = OrderItem(
            order_id=order.id,
            food_id=group_item.food_id,
            food_name=group_item.food.name,
            food_image=group_item.food.image_url,
            price=group_item.price,
            quantity=group_item.quantity
        )
        db.session.add(order_item)

        total_price += group_item.price * group_item.quantity

    # 更新订单总价
    order.total_price = total_price + delivery_fee

    # 添加时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='created',
        description='订单创建'
    )
    db.session.add(timeline)

    # 模拟支付成功
    order.status = 1  # 待接单
    order.paid_at = datetime.datetime.utcnow()

    # 添加支付时间线记录
    timeline = OrderTimeline(
        order_id=order.id,
        status='paid',
        description='订单支付'
    )
    db.session.add(timeline)

    db.session.commit()

    # 禁止在此处把 status=1 直接改为 2 却不走 convert（会导致拼单「假完成」、商家端数据异常）
    # 人数已满时统一由 convert 将 group 置为完成并生成/更新订单。
    try:
        try_finalize_group_order_when_ready(group_order_id)
    except Exception as ex:
        print("try_finalize_group_order_when_ready 异常:", ex)

    # 拼单子订单仅在全员付清并完成 convert 后统一推商家，不在单人支付时推送

    # 返回支付参数（实际项目中应该调用微信支付接口）
    return api_response(message='支付成功', data={
        'order_id': order.id,
        'order_no': order_no,
        'total_price': order.total_price,
        'status': order.status,
        'status_text': order.status_text,
        'group_order_id': group_order_id
    })

# 获取微信支付参数
@bp.route('/api/payment/wx_params', methods=['POST'])
@token_required
@user_required
def get_wx_payment_params():
    data = request.json
    if not data or 'order_id' not in data:
        return api_response(400, '缺少必要参数')

    user = g.current_user
    order_id = data['order_id']

    # 查找订单
    order = Order.query.filter_by(id=order_id, user_id=user.id).first()
    if not order:
        return api_response(404, '订单不存在')

    # 检查订单状态
    if order.status != 0:  # 只有待支付状态可以获取支付参数
        return api_response(400, '该订单状态不允许支付')

    # 模拟微信支付参数
    # 实际项目中应该调用微信支付接口获取真实参数
    return api_response(message='获取成功', data={
        'app_id': 'wx123456789',
        'time_stamp': str(int(time.time())),
        'nonce_str': uuid.uuid4().hex,
        'package': f'prepay_id=wx{int(time.time())}',
        'sign_type': 'MD5',
        'pay_sign': uuid.uuid4().hex
    })

@bp.route("/api/user/statistics/consumption", methods=["GET"])
@token_required
@user_required
def get_user_consumption_statistics():
    """
    学生端消费统计。时间窗与商家销售统计一致（period / start_date / end_date）。
    入账时间：coalesce(paid_at, created_at)。
    - 拼单开支 / 拼单数量：已付款订单 status in (1,2,3,4)
    - 待配送：status=2（与小程序「待配送」一致）
    - 已配送：status=3（商家已配送、用户未确认收货）
    """
    user = g.current_user
    period = (request.args.get("period") or "all").lower()
    start_date_str = (request.args.get("start_date") or "").strip()
    end_date_str = (request.args.get("end_date") or "").strip()

    if period not in ("all", "day", "week", "month", "year"):
        period = "all"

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
    eff_ts = func.coalesce(Order.paid_at, Order.created_at)

    paid_rows = Order.query.filter(
        Order.user_id == user.id,
        Order.status.in_([1, 2, 3, 4]),
        eff_ts.between(start_datetime, end_datetime),
    ).all()
    group_spend = sum(float(o.total_price or 0) for o in paid_rows)
    paid_order_count = len(paid_rows)

    pending_delivery_count = Order.query.filter(
        Order.user_id == user.id,
        Order.status == 2,
        eff_ts.between(start_datetime, end_datetime),
    ).count()

    delivered_count = Order.query.filter(
        Order.user_id == user.id,
        Order.status == 3,
        eff_ts.between(start_datetime, end_datetime),
    ).count()

    return api_response(
        message="获取成功",
        data={
            "group_spend": float(group_spend),
            "paid_order_count": paid_order_count,
            "pending_delivery_count": pending_delivery_count,
            "delivered_count": delivered_count,
            "period": period,
        },
    )


# 获取订单统计数据
@bp.route('/api/orders/count', methods=['GET'])
@token_required
@user_required
def get_order_count():
    """获取用户订单数量统计"""
    try:
        user_id = g.current_user.id

        unpaid_count = Order.query.filter_by(user_id=user_id, status=0).count()
        # 待接单(1) / 待配送=已接单待发货(2) / 配送中=商家已配送待用户确认(3)
        pending_accept_count = Order.query.filter_by(user_id=user_id, status=1).count()
        pending_delivery_count = Order.query.filter_by(user_id=user_id, status=2).count()
        delivering_count = Order.query.filter_by(user_id=user_id, status=3).count()
        # 兼容旧字段：待接单+配送全流程（1+2+3）
        undelivered_count = Order.query.filter(
            Order.user_id == user_id, Order.status.in_([1, 2, 3])
        ).count()
        completed_count = Order.query.filter_by(user_id=user_id, status=4).count()
        cancelled_count = Order.query.filter_by(user_id=user_id, status=5).count()

        # 待评价：已完成 (status=4) 且没有评价记录的订单
        awaiting_rating_count = db.session.query(Order.id)\
            .outerjoin(OrderRating, Order.id == OrderRating.order_id)\
            .filter(Order.user_id == user_id, Order.status == 4, OrderRating.id == None)\
            .count()

        # 用户相关「进行中的拼单」：0=招募中，1=已满员待全员支付（未满员/待付清前都应计入）
        # 1. 用户是创建者的拼单
        created_grouping_orders = db.session.query(GroupOrder.id)\
            .filter(GroupOrder.creator_id == user_id, GroupOrder.status.in_([0, 1])).subquery()

        # 2. 用户是参与者的拼单 (非创建者，避免重复计数)
        participated_grouping_orders = db.session.query(GroupOrder.id)\
            .join(GroupOrderParticipant, GroupOrder.id == GroupOrderParticipant.group_order_id)\
            .filter(GroupOrderParticipant.user_id == user_id, GroupOrder.status.in_([0, 1])).subquery()

        # 合并两者并去重计数
        # 使用 union 然后 count distinct id
        # SQLite specific: func.count(func.distinct(...)) might be tricky with subqueries directly in union for some ORMs/versions.
        # Simpler to get all distinct ids and then count them in Python or use a combined query if possible.

        query_creator = db.session.query(GroupOrder.id).filter(
            GroupOrder.creator_id == user_id,
            GroupOrder.status.in_([0, 1])
        )

        query_participant = db.session.query(GroupOrder.id).join(
            GroupOrderParticipant, GroupOrder.id == GroupOrderParticipant.group_order_id
        ).filter(
            GroupOrderParticipant.user_id == user_id,
            GroupOrder.status.in_([0, 1]),
            GroupOrder.creator_id != user_id  # 避免与创建者重复
        )

        # 合并两部分查询的ID，然后去重计数
        grouping_ids = set()
        for row in query_creator.all():
            grouping_ids.add(row[0])
        for row in query_participant.all():
            grouping_ids.add(row[0])

        grouping_count = len(grouping_ids)

        response_data = {
            'unpaid': unpaid_count,
            'undelivered': undelivered_count,
            'pending_accept': pending_accept_count,
            'pending_delivery': pending_delivery_count,
            'delivering': delivering_count,
            'delivered': 0, # 根据文档，当前没有区分已送达但未完成的状态，暂时设为0
            'completed': completed_count,
            'awaiting_rating': awaiting_rating_count,
            'cancelled': cancelled_count,
            'grouping': grouping_count
        }

        return api_response(code=200, message="获取成功", data=response_data)
    except Exception as e:
        print(f"Error in get_order_count: {e}") # 记录错误
        return api_response(code=500, message="获取订单统计失败")

# 注意: 确保 Order, OrderRating 模型以及必要的 SQLAlchemy 'func' 已经正确导入。
# 如果 OrderRating 与 Order 的关联方式不同，awaiting_rating_count 的查询逻辑可能需要调整。