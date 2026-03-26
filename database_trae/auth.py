"""统一 JSON 响应与 JWT 鉴权装饰器（使用 current_app 读取配置）"""
import datetime
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

from models import Merchant, User


def api_response(code=200, message="操作成功", data=None):
    """
    业务 JSON：{ "code", "message", "data" }
    约定见 API_RESPONSE_SPEC.md
    """
    return jsonify({"code": code, "message": message, "data": data})


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization")

        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

        if not token:
            return jsonify({"code": 401, "message": "未提供认证令牌"}), 401

        try:
            data = jwt.decode(
                token, current_app.config["SECRET_KEY"], algorithms=["HS256"]
            )
            if "user_id" in data:
                g.current_user = User.query.get(data["user_id"])
                g.user_type = "user"
            elif "merchant_id" in data:
                g.current_user = Merchant.query.get(data["merchant_id"])
                g.user_type = "merchant"
            else:
                return jsonify({"code": 401, "message": "无效的认证令牌"}), 401

        except jwt.ExpiredSignatureError:
            return jsonify({"code": 401, "message": "认证令牌已过期"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"code": 401, "message": "无效的认证令牌"}), 401

        return f(*args, **kwargs)

    return decorated


def user_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not hasattr(g, "user_type") or g.user_type != "user":
            return jsonify({"code": 403, "message": "需要用户权限"}), 403
        return f(*args, **kwargs)

    return decorated


def merchant_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not hasattr(g, "user_type") or g.user_type != "merchant":
            return jsonify({"code": 403, "message": "需要商家权限"}), 403
        return f(*args, **kwargs)

    return decorated


def jwt_expiry():
    return datetime.datetime.utcnow() + current_app.config["JWT_EXPIRATION_DELTA"]
