# 用户地址管理API路由

from flask import Blueprint, request, g, jsonify

from auth import api_response, token_required, user_required
from extensions import db
from models import Address

bp = Blueprint("user_address", __name__)

# 获取地址列表
@bp.route('/api/user/addresses', methods=['GET'])
@token_required
@user_required
def get_user_addresses():
    user = g.current_user
    addresses = Address.query.filter_by(user_id=user.id).all()
    
    result = []
    for address in addresses:
        result.append({
            'id': address.id,
            'name': address.name,
            'phone': address.phone,
            'gender': address.gender,
            'campus': address.campus,
            'building': address.building,
            'room': address.room,
            'address_detail': address.address_detail,
            'is_default': address.is_default
        })
    
    return api_response(message='获取成功', data=result)

# 添加地址
@bp.route('/api/user/addresses', methods=['POST'])
@token_required
@user_required
def add_user_address():
    data = request.json
    if not data:
        return api_response(400, '缺少必要参数')
    
    # 验证必要字段
    required_fields = ['name', 'phone', 'campus', 'building', 'room']
    for field in required_fields:
        if field not in data:
            return api_response(400, f'缺少必要字段: {field}')
    
    user = g.current_user
    
    # 如果设置为默认地址，先将其他地址设为非默认
    if data.get('is_default', False):
        Address.query.filter_by(user_id=user.id, is_default=True).update({'is_default': False})
    
    # 创建新地址
    address = Address(
        user_id=user.id,
        name=data['name'],
        phone=data['phone'],
        gender=data.get('gender', 0),
        campus=data['campus'],
        building=data['building'],
        room=data['room'],
        is_default=data.get('is_default', False)
    )
    
    db.session.add(address)
    db.session.commit()
    
    return api_response(message='添加成功', data={
        'id': address.id,
        'name': address.name,
        'phone': address.phone,
        'gender': address.gender,
        'campus': address.campus,
        'building': address.building,
        'room': address.room,
        'address_detail': address.address_detail,
        'is_default': address.is_default
    })

# 更新地址
@bp.route('/api/user/addresses/<int:address_id>', methods=['PUT'])
@token_required
@user_required
def update_user_address(address_id):
    data = request.json
    user = g.current_user
    
    # 查找地址
    address = Address.query.filter_by(id=address_id, user_id=user.id).first()
    if not address:
        return api_response(404, '地址不存在')
    
    # 如果设置为默认地址，先将其他地址设为非默认
    if data.get('is_default', False) and not address.is_default:
        Address.query.filter_by(user_id=user.id, is_default=True).update({'is_default': False})
    
    # 更新地址信息
    if 'name' in data:
        address.name = data['name']
    if 'phone' in data:
        address.phone = data['phone']
    if 'gender' in data:
        address.gender = data['gender']
    if 'campus' in data:
        address.campus = data['campus']
    if 'building' in data:
        address.building = data['building']
    if 'room' in data:
        address.room = data['room']
    if 'is_default' in data:
        address.is_default = data['is_default']
    
    db.session.commit()
    
    return api_response(message='更新成功', data={
        'id': address.id,
        'name': address.name,
        'phone': address.phone,
        'gender': address.gender,
        'campus': address.campus,
        'building': address.building,
        'room': address.room,
        'address_detail': address.address_detail,
        'is_default': address.is_default
    })

# 删除地址
@bp.route('/api/user/addresses/<int:address_id>', methods=['DELETE'])
@token_required
@user_required
def delete_user_address(address_id):
    user = g.current_user
    
    # 查找地址
    address = Address.query.filter_by(id=address_id, user_id=user.id).first()
    if not address:
        return api_response(404, '地址不存在')
    
    # 删除地址
    db.session.delete(address)
    db.session.commit()
    
    return api_response(message='删除成功')

# 设置默认地址
@bp.route('/api/user/addresses/<int:address_id>/default', methods=['PUT'])
@token_required
@user_required
def set_default_address(address_id):
    user = g.current_user
    
    # 查找地址
    address = Address.query.filter_by(id=address_id, user_id=user.id).first()
    if not address:
        return api_response(404, '地址不存在')
    
    # 将其他地址设为非默认
    Address.query.filter_by(user_id=user.id, is_default=True).update({'is_default': False})
    
    # 设置为默认地址
    address.is_default = True
    db.session.commit()
    
    return api_response(message='设置成功', data={
        'id': address.id,
        'is_default': True
    })