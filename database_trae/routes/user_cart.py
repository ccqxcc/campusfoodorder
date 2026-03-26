# 用户购物车API路由

from flask import Blueprint, request, g, jsonify

from auth import api_response, token_required, user_required
from extensions import db
from models import CartItem, FoodItem, Merchant

bp = Blueprint("user_cart", __name__)
from sqlalchemy import func

# 获取购物车
@bp.route('/api/cart', methods=['GET'])
@token_required
@user_required
def get_cart():
    user = g.current_user
    
    # 获取用户的购物车项
    cart_items = CartItem.query.filter_by(user_id=user.id).all()
    
    # 如果购物车为空
    if not cart_items:
        return api_response(message='购物车为空', data={
            'merchant': None,
            'items': [],
            'total_price': 0,
            'total_quantity': 0
        })
    
    # 获取商家信息（假设一个用户的购物车只能有一个商家的商品）
    merchant_id = cart_items[0].merchant_id
    merchant = Merchant.query.get(merchant_id)
    
    # 构建响应数据
    items = []
    total_price = 0
    total_quantity = 0
    
    for item in cart_items:
        food = item.food
        subtotal = food.price * item.quantity
        
        items.append({
            'id': item.id,
            'food_id': food.id,
            'food_name': food.name,
            'food_image': food.image_url,
            'price': food.price,
            'quantity': item.quantity,
            'subtotal': subtotal
        })
        
        total_price += subtotal
        total_quantity += item.quantity
    
    return api_response(message='获取成功', data={
        'merchant': {
            'id': merchant.id,
            'name': merchant.name,
            'logo': merchant.logo,
            'min_price': merchant.min_price,
            'delivery_fee': merchant.delivery_fee
        },
        'items': items,
        'total_price': total_price,
        'total_quantity': total_quantity
    })

# 添加商品到购物车
@bp.route('/api/cart/items', methods=['POST'])
@token_required
@user_required
def add_to_cart():
    data = request.json
    if not data:
        return api_response(400, '缺少必要参数')
    
    # 验证必要字段
    required_fields = ['merchant_id', 'food_id', 'quantity']
    for field in required_fields:
        if field not in data:
            return api_response(400, f'缺少必要字段: {field}')
    
    user = g.current_user
    merchant_id = data['merchant_id']
    food_id = data['food_id']
    quantity = data['quantity']
    
    # 验证商品是否存在
    food = FoodItem.query.filter_by(id=food_id, merchant_id=merchant_id, status=1).first()
    if not food:
        return api_response(404, '商品不存在或已下架')
    
    # 检查用户购物车是否已有其他商家的商品
    existing_cart_item = CartItem.query.filter_by(user_id=user.id).first()
    if existing_cart_item and existing_cart_item.merchant_id != merchant_id:
        return api_response(400, '购物车中已有其他商家的商品，请先清空购物车')
    
    # 检查是否已在购物车中
    cart_item = CartItem.query.filter_by(user_id=user.id, food_id=food_id).first()
    
    if cart_item:
        # 更新数量
        cart_item.quantity += quantity
    else:
        # 添加新项
        cart_item = CartItem(
            user_id=user.id,
            merchant_id=merchant_id,
            food_id=food_id,
            quantity=quantity
        )
        db.session.add(cart_item)
    
    db.session.commit()
    
    # 计算购物车总价和总数量
    total_price = db.session.query(func.sum(CartItem.quantity * FoodItem.price)).join(
        FoodItem, CartItem.food_id == FoodItem.id
    ).filter(CartItem.user_id == user.id).scalar() or 0
    
    total_quantity = db.session.query(func.sum(CartItem.quantity)).filter(
        CartItem.user_id == user.id
    ).scalar() or 0
    
    return api_response(message='添加成功', data={
        'cart_item': {
            'id': cart_item.id,
            'food_id': food.id,
            'food_name': food.name,
            'food_image': food.image_url,
            'price': food.price,
            'quantity': cart_item.quantity,
            'subtotal': food.price * cart_item.quantity
        },
        'total_price': total_price,
        'total_quantity': total_quantity
    })

# 更新购物车商品数量
@bp.route('/api/cart/items/<int:cart_item_id>', methods=['PUT'])
@token_required
@user_required
def update_cart_item(cart_item_id):
    data = request.json
    if not data or 'quantity' not in data:
        return api_response(400, '缺少必要参数')
    
    user = g.current_user
    quantity = data['quantity']
    
    # 验证数量
    if quantity <= 0:
        return api_response(400, '商品数量必须大于0')
    
    # 查找购物车项
    cart_item = CartItem.query.filter_by(id=cart_item_id, user_id=user.id).first()
    if not cart_item:
        return api_response(404, '购物车项不存在')
    
    # 更新数量
    cart_item.quantity = quantity
    db.session.commit()
    
    # 计算购物车总价和总数量
    total_price = db.session.query(func.sum(CartItem.quantity * FoodItem.price)).join(
        FoodItem, CartItem.food_id == FoodItem.id
    ).filter(CartItem.user_id == user.id).scalar() or 0
    
    total_quantity = db.session.query(func.sum(CartItem.quantity)).filter(
        CartItem.user_id == user.id
    ).scalar() or 0
    
    food = cart_item.food
    
    return api_response(message='更新成功', data={
        'cart_item': {
            'id': cart_item.id,
            'food_id': food.id,
            'food_name': food.name,
            'food_image': food.image_url,
            'price': food.price,
            'quantity': cart_item.quantity,
            'subtotal': food.price * cart_item.quantity
        },
        'total_price': total_price,
        'total_quantity': total_quantity
    })

# 删除购物车商品
@bp.route('/api/cart/items/<int:cart_item_id>', methods=['DELETE'])
@token_required
@user_required
def delete_cart_item(cart_item_id):
    user = g.current_user
    
    # 查找购物车项
    cart_item = CartItem.query.filter_by(id=cart_item_id, user_id=user.id).first()
    if not cart_item:
        return api_response(404, '购物车项不存在')
    
    # 删除购物车项
    db.session.delete(cart_item)
    db.session.commit()
    
    # 计算购物车总价和总数量
    total_price = db.session.query(func.sum(CartItem.quantity * FoodItem.price)).join(
        FoodItem, CartItem.food_id == FoodItem.id
    ).filter(CartItem.user_id == user.id).scalar() or 0
    
    total_quantity = db.session.query(func.sum(CartItem.quantity)).filter(
        CartItem.user_id == user.id
    ).scalar() or 0
    
    return api_response(message='删除成功', data={
        'total_price': total_price,
        'total_quantity': total_quantity
    })

# 清空购物车
@bp.route('/api/cart/clear', methods=['POST'])
@token_required
@user_required
def clear_cart():
    user = g.current_user
    
    # 删除用户的所有购物车项
    CartItem.query.filter_by(user_id=user.id).delete()
    db.session.commit()
    
    return api_response(message='清空成功', data={
        'total_price': 0,
        'total_quantity': 0
    })