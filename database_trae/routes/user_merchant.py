# 用户端商家浏览API路由

from flask import Blueprint, request, g, jsonify

from auth import api_response, token_required, user_required
from extensions import db
from models import FoodCategory, FoodItem, Merchant

bp = Blueprint("user_merchant", __name__)
from sqlalchemy import func

# 获取商家列表
@bp.route('/api/merchants', methods=['GET'])
@token_required
@user_required
def get_merchants():
    # 获取查询参数
    category = request.args.get('category')
    keyword = request.args.get('keyword')
    campus = request.args.get('campus')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    # 构建查询
    query = Merchant.query.filter_by(status=1)  # 只查询正常营业的商家
    
    if category:
        query = query.filter_by(category=category)
    if keyword:
        query = query.filter(Merchant.name.like(f'%{keyword}%'))
    if campus:
        # 这里假设商家有服务校区的字段，实际可能需要调整
        pass
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    merchants = pagination.items
    
    result = []
    for merchant in merchants:
        # 计算评分和月销量
        # 实际项目中应该有更复杂的计算逻辑
        rating = 5.0  # 默认评分
        monthly_sales = 0
        
        logo_url = merchant.logo
        if logo_url and not logo_url.startswith(('http://', 'https://')):
            # 假设 app.config['SERVER_NAME'] 或 request.host_url 可用
            base_url = request.host_url.rstrip('/')
            logo_url = f"{base_url}{logo_url if logo_url.startswith('/') else '/' + logo_url}"
        elif not logo_url:
            logo_url = "" # 如果logo为空或None，返回空字符串
            
        result.append({
            'id': merchant.id,
            'name': merchant.name,
            'logo': logo_url,
            'description': merchant.description,
            'category': merchant.category,
            'business_hours': merchant.business_hours,
            'min_price': merchant.min_price,
            'delivery_fee': merchant.delivery_fee,
            'rating': rating,
            'monthly_sales': monthly_sales
        })
    
    return api_response(message='获取成功', data={
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'merchants': result
    })

# 获取商家详情
@bp.route('/api/merchants/<int:merchant_id>', methods=['GET'])
@token_required
@user_required
def get_merchant_detail(merchant_id):
    # 查找商家
    merchant = Merchant.query.get(merchant_id)
    if not merchant:
        return api_response(404, '商家不存在')
    
    # 获取商家的菜品分类
    categories = FoodCategory.query.filter_by(merchant_id=merchant_id).all()
    category_list = [{'id': c.id, 'name': c.name} for c in categories]
    
    # 计算评分和评论数
    # 实际项目中应该有更复杂的计算逻辑
    rating = 5.0  # 默认评分
    total_comments = 0
    monthly_sales = 0
    
    # 为商家详情中的logo也进行处理
    merchant_logo_url = merchant.logo
    if merchant_logo_url and not merchant_logo_url.startswith(('http://', 'https://')):
        base_url = request.host_url.rstrip('/')
        merchant_logo_url = f"{base_url}{merchant_logo_url if merchant_logo_url.startswith('/') else '/' + merchant_logo_url}"
    elif not merchant_logo_url:
        merchant_logo_url = ""

    return api_response(message='获取成功', data={
        'id': merchant.id,
        'name': merchant.name,
        'logo': merchant_logo_url, # 使用处理后的logo_url
        'description': merchant.description,
        'address': merchant.address,
        'phone': merchant.phone,
        'category': merchant.category,
        'business_hours': merchant.business_hours,
        'min_price': merchant.min_price,
        'delivery_fee': merchant.delivery_fee,
        'rating': rating,
        'total_comments': total_comments,
        'monthly_sales': monthly_sales,
        'food_categories': category_list
    })

# 获取商家菜品列表
@bp.route('/api/merchants/<int:merchant_id>/foods', methods=['GET'])
@token_required
@user_required
def get_merchant_foods(merchant_id):
    # 查找商家
    merchant = Merchant.query.get(merchant_id)
    if not merchant:
        return api_response(404, '商家不存在')
    
    # 获取查询参数
    category_id = request.args.get('category_id', type=int)
    keyword = request.args.get('keyword')
    
    # 获取商家的所有菜品分类
    categories = FoodCategory.query.filter_by(merchant_id=merchant_id).order_by(FoodCategory.sort_order).all()
    
    result = {'categories': []}
    processed_categories = set() # 用于跟踪已处理的分类ID

    for category in categories:
        # 如果指定了category_id，但当前分类不是目标分类，则跳过
        if category_id and category_id != category.id:
            continue

        # 构建菜品查询
        query = FoodItem.query.filter_by(
            merchant_id=merchant_id,
            category_id=category.id,
            status=1  # 只查询上架的菜品
        )
        
        if keyword:
            query = query.filter(FoodItem.name.like(f'%{keyword}%'))
        
        foods = query.all()
        food_list = []
        for food in foods:
            food_list.append({
                'id': food.id,
                'name': food.name,
                'description': food.description,
                'price': food.price,
                'image_url': food.image_url,
                'sales': food.sales,
                'rating': food.rating
            })
        
        # 核心逻辑修改：
        # 1. 如果指定了 category_id，则只处理这一个分类，无论其是否有商品。
        # 2. 如果没有指定 category_id，则处理所有分类，无论其是否有商品。
        if category_id == category.id: # 如果是请求的特定分类
            result['categories'].append({
                'id': category.id,
                'name': category.name,
                'foods': food_list
            })
            processed_categories.add(category.id)
            break # 已找到并处理特定分类，结束循环
        elif not category_id: # 如果没有指定特定分类，则添加所有分类
            result['categories'].append({
                'id': category.id,
                'name': category.name,
                'foods': food_list
            })
            processed_categories.add(category.id)

    # 在指定category_id但该分类不存在于商家的分类列表中的情况处理
    # (或者商家本身没有任何分类)
    if category_id and category_id not in processed_categories:
        # 尝试从数据库获取该category_id的分类信息，以确认它是否存在但可能只是没有商品
        specific_category = FoodCategory.query.filter_by(id=category_id, merchant_id=merchant_id).first()
        if specific_category:
            result['categories'].append({
                'id': specific_category.id,
                'name': specific_category.name,
                'foods': [] # 明确返回空foods列表
            })
        # 如果 specific_category 也不存在，那么 categories 列表将为空，这是符合预期的
    
    return api_response(message='获取成功', data=result)