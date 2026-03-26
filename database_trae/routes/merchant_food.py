# 商家菜品管理API路由

from flask import Blueprint, request, g, jsonify

from auth import api_response, merchant_required, token_required
from extensions import db
from models import FoodCategory, FoodItem

bp = Blueprint("merchant_food", __name__)
from sqlalchemy import desc

# 菜品分类管理
# 获取所有菜品分类
@bp.route('/api/merchant/food/categories', methods=['GET'])
@token_required
@merchant_required
def get_food_categories():
    merchant = g.current_user
    categories = FoodCategory.query.filter_by(merchant_id=merchant.id).order_by(FoodCategory.sort_order).all()
    
    result = []
    for category in categories:
        result.append({
            'id': category.id,
            'name': category.name,
            'sort_order': category.sort_order
        })
    
    return api_response(message='获取成功', data=result)

# 添加菜品分类
@bp.route('/api/merchant/food/categories', methods=['POST'])
@token_required
@merchant_required
def add_food_category():
    data = request.json
    if not data or 'name' not in data:
        return api_response(400, '缺少必要参数')
    
    merchant = g.current_user
    
    # 创建新分类
    category = FoodCategory(
        merchant_id=merchant.id,
        name=data['name'],
        sort_order=data.get('sort_order', 0)
    )
    
    db.session.add(category)
    db.session.commit()
    
    return api_response(message='添加成功', data={
        'id': category.id,
        'name': category.name,
        'merchant_id': category.merchant_id,
        'sort_order': category.sort_order
    })

# 更新菜品分类
@bp.route('/api/merchant/food/categories/<int:category_id>', methods=['PUT'])
@token_required
@merchant_required
def update_food_category(category_id):
    data = request.json
    merchant = g.current_user
    
    # 查找分类
    category = FoodCategory.query.filter_by(id=category_id, merchant_id=merchant.id).first()
    if not category:
        return api_response(404, '分类不存在')
    
    # 更新分类
    if 'name' in data:
        category.name = data['name']
    if 'sort_order' in data:
        category.sort_order = data['sort_order']
    
    db.session.commit()
    
    return api_response(message='更新成功', data={
        'id': category.id,
        'name': category.name,
        'merchant_id': category.merchant_id,
        'sort_order': category.sort_order
    })

# 删除菜品分类
@bp.route('/api/merchant/food/categories/<int:category_id>', methods=['DELETE'])
@token_required
@merchant_required
def delete_food_category(category_id):
    merchant = g.current_user
    
    # 查找分类
    category = FoodCategory.query.filter_by(id=category_id, merchant_id=merchant.id).first()
    if not category:
        return api_response(404, '分类不存在')
    
    # 检查分类下是否有菜品
    if FoodItem.query.filter_by(category_id=category_id).first():
        return api_response(400, '该分类下存在菜品，无法删除')
    
    # 删除分类
    db.session.delete(category)
    db.session.commit()
    
    return api_response(message='删除成功')

# 菜品管理
# 获取菜品列表
@bp.route('/api/merchant/food/items', methods=['GET'])
@token_required
@merchant_required
def get_food_items():
    merchant = g.current_user
    
    # 获取查询参数
    category_id = request.args.get('category_id', type=int)
    status = request.args.get('status', type=int)
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    # 构建查询
    query = FoodItem.query.filter_by(merchant_id=merchant.id)
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    if status is not None:
        query = query.filter_by(status=status)
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    items = pagination.items
    
    result = []
    for item in items:
        result.append({
            'id': item.id,
            'name': item.name,
            'description': item.description,
            'price': item.price,
            'image_url': item.image_url,
            'category_id': item.category_id,
            'category_name': item.category.name,
            'status': item.status,
            'sales': item.sales
        })
    
    return api_response(message='获取成功', data={
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'items': result
    })

# 添加菜品
@bp.route('/api/merchant/food/items', methods=['POST'])
@token_required
@merchant_required
def add_food_item():
    data = request.json
    if not data:
        return api_response(400, '缺少必要参数')
    
    # 验证必要字段
    required_fields = ['name', 'price', 'category_id']
    for field in required_fields:
        if field not in data:
            return api_response(400, f'缺少必要字段: {field}')
    
    merchant = g.current_user
    
    # 检查分类是否存在
    category = FoodCategory.query.filter_by(id=data['category_id'], merchant_id=merchant.id).first()
    if not category:
        return api_response(404, '菜品分类不存在')
    
    # 创建新菜品
    item = FoodItem(
        merchant_id=merchant.id,
        category_id=data['category_id'],
        name=data['name'],
        description=data.get('description', ''),
        price=data['price'],
        image_url=data.get('image_url', ''),
        status=data.get('status', 1)
    )
    
    db.session.add(item)
    db.session.commit()
    
    return api_response(message='添加成功', data={
        'id': item.id,
        'name': item.name,
        'description': item.description,
        'price': item.price,
        'image_url': item.image_url,
        'category_id': item.category_id,
        'category_name': category.name,
        'merchant_id': item.merchant_id,
        'status': item.status,
        'sales': item.sales
    })

# 更新菜品
@bp.route('/api/merchant/food/items/<int:food_id>', methods=['PUT'])
@token_required
@merchant_required
def update_food_item(food_id):
    data = request.json
    merchant = g.current_user
    
    # 查找菜品
    item = FoodItem.query.filter_by(id=food_id, merchant_id=merchant.id).first()
    if not item:
        return api_response(404, '菜品不存在')
    
    # 如果更新分类，检查分类是否存在
    if 'category_id' in data:
        category = FoodCategory.query.filter_by(id=data['category_id'], merchant_id=merchant.id).first()
        if not category:
            return api_response(404, '菜品分类不存在')
        item.category_id = data['category_id']
    
    # 更新菜品信息
    if 'name' in data:
        item.name = data['name']
    if 'description' in data:
        item.description = data['description']
    if 'price' in data:
        item.price = data['price']
    if 'image_url' in data:
        item.image_url = data['image_url']
    if 'status' in data:
        item.status = data['status']
    
    db.session.commit()
    
    return api_response(message='更新成功', data={
        'id': item.id,
        'name': item.name,
        'description': item.description,
        'price': item.price,
        'image_url': item.image_url,
        'category_id': item.category_id,
        'category_name': item.category.name,
        'merchant_id': item.merchant_id,
        'status': item.status,
        'sales': item.sales
    })

# 菜品上下架
@bp.route('/api/merchant/food/items/<int:food_id>/status', methods=['PUT'])
@token_required
@merchant_required
def update_food_status(food_id):
    data = request.json
    if not data or 'status' not in data:
        return api_response(400, '缺少必要参数')
    
    merchant = g.current_user
    
    # 查找菜品
    item = FoodItem.query.filter_by(id=food_id, merchant_id=merchant.id).first()
    if not item:
        return api_response(404, '菜品不存在')
    
    # 更新状态
    item.status = data['status']
    db.session.commit()
    
    status_text = '已上架' if item.status == 1 else '已下架'
    
    return api_response(message='状态更新成功', data={
        'id': item.id,
        'status': item.status,
        'status_text': status_text
    })

# 删除菜品
@bp.route('/api/merchant/food/items/<int:food_id>', methods=['DELETE'])
@token_required
@merchant_required
def delete_food_item(food_id):
    merchant = g.current_user
    
    # 查找菜品
    item = FoodItem.query.filter_by(id=food_id, merchant_id=merchant.id).first()
    if not item:
        return api_response(404, '菜品不存在')
    
    # 删除菜品
    db.session.delete(item)
    db.session.commit()
    
    return api_response(message='删除成功')