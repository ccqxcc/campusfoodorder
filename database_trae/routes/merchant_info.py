# 商家信息管理API路由

from flask import Blueprint, request, g, jsonify

from auth import api_response, merchant_required, token_required
from extensions import db
from models import Merchant

bp = Blueprint("merchant_info", __name__)

# 获取商家信息
@bp.route('/api/merchant/info', methods=['GET'])
@token_required
@merchant_required
def get_merchant_info():
    merchant = g.current_user
    
    logo_url = merchant.logo
    if logo_url and not logo_url.startswith(('http://', 'https://')):
        base_url = request.host_url.rstrip('/')
        logo_url = f"{base_url}{logo_url if logo_url.startswith('/') else '/' + logo_url}"
    elif not logo_url: # Handles None or empty string from DB
        logo_url = "" # Return empty string if no logo

    bal = float(getattr(merchant, "balance", 0) or 0)

    return api_response(message='获取成功', data={
        'id': merchant.id,
        'name': merchant.name,
        'logo': logo_url, # 使用处理后的 logo_url
        'description': merchant.description,
        'address': merchant.address,
        'phone': merchant.phone,
        'business_hours': merchant.business_hours,
        'status': merchant.status,
        'min_price': merchant.min_price,
        'delivery_fee': merchant.delivery_fee,
        'category': merchant.category,
        'balance': bal,
        'created_at': merchant.created_at.strftime('%Y-%m-%d %H:%M:%S')
    })

# 更新商家信息
@bp.route('/api/merchant/info', methods=['PUT'])
@token_required
@merchant_required
def update_merchant_info():
    data = request.json
    merchant = g.current_user
    
    # 更新商家信息
    if 'name' in data:
        merchant.name = data['name']
    if 'logo' in data:
        merchant.logo = data['logo']
    if 'description' in data:
        merchant.description = data['description']
    if 'address' in data:
        merchant.address = data['address']
    if 'phone' in data:
        merchant.phone = data['phone']
    if 'business_hours' in data:
        merchant.business_hours = data['business_hours']
    if 'min_price' in data:
        merchant.min_price = data['min_price']
    if 'delivery_fee' in data:
        merchant.delivery_fee = data['delivery_fee']
    if 'category' in data:
        merchant.category = data['category']
    if 'status' in data:
        new_status = data['status']
        if new_status in [0, 1]:  # 确保状态值有效
            merchant.status = new_status
        else:
            # 可以选择返回错误或忽略无效状态
            pass # 或者 return api_response(400, '无效的状态值')
    
    db.session.commit()
    
    return api_response(message='更新成功', data={
        'id': merchant.id,
        'name': merchant.name,
        'logo': merchant.logo,
        'description': merchant.description,
        'address': merchant.address,
        'phone': merchant.phone,
        'business_hours': merchant.business_hours,
        'status': merchant.status
    })