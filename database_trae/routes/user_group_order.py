# 用户拼单管理API路由

from flask import Blueprint, request, g, jsonify

import datetime
import uuid
from sqlalchemy import desc
from sqlalchemy import or_

from auth import api_response, token_required, user_required
from extensions import db
from models import (
    Address,
    FoodItem,
    GroupOrder,
    GroupOrderItem,
    GroupOrderParticipant,
    Order,
    OrderItem,
    OrderRating,
    OrderTimeline,
)

from realtime import notify_merchant
from services.group_order_expiry import (
    expire_stale_group_orders,
    get_group_order_timeout_hours,
    group_order_effective_expiry_at,
)

bp = Blueprint("user_group_order", __name__)


def get_order_for_group_participant(participant):
    """按参团席位查找订单；兼容旧数据（单列 user+group 且无 participant_id）。"""
    o = Order.query.filter_by(group_order_participant_id=participant.id).first()
    if o:
        return o
    nslots = GroupOrderParticipant.query.filter_by(
        group_order_id=participant.group_order_id,
        user_id=participant.user_id,
    ).count()
    if nslots == 1:
        return Order.query.filter_by(
            user_id=participant.user_id,
            group_order_id=participant.group_order_id,
        ).filter(
            (Order.group_order_participant_id.is_(None))
            | (Order.group_order_participant_id == participant.id)
        ).first()
    return None


def resolve_group_participant_for_payment(user_id, group_order_id, participant_id_hint=None):
    """同一用户多席位时，选出应用支付的那一行（或显式 participant_id）。"""
    rows = (
        GroupOrderParticipant.query.filter_by(
            group_order_id=group_order_id,
            user_id=user_id,
        )
        .order_by(GroupOrderParticipant.id)
        .all()
    )
    if not rows:
        return None
    if participant_id_hint is not None:
        for p in rows:
            if p.id == int(participant_id_hint):
                return p
        return None
    for p in rows:
        o = get_order_for_group_participant(p)
        if o is None or o.status == 0:
            return p
    return None


def user_has_unpaid_group_slot(user_id, group_order):
    for p in (
        GroupOrderParticipant.query.filter_by(
            group_order_id=group_order.id, user_id=user_id
        )
        .order_by(GroupOrderParticipant.id)
        .all()
    ):
        o = get_order_for_group_participant(p)
        if o is None or o.status == 0:
            return True
    return False


def sync_group_order_status_with_participants(group_order):
    """人数与 status 对齐：未满员不得保持 1；人数已满应为 1（待全员支付）。"""
    if group_order.status not in (0, 1):
        return
    cnt = GroupOrderParticipant.query.filter_by(group_order_id=group_order.id).count()
    req = group_order.required_persons
    if cnt >= req and group_order.status == 0:
        group_order.status = 1
    elif cnt < req and group_order.status == 1:
        group_order.status = 0


def count_group_paid_participants(group_order_id):
    n = 0
    for p in GroupOrderParticipant.query.filter_by(group_order_id=group_order_id).all():
        o = get_order_for_group_participant(p)
        if o and o.status >= 1:
            n += 1
    return n


