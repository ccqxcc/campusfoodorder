from flask import Blueprint, jsonify

from auth import api_response, token_required, user_required
from extensions import db
from models import Campus, Merchant  # Building 通过 Campus.buildings 访问

bp = Blueprint("system_config", __name__)

# 校区和楼栋的配置数据
# 在实际应用中，这些数据可能来自数据库或配置文件
# CAMPUS_DATA = [
#     {
#         "id": 1,
#         "name": "紫金港校区",
#         "buildings": [
#             "启真湖生活区", 
#             "丹阳宿舍楼A座", 
#             "蓝田学园食堂",
#             "月牙楼",
#             "纳米楼",
#             "化学实验中心",
#             "图书馆"
#         ]
#     },
#     {
#         "id": 2,
#         "name": "玉泉校区",
#         "buildings": [
#             "第一教学楼",
#             "第二教学楼",
#             "第三教学楼",
#             "邵逸夫图书馆",
#             "玉泉食堂"
#         ]
#     },
#     {
#         "id": 3,
#         "name": "西溪校区",
#         "buildings": [
#             "教学主楼",
#             "艺术楼",
#             "西溪食堂"
#         ]
#     },
#     {
#         "id": 4,
#         "name": "华家池校区",
#         "buildings": [
#             "中心大楼",
#             "农学实验楼",
#             "华家池食堂"
#         ]
#     },
#     {
#         "id": 5,
#         "name": "之江校区",
#         "buildings": [
#             "光华法学院楼",
#             "钟楼",
#             "之江食堂",
#             "慎思苑"
#         ]
#     },
#     {
#         "id": 6,
#         "name": "舟山校区",
#         "buildings": [
#             "行政楼",
#             "教学楼图文中心",
#             "海天楼"
#         ]
#     },
#     {
#         "id": 7,
#         "name": "海宁国际校区",
#         "buildings": [
#             "书院A",
#             "书院B",
#             "国际联合学院教学楼"
#         ]
#     },
#     {
#         "id": 8,
#         "name": "软件学院（宁波）", # 示例：没有楼栋信息
#         "buildings": []
#     }
# ]

@bp.route('/api/config/campus', methods=['GET'])
@token_required
@user_required
def get_campus_config():
    """获取所有校区及其楼栋配置"""
    try:
        campuses = Campus.query.order_by(Campus.name).all()
        result = []
        for campus in campuses:
            buildings_list = [building.name for building in campus.buildings]
            result.append({
                "id": campus.id,
                "name": campus.name,
                "buildings": buildings_list
            })
        return api_response(code=200, message="获取成功", data=result)
    except Exception as e:
        # 应该记录错误 e
        print(f"Error fetching campus config: {e}") # 简单打印错误，实际应用中应使用日志库
        return api_response(code=500, message="获取校区配置失败，服务器内部错误") 


@bp.route('/api/config/app', methods=['GET'])
@token_required
# @user_required # 根据需求，此接口可能不需要特定用户角色，仅需有效token
def get_app_config():
    """获取应用全局配置"""
    # 这里的配置信息可以从配置文件、数据库或环境变量中读取
    # 作为示例，我们返回一些固定的配置
    app_config_data = {
        "app_name": "校园点餐外卖小程序",
        "version": "1.0.0",
        "contact_email": "support@example.com",
        "customer_service_phone": "400-123-4567",
        "api_base_url": "/api",
        # 可以添加更多应用级配置项
        "features": {
            "group_orders_enabled": True,
            "notifications_enabled": True
        },
        "payment_methods": ["wechat_pay"]
    }
    return api_response(code=200, message="获取成功", data=app_config_data)


# 商家分类（用于 wxapp/home.js 加载分类导航）
@bp.route('/api/config/merchant_categories', methods=['GET'])
def get_merchant_categories():
    """
    返回商家菜品大类列表（简化实现）
    给前端 home.js 使用，期望返回：
    { code: 200, message: '获取成功', data: [{ id, name }] }
    """
    # 从 Merchant.category 字段取值（不同商家可能有不同分类）
    raw_categories = db.session.query(Merchant.category).distinct().all()
    category_names = []
    for (cat,) in raw_categories:
        if cat and str(cat).strip():
            category_names.append(str(cat).strip())

    # 去重并稳定排序
    category_names = sorted(set(category_names))

    result = []
    for idx, name in enumerate(category_names, start=1):
        result.append({
            'id': idx,
            'name': name
        })

    return api_response(code=200, message="获取成功", data=result)