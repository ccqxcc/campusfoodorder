# 用户端认证与账户管理API路由

from flask import Blueprint, current_app, request, g, jsonify

from auth import api_response, token_required, user_required
from extensions import db
from models import User

bp = Blueprint("user_auth", __name__)
import jwt
import datetime
import requests
import json
import os
import re
import uuid


def _test_user_password_auth_enabled():
    return bool(current_app.config.get('ENABLE_TEST_USER_PASSWORD_AUTH', False))


def _encode_user_jwt(user):
    token_data = {
        'user_id': user.id,
        'exp': datetime.datetime.utcnow() + current_app.config['JWT_EXPIRATION_DELTA']
    }
    raw = jwt.encode(token_data, current_app.config['SECRET_KEY'], algorithm='HS256')
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8')
    return raw


def _user_auth_payload(user, is_new_user=False):
    return {
        'token': _encode_user_jwt(user),
        'user': {
            'id': user.id,
            'openid': user.openid,
            'nickname': user.nickname,
            'avatar': user.avatar,
            'phone': user.phone,
            'is_new_user': is_new_user,
            'username': getattr(user, 'username', None) or None,
        },
        'wx_identity': {'openid': user.openid}
    }


_USERNAME_RE = re.compile(r'^[a-zA-Z0-9_]{3,32}$')

# 微信一键登录
@bp.route('/api/user/login', methods=['POST'])
def user_login():
    data = request.json
    if not data or 'code' not in data:
        return api_response(400, '缺少必要参数')
    
    code = data.get('code')
    user_info = data.get('user_info', {})
    provided_openid = data.get('openid') # 获取前端传递的openid

    user = None
    is_new_user = False
    final_openid = None

    if provided_openid:
        # 如果前端传递了openid，优先使用它查找用户
        user = User.query.filter_by(openid=provided_openid).first()
        if user:
            final_openid = provided_openid
        else:
            # 如果前端提供的openid找不到用户，再尝试用code获取（当前为模拟）
            if code:
                # 模拟微信登录，实际项目中需要调用微信API获取openid
                # 这里简化处理，使用code作为openid
                final_openid = f"user_{code}" # 实际中应该通过微信API获取真实openid
                user = User.query.filter_by(openid=final_openid).first()
                if not user:
                    # 使用code获取的openid也找不到用户，则创建新用户
                    user = User(
                        openid=final_openid,
                        nickname=user_info.get('nickname', f'用户{final_openid[-6:]}'),
                        avatar=user_info.get('avatar', ''),
                        gender=user_info.get('gender', 0)
                    )
                    db.session.add(user)
                    db.session.commit()
                    is_new_user = True
            # else: 如果连code都没有，且provided_openid无效，则无法处理，可以考虑返回错误
            #    return api_response(400, '无效的openid且未提供code')
    elif code:
        # 如果没有提供openid，但提供了code，则按原有逻辑处理
        # 模拟微信登录，实际项目中需要调用微信API获取openid
        final_openid = f"user_{code}"  # 实际中应该通过微信API获取真实openid
        user = User.query.filter_by(openid=final_openid).first()
        if not user:
            # 新用户，创建用户记录
            user = User(
                openid=final_openid,
                nickname=user_info.get('nickname', f'用户{final_openid[-6:]}'),
                avatar=user_info.get('avatar', ''),
                gender=user_info.get('gender', 0)
            )
            db.session.add(user)
            db.session.commit()
            is_new_user = True
    else:
        return api_response(400, '缺少必要参数 (code 或 openid)')

    if not user: # 确保最终有user对象
        return api_response(500, '用户处理失败')
    
    # 如果是通过code创建或查找的用户，且之前没有is_new_user状态，这里重新判断
    if final_openid and not provided_openid: # 只有在仅使用code时，才可能需要重新判断is_new_user
        # 这个is_new_user的判断在上面的逻辑中已经处理了，这里可能冗余，但保留以防万一
        pass
    
    # 生成JWT令牌
    token_data = {
        'user_id': user.id,
        'exp': datetime.datetime.utcnow() + current_app.config['JWT_EXPIRATION_DELTA']
    }
    token = jwt.encode(token_data, current_app.config['SECRET_KEY'], algorithm='HS256')
    if isinstance(token, bytes):
        token = token.decode('utf-8')

    return api_response(message='登录成功', data={
        'token': token,
        'user': {
            'id': user.id,
            'openid': user.openid, # 添加openid到响应
            'nickname': user.nickname,
            'avatar': user.avatar,
            'phone': user.phone,
            'is_new_user': is_new_user,
            'username': getattr(user, 'username', None) or None,
        },
        'wx_identity': { # 根据需求，也考虑添加wx_identity结构
            'openid': user.openid
        }
    })

