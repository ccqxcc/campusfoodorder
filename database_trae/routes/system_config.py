import json

from flask import Blueprint, current_app, jsonify, request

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
    """获取应用全局配置（主要来自 system_setting + settings_catalog）"""
    try:
        from services.app_settings import build_app_config_api_dict

        app_config_data = build_app_config_api_dict()
    except Exception as e:
        print(f"[get_app_config] fallback: {e}")
        from settings_catalog import SETTINGS_CATALOG

        app_config_data = {
            "app_name": SETTINGS_CATALOG["app_name"]["default"],
            "version": SETTINGS_CATALOG["app_version"]["default"],
            "contact_email": SETTINGS_CATALOG["contact_email"]["default"],
            "customer_service_phone": SETTINGS_CATALOG["customer_service_phone"][
                "default"
            ],
            "api_base_url": SETTINGS_CATALOG["api_base_url"]["default"],
            "group_order_timeout_hours": float(
                SETTINGS_CATALOG["group_order_timeout_hours"]["default"]
            ),
            "group_expire_check_interval_sec": int(
                SETTINGS_CATALOG["group_expire_check_interval_sec"]["default"]
            ),
            "platform_commission_rate_percent": float(
                SETTINGS_CATALOG["platform_commission_rate_percent"]["default"]
            ),
            "features": json.loads(SETTINGS_CATALOG["features_json"]["default"]),
            "payment_methods": json.loads(
                SETTINGS_CATALOG["payment_methods_json"]["default"]
            ),
        }
    return api_response(code=200, message="获取成功", data=app_config_data)


def _require_internal_config_key():
    expect = current_app.config.get("INTERNAL_CONFIG_KEY") or ""
    if not expect or request.headers.get("X-Internal-Key") != expect:
        return False
    return True


@bp.route("/api/internal/system_settings", methods=["GET"])
def internal_list_system_settings():
    """
    列出 catalog 中全部业务配置当前值（需 X-Internal-Key）。
    密钥类仍仅用环境变量，不在此表。
    """
    if not _require_internal_config_key():
        return api_response(403, "禁止访问")
    try:
        from services.app_settings import list_settings_for_admin

        return api_response(message="ok", data=list_settings_for_admin())
    except Exception as ex:
        return api_response(500, f"获取失败: {ex}")


@bp.route("/api/internal/system_setting", methods=["PUT"])
def internal_put_system_setting():
    """
    运维/后台更新 system_setting（需 INTERNAL_CONFIG_KEY + 请求头 X-Internal-Key）。
    key 须为 settings_catalog 中已登记项；value 类型与 catalog 一致（JSON 可传对象或字符串）。
    """
    if not _require_internal_config_key():
        return api_response(403, "禁止访问")

    body = request.get_json(silent=True) or {}
    key = body.get("key")
    value = body.get("value")
    from settings_catalog import SETTINGS_CATALOG

    if key not in SETTINGS_CATALOG:
        return api_response(400, f"未知 key，可选: {list(SETTINGS_CATALOG.keys())}")
    try:
        from services.app_settings import set_setting

        stored = set_setting(key, value, commit=True)
    except (ValueError, KeyError, json.JSONDecodeError) as ex:
        return api_response(400, str(ex))
    except Exception as ex:
        return api_response(500, f"写入失败: {ex}")
    return api_response(message="已更新", data={"key": key, "value": stored})


@bp.route("/api/internal/jobs/backfill_order_settlements", methods=["POST"])
def internal_backfill_order_settlements_job():
    """
    为 status=4 且尚无 order_settlement 的订单补记分账（需 X-Internal-Key）。
    分账时间优先取确认收货时间线，便于历史区间报表。
    """
    expect = current_app.config.get("INTERNAL_CONFIG_KEY") or ""
    if not expect or request.headers.get("X-Internal-Key") != expect:
        return api_response(403, "禁止访问")
    try:
        from services.order_settlement import (
            backfill_missing_settlements_for_completed_orders,
        )

        n = backfill_missing_settlements_for_completed_orders(
            commit=True, notify_console_flag=False
        )
    except Exception as ex:
        return api_response(500, f"执行失败: {ex}")
    return api_response(message="ok", data={"settlements_created": n})


@bp.route("/api/internal/jobs/expire_group_orders", methods=["POST"])
def internal_expire_group_orders_job():
    """立即执行拼单超时扫描（需 X-Internal-Key，与 INTERNAL_CONFIG_KEY 一致）。"""
    expect = current_app.config.get("INTERNAL_CONFIG_KEY") or ""
    if not expect or request.headers.get("X-Internal-Key") != expect:
        return api_response(403, "禁止访问")
    try:
        from services.group_order_expiry import expire_stale_group_orders

        n = expire_stale_group_orders()
    except Exception as ex:
        return api_response(500, f"执行失败: {ex}")
    return api_response(message="ok", data={"closed_group_orders": n})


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