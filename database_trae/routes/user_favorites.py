# 用户收藏夹API路由
from flask import Blueprint, request, g

import datetime
from sqlalchemy.exc import IntegrityError

from auth import api_response, token_required, user_required
from extensions import db
from models import Merchant, UserFavoriteMerchant

bp = Blueprint("user_favorites", __name__)


@bp.route('/api/user/favorites/merchants', methods=['POST'])
@token_required
@user_required
def add_merchant_to_favorites():
    data = request.get_json()
    if not data or 'merchant_id' not in data:
        return api_response(code=400, message='merchant_id 是必需的')

    merchant_id = data['merchant_id']
    user_id = g.current_user.id

    merchant = Merchant.query.get(merchant_id)
    if not merchant:
        return api_response(code=404, message='商家不存在')

    existing_favorite = UserFavoriteMerchant.query.filter_by(user_id=user_id, merchant_id=merchant_id).first()
    if existing_favorite:
        return api_response(code=400, message='商家已在收藏夹中')

    try:
        new_favorite = UserFavoriteMerchant(
            user_id=user_id,
            merchant_id=merchant_id,
            created_at=datetime.datetime.utcnow()
        )
        db.session.add(new_favorite)
        db.session.commit()
        return api_response(code=200, message='收藏成功', data={
            'favorite_id': new_favorite.id,
            'merchant_id': new_favorite.merchant_id,
            'created_at': new_favorite.created_at.isoformat() + 'Z'
        })
    except IntegrityError: # 捕获可能的唯一约束冲突，尽管前面已经检查过
        db.session.rollback()
        return api_response(code=400, message='操作失败，可能已收藏')
    except Exception as e:
        db.session.rollback()
        # Log error e
        return api_response(code=500, message='服务器内部错误')

@bp.route('/api/user/favorites/merchants/<int:merchant_id>', methods=['DELETE'])
@token_required
@user_required
def remove_merchant_from_favorites(merchant_id):
    user_id = g.current_user.id

    favorite_entry = UserFavoriteMerchant.query.filter_by(user_id=user_id, merchant_id=merchant_id).first()
    if not favorite_entry:
        # 检查商家本身是否存在，以区分是"未收藏"还是"商家不存在"
        merchant = Merchant.query.get(merchant_id)
        if not merchant:
            return api_response(code=404, message='商家不存在')
        return api_response(code=404, message='商家未被收藏')

    try:
        db.session.delete(favorite_entry)
        db.session.commit()
        return api_response(code=200, message='取消收藏成功')
    except Exception as e:
        db.session.rollback()
        # Log error e
        return api_response(code=500, message='服务器内部错误')

@bp.route('/api/user/favorites/merchants/<int:merchant_id>/status', methods=['GET'])
@token_required
@user_required
def get_favorite_merchant_status(merchant_id):
    user_id = g.current_user.id

    merchant = Merchant.query.get(merchant_id)
    if not merchant:
        return api_response(code=404, message='商家不存在')

    is_favorited = UserFavoriteMerchant.query.filter_by(user_id=user_id, merchant_id=merchant_id).count() > 0
    
    return api_response(code=200, message='查询成功', data={
        'merchant_id': merchant_id,
        'is_favorited': is_favorited
    })

@bp.route('/api/user/favorites/merchants', methods=['GET'])
@token_required
@user_required
def get_favorite_merchants_list():
    user_id = g.current_user.id
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    try:
        # 先获取用户收藏的商家ID列表，带分页
        pagination = UserFavoriteMerchant.query.filter_by(user_id=user_id)\
            .order_by(UserFavoriteMerchant.created_at.desc())\
            .paginate(page=page, per_page=per_page, error_out=False)
        
        favorite_entries = pagination.items
        merchant_ids = [fav.merchant_id for fav in favorite_entries]

        merchants_data = []
        if merchant_ids:
            # 根据ID列表查询商家信息
            # 为了保持收藏的顺序，可以查询后在Python中排序，或者如果数据库支持按ID列表顺序返回
            merchants = Merchant.query.filter(Merchant.id.in_(merchant_ids)).all()
            # 创建一个商家ID到商家对象的映射，方便按收藏顺序组织
            merchant_map = {m.id: m for m in merchants}
            
            for fav_entry in favorite_entries:
                merchant = merchant_map.get(fav_entry.merchant_id)
                if merchant:
                    merchants_data.append({
                        "id": merchant.id,
                        "name": merchant.name,
                        "logo": merchant.logo,
                        "description": merchant.description, # 简要描述
                        "category": merchant.category, # 商家分类
                        "rating": getattr(merchant, 'rating', 5.0) # 假设商家有评分，若无则默认
                        # ... 其他需要的商家摘要信息，根据Merchant模型添加
                    })

        return api_response(code=200, message="获取成功", data={
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
            "merchants": merchants_data
        })
    except Exception as e:
        # Log error e
        print(f"Error in get_favorite_merchants_list: {e}")
        return api_response(code=500, message='获取收藏列表失败，服务器内部错误') 