# 更新用户信息
@bp.route('/api/user/info', methods=['PUT'])
@token_required
@user_required
def update_user_info():
    data = request.json
    user = g.current_user
    
    # 更新用户信息
    if 'nickname' in data:
        user.nickname = data['nickname']
    if 'avatar' in data:
        user.avatar = data['avatar']
    if 'gender' in data:
        user.gender = data['gender']
    if 'phone' in data:
        user.phone = data['phone']
    if 'campus' in data:
        user.campus = data['campus']
    
    db.session.commit()
    
    return api_response(message='更新成功', data={
        'id': user.id,
        'nickname': user.nickname,
        'avatar': user.avatar,
        'gender': user.gender,
        'phone': user.phone,
        'campus': user.campus
    })

# 获取用户信息
@bp.route('/api/user/info', methods=['GET'])
@token_required
@user_required
def get_user_info():
    user = g.current_user
    
    return api_response(message='获取成功', data={
        'id': user.id,
        'nickname': user.nickname,
        'avatar': user.avatar,
        'gender': user.gender,
        'phone': user.phone,
        'campus': user.campus,
        'created_at': user.created_at.strftime('%Y-%m-%d %H:%M:%S')
    })

# 检查Token有效性
@bp.route('/api/user/check_token', methods=['GET'])
@token_required
@user_required
def check_user_token():
    user = g.current_user
    
    return api_response(message='Token有效', data={
        'id': user.id,
        'nickname': user.nickname,
        'avatar': user.avatar
    })


# ---------- 测试环境：用户名密码注册 / 登录（生产请关闭 ENABLE_TEST_USER_PASSWORD_AUTH）----------


@bp.route('/api/user/register/password', methods=['POST'])
def user_register_password():
    if not _test_user_password_auth_enabled():
        return api_response(403, '测试账号注册已关闭（ENABLE_TEST_USER_PASSWORD_AUTH=0）')

    data = request.json or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    nickname = (data.get('nickname') or '').strip() or username

    if not _USERNAME_RE.match(username):
        return api_response(400, '用户名须为 3～32 位字母、数字或下划线')
    if len(password) < 6:
        return api_response(400, '密码至少 6 位')

    if User.query.filter_by(username=username).first():
        return api_response(400, '用户名已存在')

    openid = f"local_{uuid.uuid4().hex}"
    user = User(
        openid=openid,
        username=username,
        nickname=nickname,
        avatar='',
        gender=0,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return api_response(message='注册成功', data=_user_auth_payload(user, is_new_user=True))


@bp.route('/api/user/login/password', methods=['POST'])
def user_login_password():
    if not _test_user_password_auth_enabled():
        return api_response(403, '测试账号登录已关闭（ENABLE_TEST_USER_PASSWORD_AUTH=0）')

    data = request.json or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''

    if not username or not password:
        return api_response(400, '请提供用户名和密码')

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return api_response(401, '用户名或密码错误')

    return api_response(message='登录成功', data=_user_auth_payload(user, is_new_user=False))