def serialize_order_for_merchant_ws(order):
    """
    给商家 WebSocket 的 order_created 使用的“列表项字段”。
    尽量对齐 /api/merchant/orders 的字段，便于前端直接渲染/过滤。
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

# 获取附近可加入的拼单
@bp.route('/api/group_orders/nearby', methods=['GET'])
@token_required
@user_required
def get_nearby_group_orders():
    user = g.current_user

    try:
        expire_stale_group_orders()
    except Exception as ex:
        print(f'[nearby] expire_stale_group_orders: {ex}')

    # 获取查询参数
    merchant_id = request.args.get('merchant_id', type=int)
    campus = request.args.get('campus')
    building = request.args.get('building')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    updated_since_str = request.args.get('updated_since') # 新增参数
    exclude_ids_str = request.args.get('exclude_ids') # 新增参数

    # 构建查询：0=拼单中（未满员），1=已满员待全员支付；两者均应出现在「可参与/待付款」列表中
    # 仅 status==0 会导致用户加最后一席变 status=1 后，首页 nearby 再也查不到该拼单
    query = GroupOrder.query.filter(
        GroupOrder.status.in_([0, 1]),
        GroupOrder.deadline > datetime.datetime.now(),  # 未过期
    )

    if merchant_id:
        query = query.filter_by(merchant_id=merchant_id)

    # 如果指定了校区或建筑物，通过地址关联查询
    if campus or building:
        query = query.join(Address, GroupOrder.address_id == Address.id)
        if campus:
            query = query.filter(Address.campus == campus)
        if building:
            query = query.filter(Address.building == building)

    # 添加 updated_since 过滤
    if updated_since_str:
        try:
            if 'T' in updated_since_str and 'Z' in updated_since_str:
                updated_since = datetime.datetime.fromisoformat(updated_since_str.replace('Z', '+00:00'))
            else:
                updated_since = datetime.datetime.fromtimestamp(float(updated_since_str))
            query = query.filter(GroupOrder.updated_at >= updated_since)
        except ValueError:
            return api_response(400, 'updated_since参数格式错误')

    # 添加 exclude_ids 过滤
    if exclude_ids_str:
        try:
            exclude_ids = [int(id_val) for id_val in exclude_ids_str.split(',')]
            if exclude_ids:
                query = query.filter(GroupOrder.id.notin_(exclude_ids))
        except ValueError:
            return api_response(400, 'exclude_ids参数格式错误，应为逗号分隔的数字')

    # 按截止时间升序排序
    query = query.order_by(GroupOrder.deadline)

    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    group_orders = pagination.items

    for go in group_orders:
        sync_group_order_status_with_participants(go)
    try:
        db.session.commit()
    except Exception as ex:
        db.session.rollback()
        print(f"[nearby] sync group status failed: {ex}")

    result = []
    for group_order in group_orders:
        # 计算剩余时间（秒）
        remaining_time = int((group_order.deadline - datetime.datetime.now()).total_seconds())
        if remaining_time < 0:
            remaining_time = 0

        # 当前参团席位数（以 DB 为准）
        current_persons = GroupOrderParticipant.query.filter_by(
            group_order_id=group_order.id
        ).count()
        paid_persons = count_group_paid_participants(group_order.id)
        can_join = (
            group_order.status == 0
            and current_persons < group_order.required_persons
            and group_order.deadline > datetime.datetime.now()
        )

        # 计算总价
        total_price = 0
        for participant in group_order.participants:
            for item in participant.items:
                total_price += item.price * item.quantity

        if group_order.status == 1:
            list_status_text = "已满员，待全员支付"
        elif current_persons < group_order.required_persons:
            list_status_text = f"差{group_order.required_persons - current_persons}人成团"
        else:
            list_status_text = "拼单中"

        result.append({
            'id': group_order.id,
            'merchant': {
                'id': group_order.merchant.id,
                'name': group_order.merchant.name,
                'logo': group_order.merchant.logo
            },
            'creator': {
                'id': group_order.creator.id,
                'nickname': group_order.creator.nickname,
                'avatar': group_order.creator.avatar
            },
            'current_persons': current_persons,
            'required_persons': group_order.required_persons,
            'paid_persons': paid_persons,
            'can_join': can_join,
            'delivery_address': group_order.address.address_detail,
            'deadline': group_order.deadline.strftime('%Y-%m-%d %H:%M:%S'),
            'status': group_order.status,
            'status_text': list_status_text,
            'remaining_time': remaining_time,
            'total_price': total_price,
            'main_item': None
        })

        # 处理商家logo
        merchant_logo = group_order.merchant.logo
        if merchant_logo and not merchant_logo.startswith(('http://', 'https://')):
            base_url = request.host_url.rstrip('/')
            processed_logo_url = f"{base_url}{merchant_logo if merchant_logo.startswith('/') else '/' + merchant_logo}"
        elif not merchant_logo:
            processed_logo_url = ""
        else: #已经是完整的URL
            processed_logo_url = merchant_logo
        result[-1]['merchant']['logo'] = processed_logo_url

        # 填充 main_item
        creator_participant = next((p for p in group_order.participants if p.is_creator), None)
        if creator_participant and creator_participant.items:
            creator_first_item = creator_participant.items[0]
            result[-1]['main_item'] = {
                "name": creator_first_item.food.name,
                "image_url": creator_first_item.food.image_url,
                "price": creator_first_item.price
            }

    return api_response(message='获取成功', data={
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'group_orders': result
    })

# 创建拼单
@bp.route('/api/group_orders', methods=['POST'])
@token_required
@user_required
def create_group_order():
    data = request.json
    if not data:
        return api_response(400, '缺少必要参数')

    # 验证必要字段
    required_fields = ['merchant_id', 'address_id', 'required_persons', 'deadline', 'items']
    for field in required_fields:
        if field not in data:
            return api_response(400, f'缺少必要字段: {field}')

    user = g.current_user
    merchant_id = data['merchant_id']
    address_id = data['address_id']
    required_persons = data['required_persons']
    deadline_str = data['deadline']
    items = data['items']
    note = data.get('note', '')

    # 验证地址是否存在
    address = Address.query.filter_by(id=address_id, user_id=user.id).first()
    if not address:
        return api_response(404, '地址不存在')

    # 解析截止时间
    try:
        deadline = datetime.datetime.strptime(deadline_str, '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return api_response(400, '截止时间格式错误，应为YYYY-MM-DD HH:MM:SS')

    # 验证截止时间是否在未来
    if deadline <= datetime.datetime.now():
        return api_response(400, '截止时间必须在未来')

    # 验证商品列表
    if not items or not isinstance(items, list):
        return api_response(400, '商品列表格式错误')

    # 生成分享码
    share_code = f"GROUP{uuid.uuid4().hex[:6].upper()}"

    # 创建拼单
    group_order = GroupOrder(
        share_code=share_code,
        merchant_id=merchant_id,
        creator_id=user.id,
        address_id=address_id,
        required_persons=required_persons,
        deadline=deadline,
        status=0,  # 拼单中
        note=note
    )
    db.session.add(group_order)
    db.session.flush()  # 获取group_order.id

    # 创建参与者（创建者自己）
    participant = GroupOrderParticipant(
        group_order_id=group_order.id,
        user_id=user.id,
        is_creator=True
    )
    db.session.add(participant)
    db.session.flush()  # 获取participant.id

    # 添加商品
    for item_data in items:
        food_id = item_data.get('food_id')
        quantity = item_data.get('quantity', 1)

        # 验证商品
        food = FoodItem.query.filter_by(id=food_id, merchant_id=merchant_id, status=1).first()
        if not food:
            db.session.rollback()
            return api_response(404, f'商品ID {food_id} 不存在或已下架')

        # 添加拼单项
        group_order_item = GroupOrderItem(
            participant_id=participant.id,
            food_id=food_id,
            quantity=quantity,
            price=food.price  # 记录下单时的价格
        )
        db.session.add(group_order_item)

    db.session.commit()

    return api_response(message='创建成功', data={
        'group_order_id': group_order.id,
        'merchant': {
            'id': merchant_id,
            'name': group_order.merchant.name
        },
        'status': group_order.status,
        'status_text': '拼单中',
        'deadline': deadline.strftime('%Y-%m-%d %H:%M:%S'),
        'share_code': share_code,
        'current_persons': 1,
        'required_persons': required_persons
    })

# 将拼单转换为订单（内部函数）
def convert_group_order_to_orders(group_order):
    """
    将「已满员且全员已付」的拼单转为正式订单（由 try_finalize 调用；不在 join 时调用）。

    Args:
        group_order: status==1 且参与者均已支付的拼单

    Returns:
        list[Order]: 本次转换/重建后影响到的订单列表；失败返回空列表
    """
    try:
        # 检查拼单状态
        if group_order.status != 1:  # 只有已满员的拼单可以转换
            return []

        # 必须用 DB 查询参与者：支付接口里已 commit 后，relationship 集合可能过期/为空，
        # 若仍用 group_order.participants 会导致 orders_touched=[]、finalize 回滚且无商家推送。
        participants = (
            GroupOrderParticipant.query.filter_by(group_order_id=group_order.id)
            .order_by(GroupOrderParticipant.id)
            .all()
        )
        n_part = len(participants)
        if n_part == 0:
            return []

        orders_touched = []
        # 拼单满员一次性转换：统一写入支付/入队时间（UTC），避免复用「先发起的待支付订单」时 created_at 过旧，
        # 导致商家端按 created_at 排序、今日统计都看不到新单。
        batch_now = datetime.datetime.utcnow()

        # 为每个参与者创建订单
        for participant in participants:
            group_items = GroupOrderItem.query.filter_by(participant_id=participant.id).all()
            if not group_items:
                return []

            # 计算总价和配送费
            total_price = 0
            delivery_fee = group_order.merchant.delivery_fee / n_part  # 平均分配配送费

            # 若该参与者已存在订单则复用（按席位），避免重复创建；否则新建
            existing_order = get_order_for_group_participant(participant)

            if existing_order:
                order = existing_order
                order.group_order_participant_id = participant.id
                order.address_id = group_order.address_id
                order.delivery_fee = delivery_fee
                order.remark = group_order.note
            else:
                order_no = f"GROUP{datetime.datetime.now().strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}"
                order = Order(
                    order_no=order_no,
                    user_id=participant.user_id,
                    merchant_id=group_order.merchant_id,
                    group_order_id=group_order.id,
                    group_order_participant_id=participant.id,
                    address_id=group_order.address_id,  # 使用拼单的地址
                    status=1,  # 直接设为待接单状态
                    total_price=0,  # 临时值，后面更新
                    delivery_fee=delivery_fee,
                    remark=group_order.note,
                    paid_at=batch_now
                )
                db.session.add(order)
                db.session.flush()  # 获取order.id

            # 重建订单项（从拼单项中获取），避免空订单/重复订单项
            db.session.query(OrderItem).filter_by(order_id=order.id).delete()
            for group_item in group_items:
                # 添加订单项
                order_item = OrderItem(
                    order_id=order.id,
                    food_id=group_item.food_id,
                    food_name=group_item.food.name,
                    food_image=group_item.food.image_url,
                    price=group_item.price,
                    quantity=group_item.quantity
                )
                db.session.add(order_item)

                # 累计总价
                total_price += group_item.price * group_item.quantity

            # 更新订单总价
            order.total_price = total_price + delivery_fee

            # 保证状态与支付时间一致；满员转换时统一刷新 paid_at，与 batch_now 对齐
            order.status = 1
            order.paid_at = batch_now

            # 添加订单创建时间线记录
            timeline1 = OrderTimeline(
                order_id=order.id,
                status='created',
                description='拼单成团：创建正式订单'
            )
            db.session.add(timeline1)

            # 添加支付时间线记录
            timeline2 = OrderTimeline(
                order_id=order.id,
                status='paid',
                description='拼单成团：全员已付，同步入队'
            )
            db.session.add(timeline2)

            orders_touched.append(order)

        # 更新拼单状态
        group_order.status = 2  # 已完成

        return orders_touched
    except Exception as e:
        print(f"转换拼单为订单时出错: {e}")
        db.session.rollback()
        return []


def all_participants_have_paid(group_order):
    """每位参与者均有已支付订单（status>=1），且人数不少于成团人数。"""
    pc = GroupOrderParticipant.query.filter_by(group_order_id=group_order.id).count()
    if pc < group_order.required_persons:
        return False
    participants = GroupOrderParticipant.query.filter_by(
        group_order_id=group_order.id
    ).all()
    for p in participants:
        o = get_order_for_group_participant(p)
        if not o or o.status < 1:
            return False
    return True


def try_finalize_group_order_when_ready(group_order_id):
    """
    满员且全员已支付后，将拼单转为正式订单（status 2）并通知商家。
    典型调用：某位成员支付成功后的支付接口末尾。
    返回 True 表示已 commit 并已向商家推送 order_created。
    """
    go = GroupOrder.query.get(group_order_id)
    if not go or go.status >= 2:
        return False
    if GroupOrderParticipant.query.filter_by(group_order_id=group_order_id).count() < go.required_persons:
        return False
    if not all_participants_have_paid(go):
        return False

    if go.status == 0:
        go.status = 1
        db.session.flush()

    db.session.refresh(go)
    merchant_id_notify = go.merchant_id

    orders_touched = convert_group_order_to_orders(go)
    if not orders_touched:
        db.session.rollback()
        return False

    db.session.commit()
    for o in orders_touched:
        order_fresh = Order.query.filter_by(id=o.id).first()
        if not order_fresh:
            continue
        try:
            notify_merchant(
                merchant_id_notify,
                "order_created",
                {"order": serialize_order_for_merchant_ws(order_fresh)},
            )
        except Exception as ex:
            print(f"notify_merchant order_created 失败 order_id={o.id}: {ex}")
    try:
        notify_merchant(
            merchant_id_notify,
            "order_stats_changed",
            {"reason": "group_finalize", "group_order_id": group_order_id},
        )
    except Exception as ex:
        print(f"notify_merchant order_stats_changed 失败: {ex}")
    return True


# 加入拼单
@bp.route('/api/group_orders/<int:group_order_id>/join', methods=['POST'])
@token_required
@user_required
def join_group_order(group_order_id):
    data = request.json
    if not data or 'items' not in data or not isinstance(data['items'], list):
        return api_response(400, '缺少必要参数')

    user = g.current_user
    items = data['items']

    # 防呆：拼单加入必须至少携带一个商品，否则会生成空订单（商家端显示0元无商品）
    if not items or len(items) == 0:
        return api_response(400, '加入拼单必须包含至少一个商品')

    # 查找拼单
    group_order = GroupOrder.query.get(group_order_id)
    if not group_order:
        return api_response(404, '拼单不存在')

    sync_group_order_status_with_participants(group_order)

    # 检查拼单状态（0/1 均可参团，1 仅在人满待支付且计数异常时已由 sync 回落）
    if group_order.status not in [0, 1]:
        return api_response(400, '该拼单已结束或已取消')

    # 有效截止：min(用户截止时间, 发起时间 + 系统配置超时窗口)
    eff = group_order_effective_expiry_at(
        group_order, get_group_order_timeout_hours()
    )
    if datetime.datetime.now() > eff:
        return api_response(400, '该拼单已超过有效时间，无法加入')

    # 检查是否已满员（必须用 DB 计数，勿用 len(participants)：新 participant flush 后未必出现在集合中，会误判未满员导致 status 一直为 0、不 convert）
    if GroupOrderParticipant.query.filter_by(group_order_id=group_order_id).count() >= group_order.required_persons:
        return api_response(400, '该拼单已满员')

    # 允许同一用户占多个席位（含发起人再占一席），便于单账号联调；总人数仍受 required_persons 限制

    # 创建参与者
    participant = GroupOrderParticipant(
        group_order_id=group_order_id,
        user_id=user.id,
        is_creator=False
    )
    db.session.add(participant)
    db.session.flush()  # 获取participant.id

    # 添加商品
    for idx, item_data in enumerate(items):
        if not isinstance(item_data, dict):
            return api_response(400, f'items[{idx}] 格式错误')

        food_id = item_data.get('food_id')
        if food_id is None:
            return api_response(400, f'items[{idx}] 缺少 food_id')

        quantity = item_data.get('quantity', 1)
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            return api_response(400, f'items[{idx}] 的 quantity 非法')
        if quantity <= 0:
            return api_response(400, f'items[{idx}] 的 quantity 必须大于0')

        # 验证商品
        food = FoodItem.query.filter_by(id=food_id, merchant_id=group_order.merchant_id, status=1).first()
        if not food:
            db.session.rollback()
            return api_response(404, f'商品ID {food_id} 不存在或已下架')

        # 添加拼单项
        group_order_item = GroupOrderItem(
            participant_id=participant.id,
            food_id=food_id,
            quantity=quantity,
            price=food.price  # 记录下单时的价格
        )
        db.session.add(group_order_item)

    # 已满员判断必须以数据库为准（同上，避免 ORM 集合未同步导致「DB 已 2 人仍认为未满」）
    current_persons = GroupOrderParticipant.query.filter_by(group_order_id=group_order_id).count()
    is_full = current_persons >= group_order.required_persons

    if is_full:
        # 人满仅标记满员；全员支付成功后在支付接口里 try_finalize 再 convert + 推商家
        group_order.status = 1

    db.session.commit()

    if is_full:
        return api_response(
            message='加入成功，拼单已满员，请全员完成支付后商家即可接单',
            data={
                'group_order_id': group_order_id,
                'participant_id': participant.id,
                'status': group_order.status,
                'status_text': '已满员，待全员支付',
                'current_persons': current_persons,
                'required_persons': group_order.required_persons,
                'is_full': is_full,
            },
        )

    return api_response(message='加入成功', data={
        'group_order_id': group_order_id,
        'participant_id': participant.id,
        'status': group_order.status,
        'status_text': '拼单中',
        'current_persons': current_persons,
        'required_persons': group_order.required_persons,
        'is_full': is_full
    })

# 根据分享码加入拼单
@bp.route('/api/group_orders/join_by_code', methods=['POST'])
@token_required
@user_required
def join_group_order_by_code():
    data = request.json
    if not data or 'share_code' not in data or 'items' not in data:
        return api_response(400, '缺少必要参数')

    share_code = data['share_code']

    # 查找拼单
    group_order = GroupOrder.query.filter_by(share_code=share_code).first()
    if not group_order:
        return api_response(404, '拼单不存在或分享码错误')

    # 调用加入拼单的逻辑
    return join_group_order(group_order.id)

# 获取拼单详情
@bp.route('/api/group_orders/<int:group_order_id>', methods=['GET'])
@token_required
@user_required
def get_group_order_detail(group_order_id):
    # 查找拼单
    group_order = GroupOrder.query.get(group_order_id)
    if not group_order:
        return api_response(404, '拼单不存在')

    # 计算剩余时间（秒）
    remaining_time = int((group_order.deadline - datetime.datetime.now()).total_seconds())
    if remaining_time < 0:
        remaining_time = 0

    # 全团菜品小计（各席位所选商品金额之和，不含配送费）
    total_price = 0

    participant_rows = (
        GroupOrderParticipant.query.filter_by(group_order_id=group_order.id)
        .order_by(GroupOrderParticipant.id)
        .all()
    )
    current_persons = len(participant_rows)
    merchant_delivery = float(group_order.merchant.delivery_fee or 0)
    n = max(current_persons, 1)
    per_person_delivery = merchant_delivery / n

    # 构建参与者列表（DB 顺序稳定；含 participant_id 供多席位区分）
    participants_data = []
    for participant in participant_rows:
        items_data = []
        participant_total = 0

        for item in participant.items:
            subtotal = item.price * item.quantity
            participant_total += subtotal
            total_price += subtotal

            items_data.append({
                'food_id': item.food_id,
                'food_name': item.food.name,
                'food_image': item.food.image_url,
                'price': item.price,
                'quantity': item.quantity,
                'subtotal': subtotal
            })

        o = get_order_for_group_participant(participant)
        # 与支付下单一致：每席订单的 delivery_fee = 商家配送费 / 当前参团人数
        est_pay = round(float(participant_total) + float(per_person_delivery), 2)
        participants_data.append({
            'participant_id': participant.id,
            'user_id': participant.user_id,
            'nickname': participant.user.nickname,
            'avatar': participant.user.avatar,
            'is_creator': participant.is_creator,
            'is_paid': bool(o and o.status >= 1),
            'items': items_data,
            'total_price': participant_total,
            'estimated_pay': est_pay,
        })

    uid = g.current_user.id
    my_rows = [p for p in participant_rows if p.user_id == uid]
    if not my_rows:
        user_role_in_group = 'none'
    elif any(p.is_creator for p in my_rows):
        user_role_in_group = 'creator'
    else:
        user_role_in_group = 'participant'

    can_join_more = group_order.status == 0 and current_persons < group_order.required_persons
    has_my_unpaid_slot = user_has_unpaid_group_slot(uid, group_order)

    my_goods_subtotal = sum(
        pd['total_price'] for pd in participants_data if pd['user_id'] == uid
    )
    my_next_unpaid_estimated_pay = None
    for pd in participants_data:
        if pd['user_id'] == uid and not pd['is_paid']:
            my_next_unpaid_estimated_pay = pd['estimated_pay']
            break

    return api_response(message='获取成功', data={
        'id': group_order.id,
        'share_code': group_order.share_code,
        'merchant': {
            'id': group_order.merchant.id,
            'name': group_order.merchant.name,
            'logo': group_order.merchant.logo
        },
        'creator': {
            'id': group_order.creator.id,
            'nickname': group_order.creator.nickname,
            'avatar': group_order.creator.avatar
        },
        'current_persons': current_persons,
        'required_persons': group_order.required_persons,
        'delivery_address': group_order.address.address_detail,
        'deadline': group_order.deadline.strftime('%Y-%m-%d %H:%M:%S'),
        'status': group_order.status,
        'status_text': (
            '拼单中'
            if group_order.status == 0
            else '已满员，待全员支付'
            if group_order.status == 1
            else '已完成'
            if group_order.status == 2
            else '已取消'
        ),
        'remaining_time': remaining_time,
        # total_price：全团「菜品」小计之和（非单人价、不含配送费）；旧前端误用作拼单价易歧义
        'total_price': total_price,
        'group_goods_subtotal': total_price,
        'merchant_delivery_fee': merchant_delivery,
        'delivery_fee_per_person': round(per_person_delivery, 2),
        'my_goods_subtotal': round(float(my_goods_subtotal), 2),
        'my_next_unpaid_estimated_pay': my_next_unpaid_estimated_pay,
        'participants': participants_data,
        'user_role_in_group': user_role_in_group,
        'can_join_more': can_join_more,
        'has_my_unpaid_slot': has_my_unpaid_slot,
    })

# 取消拼单
@bp.route('/api/group_orders/<int:group_order_id>/cancel', methods=['POST'])
@token_required
@user_required
def cancel_group_order(group_order_id):
    user = g.current_user

    # 查找拼单
    group_order = GroupOrder.query.get(group_order_id)
    if not group_order:
        return api_response(404, '拼单不存在')

    # 检查是否为创建者
    if group_order.creator_id != user.id:
        return api_response(403, '只有拼单创建者可以取消拼单')

    # 检查拼单状态
    if group_order.status not in [0, 1]:  # 只有拼单中或已满员的拼单可以取消
        return api_response(400, '该拼单已完成或已取消，无法取消')

    # 未成团（含「待全员支付」）：允许团长整单关闭。拼单支付当前为模拟，会产生 status>=1 的子订单；
    # 若仅以「是否已付」拦截会与「未真实付款但已点确认支付」的体验矛盾，故按 group_order_id 清掉关联单。
    try:
        linked_orders = Order.query.filter_by(group_order_id=group_order_id).all()
        for o in linked_orders:
            db.session.query(OrderRating).filter_by(order_id=o.id).delete()
            db.session.query(OrderItem).filter_by(order_id=o.id).delete()
            db.session.query(OrderTimeline).filter_by(order_id=o.id).delete()
            db.session.delete(o)

        participant_rows = (
            GroupOrderParticipant.query.filter_by(group_order_id=group_order_id)
            .order_by(GroupOrderParticipant.id)
            .all()
        )
        for p in participant_rows:
            for it in list(p.items):
                db.session.delete(it)
            db.session.delete(p)

        group_order.status = 3  # 已取消
        db.session.commit()
    except Exception as ex:
        db.session.rollback()
        print(f'cancel_group_order rollback: {ex}')
        return api_response(500, '取消拼单失败，请稍后重试')

    return api_response(message='取消成功', data={
        'group_order_id': group_order_id,
        'status': group_order.status,
        'status_text': '已取消'
    })

# 退出拼单
@bp.route('/api/group_orders/<int:group_order_id>/quit', methods=['POST'])
@token_required
@user_required
def quit_group_order(group_order_id):
    user = g.current_user

    # 查找拼单
    group_order = GroupOrder.query.get(group_order_id)
    if not group_order:
        return api_response(404, '拼单不存在')

    # 检查是否为创建者
    if group_order.creator_id == user.id:
        return api_response(400, '拼单创建者不能退出拼单，请使用取消拼单功能')

    # 查找参与者
    participant = GroupOrderParticipant.query.filter_by(
        group_order_id=group_order_id,
        user_id=user.id
    ).first()

    if not participant:
        return api_response(404, '您未加入该拼单')

    # 检查拼单状态
    if group_order.status not in [0, 1]:  # 只有拼单中或已满员的拼单可以退出
        return api_response(400, '该拼单已完成或已取消，无法退出')

    # 删除参与者及其商品
    db.session.delete(participant)

    # 如果拼单状态为已满员，更新为拼单中
    if group_order.status == 1:
        group_order.status = 0

    db.session.commit()

    # 重新计算当前人数
    current_persons = len(GroupOrderParticipant.query.filter_by(group_order_id=group_order_id).all())

    return api_response(message='退出成功', data={
        'group_order_id': group_order_id,
        'current_persons': current_persons,
        'required_persons': group_order.required_persons
    })


@bp.route('/api/group_orders/<int:group_order_id>/abandon_unpaid', methods=['POST'])
@token_required
@user_required
def abandon_unpaid_group_slot(group_order_id):
    """
    用户进入支付页后未成功支付即离开（小程序 onUnload），视为放弃该席位。
    删除未支付参与记录并同步拼单状态，空团则标记已取消。
    """
    data = request.json or {}
    user = g.current_user
    group_order = GroupOrder.query.get(group_order_id)
    if not group_order:
        return api_response(404, '拼单不存在')
    if group_order.status not in [0, 1]:
        return api_response(400, '该拼单已结束或已取消')

    pid_hint = data.get('participant_id') or data.get('group_order_participant_id')
    rows = (
        GroupOrderParticipant.query.filter_by(
            group_order_id=group_order_id, user_id=user.id
        )
        .order_by(GroupOrderParticipant.id)
        .all()
    )
    if not rows:
        return api_response(404, '您未加入该拼单')

    participant = None
    if pid_hint is not None:
        try:
            pid_int = int(pid_hint)
        except (TypeError, ValueError):
            return api_response(400, 'participant_id 无效')
        for p in rows:
            if p.id == pid_int:
                participant = p
                break
        if not participant:
            return api_response(404, '未找到该拼单席位')
    else:
        for p in rows:
            o = get_order_for_group_participant(p)
            if o is None or o.status == 0:
                participant = p
                break
        if not participant:
            return api_response(400, '没有待支付的拼单席位')

    o = get_order_for_group_participant(participant)
    if o and o.status >= 1:
        return api_response(400, '该席位已支付，无法放弃')

    # 仅当存在「其他用户」的参团席位时禁止团长从支付页放弃（同账号多席可放弃单席）
    if participant.is_creator:
        other_users = (
            GroupOrderParticipant.query.filter_by(group_order_id=group_order_id)
            .filter(GroupOrderParticipant.user_id != user.id)
            .count()
        )
        if other_users > 0:
            return api_response(
                400,
                '您是团长且仍有其他成员参团，请从拼单详情使用「取消订单」',
            )

    db.session.delete(participant)
    db.session.flush()
    remaining = GroupOrderParticipant.query.filter_by(
        group_order_id=group_order_id
    ).count()
    if remaining == 0:
        group_order.status = 3
    else:
        sync_group_order_status_with_participants(group_order)
    db.session.commit()

    return api_response(message='已放弃未支付的参团席位', data={
        'group_order_id': group_order_id,
        'status': group_order.status,
        'current_persons': remaining,
        'required_persons': group_order.required_persons,
    })


# 新增：轻量级拼单状态查询接口
@bp.route('/api/group_orders/status_updates', methods=['GET'])
@token_required
@user_required
def get_group_order_status_updates():
    since_timestamp_str = request.args.get('since_timestamp')
    ids_str = request.args.get('ids')

    query = GroupOrder.query

    if since_timestamp_str:
        try:
            # 假设since_timestamp是ISO格式字符串，例如 '2023-01-01T12:00:00Z'
            # 或者是一个Unix时间戳 (整数/浮点数)
            if 'T' in since_timestamp_str and 'Z' in since_timestamp_str:
                since_timestamp = datetime.datetime.fromisoformat(since_timestamp_str.replace('Z', '+00:00'))
            else:
                since_timestamp = datetime.datetime.fromtimestamp(float(since_timestamp_str))
            query = query.filter(GroupOrder.updated_at >= since_timestamp)
        except ValueError:
            return api_response(400, 'since_timestamp格式错误')

    if ids_str:
        try:
            ids = [int(id_val) for id_val in ids_str.split(',')]
            if ids:
                query = query.filter(GroupOrder.id.in_(ids))
        except ValueError:
            return api_response(400, 'ids参数格式错误，应为逗号分隔的数字')

    # 只查询状态可能发生变化的拼单，例如拼单中或已满员但未最终处理的
    # 这里简化为查询所有符合条件的，具体业务逻辑可调整
    # query = query.filter(GroupOrder.status.in_([0, 1])) # 0:拼单中, 1:已满员/拼单成功

    updated_orders_db = query.all()

    updated_orders_response = []
    for group_order in updated_orders_db:
        current_persons = len(group_order.participants)
        remaining_time = 0
        if group_order.deadline > datetime.datetime.now():
            remaining_time = int((group_order.deadline - datetime.datetime.now()).total_seconds())

        status_text = "未知"
        if group_order.status == 0: # 拼单中
            status_text = f"差{group_order.required_persons - current_persons}人成团" if current_persons < group_order.required_persons else "拼单中"
        elif group_order.status == 1: # 已满员/拼单成功
            status_text = "拼单成功"
        elif group_order.status == 2: # 已完成 (通常不会在此接口查询)
            status_text = "已完成"
        elif group_order.status == 3: # 已取消
            status_text = "已取消"

        updated_orders_response.append({
            'id': group_order.id,
            'current_persons': current_persons,
            'required_persons': group_order.required_persons,
            'status': group_order.status,
            'status_text': status_text,
            'remaining_time': remaining_time
        })

    return api_response(message='获取成功', data={'updated_orders': updated_orders_response})


# 新增：获取用户相关的"拼单中"（未成团）订单列表
@bp.route('/api/user/group_orders/pending', methods=['GET'])
@token_required
@user_required
def get_my_pending_group_orders():
    current_user_id = g.current_user.id
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    try:
        # 拼单中(0) 与 已满员待全员支付(1)；已成团转单(2+) 不在此列表
        query = GroupOrder.query.join(
            GroupOrderParticipant, GroupOrder.id == GroupOrderParticipant.group_order_id
        ).filter(
            GroupOrder.status.in_([0, 1]),
            or_(
                GroupOrder.creator_id == current_user_id,
                GroupOrderParticipant.user_id == current_user_id
            )
        ).distinct(GroupOrder.id).order_by(desc(GroupOrder.created_at))

        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        group_orders_page = pagination.items

        result_data = []
        for group_order in group_orders_page:
            # 补救：仅把「DB 已满员但 status 仍为 0」修正为 1，不在 GET 里做 convert
            if group_order.status == 0:
                pc = GroupOrderParticipant.query.filter_by(group_order_id=group_order.id).count()
                if pc >= group_order.required_persons:
                    group_order.status = 1
                    db.session.commit()
                    group_order = GroupOrder.query.get(group_order.id)
            if not group_order or group_order.status >= 2:
                continue

            creator_participant = next((p for p in group_order.participants if p.is_creator), None)
            first_item_data = None
            if creator_participant and creator_participant.items:
                # 获取创建者的第一个商品作为代表
                creator_first_item = creator_participant.items[0]
                first_item_data = {
                    "food_id": creator_first_item.food_id,
                    "food_name": creator_first_item.food.name, # Assuming food relationship is loaded
                    "food_image": creator_first_item.food.image_url,
                    "price": creator_first_item.price,
                    "quantity": creator_first_item.quantity
                }

            user_role = 'creator' if group_order.creator_id == current_user_id else 'participant'

            if group_order.status == 0:
                if group_order.current_persons < group_order.required_persons:
                    status_text = f"差{group_order.required_persons - group_order.current_persons}人成团"
                else:
                    status_text = "拼单中"
            elif group_order.status == 1:
                status_text = "已满员，待全员支付"
            else:
                status_text = "未知状态"

            result_data.append({
                "id": group_order.id,
                "merchant": {
                    "id": group_order.merchant.id,
                    "name": group_order.merchant.name,
                    "logo": group_order.merchant.logo
                },
                "creator": {
                    "id": group_order.creator.id,
                    "nickname": group_order.creator.nickname,
                    "avatar": group_order.creator.avatar
                },
                "current_persons": group_order.current_persons,
                "required_persons": group_order.required_persons,
                "deadline": group_order.deadline.isoformat() + "Z" if group_order.deadline else None,
                "status": group_order.status,
                "status_text": status_text,
                "note": group_order.note,
                "items": [first_item_data] if first_item_data else [], # Frontend expects an array
                "user_role_in_group": user_role,
                "created_at": group_order.created_at.isoformat() + "Z" if group_order.created_at else None
            })

        return api_response(code=200, message="获取成功", data={
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
            "group_orders": result_data
        })

    except Exception as e:
        print(f"Error in get_my_pending_group_orders: {e}")
        # Consider logging the error more formally
        # from flask import current_app
        # current_app.logger.error(f"Error in get_my_pending_group_orders: {e}", exc_info=True)
        return api_response(code=500, message="获取拼单列表失败，服务器内部错误")