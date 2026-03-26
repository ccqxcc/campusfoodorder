# 商家端认证与账户管理API路由

from flask import Blueprint, current_app, request, g, jsonify

from auth import api_response, merchant_required, token_required
from extensions import db
from models import Merchant

bp = Blueprint("merchant_auth", __name__)
import jwt
import datetime
import requests
import json
import uuid
from werkzeug.utils import secure_filename
import os

# --- 从 upload.py 借鉴并调整的辅助函数 ---
# 配置上传文件存储路径 (如果尚未在 app.py 或配置中全局定义)
# 请确保 UPLOAD_FOLDER 在您的应用配置中定义，例如 current_app.config['UPLOAD_FOLDER']
# 或者在这里定义一个局部的，但更好的做法是统一配置。
# 为简化示例，我们假设它在 current_app.config 中
# UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../uploads')
# os.makedirs(UPLOAD_FOLDER, exist_ok=True) # 确保目录存在

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_merchant_logo(file_storage):
    if not file_storage:
        return None, "没有文件提供"
    if file_storage.filename == '':
        return None, "没有选择文件"
    if not allowed_file(file_storage.filename):
        return None, "不允许的文件类型"

    filename = secure_filename(file_storage.filename)
    unique_filename = f"{uuid.uuid4().hex}_{filename}"

    # 按年月组织文件夹
    today = datetime.datetime.now()
    year_month = today.strftime('%Y%m')
    
    # 获取上传目录，优先从 current_app.config 获取
    upload_folder_base = current_app.config.get(
        "UPLOAD_FOLDER",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "../uploads"),
    )
    
    upload_path = os.path.join(upload_folder_base, year_month)
    os.makedirs(upload_path, exist_ok=True)

    file_path = os.path.join(upload_path, unique_filename)
    try:
        file_storage.save(file_path)
        # 返回可访问的URL路径 (基于项目配置，可能需要调整)
        url = f"/uploads/{year_month}/{unique_filename}" # 假设 /uploads 是静态文件路由
        return url, None
    except Exception as e:
        # 可以记录更详细的错误日志 e
        return None, "文件保存失败"
# --- 辅助函数结束 ---

# 商家注册
@bp.route('/api/merchant/register', methods=['POST'])
def merchant_register():
    # Content-Type 将是 multipart/form-data
    if 'username' not in request.form: # 检查一个必要表单字段来判断数据来源
        return api_response(400, '请求头 Content-Type 应为 multipart/form-data, 或缺少必要表单参数')

    data = request.form # 从表单获取数据
    
    # 验证必要字段
    required_fields = ['username', 'password', 'name', 'address', 'phone', 'category']
    for field in required_fields:
        if field not in data:
            return api_response(400, f'缺少必要表单字段: {field}')
    
    # 检查用户名是否已存在
    if Merchant.query.filter_by(username=data['username']).first():
        return api_response(400, '用户名已存在')

    logo_url = None
    if 'logo_file' in request.files:
        logo_file = request.files['logo_file']
        if logo_file and logo_file.filename != '': # 确保文件存在且有文件名
            saved_url, error_msg = save_merchant_logo(logo_file)
            if error_msg:
                return api_response(400, f'Logo上传失败: {error_msg}')
            logo_url = saved_url
    elif data.get('logo'): # 兼容旧的或手动输入的logo URL
        logo_url = data.get('logo')
        if logo_url == '':
            logo_url = None
    
    description = data.get('description')
    if description == '':
        description = None

    business_hours = data.get('business_hours')
    if business_hours == '':
        business_hours = None

    min_price_str = data.get('min_price')
    min_price = None
    if min_price_str is not None and min_price_str != '':
        try:
            min_price = float(min_price_str)
        except ValueError:
            return api_response(400, '起送价格 (min_price) 格式无效，应为数字')
    elif min_price_str == '':
        min_price = None

    delivery_fee_str = data.get('delivery_fee')
    delivery_fee = None
    if delivery_fee_str is not None and delivery_fee_str != '':
        try:
            delivery_fee = float(delivery_fee_str)
        except ValueError:
            return api_response(400, '配送费 (delivery_fee) 格式无效，应为数字')
    elif delivery_fee_str == '':
        delivery_fee = None

    # 创建新商家
    merchant = Merchant(
        username=data['username'],
        name=data['name'],
        address=data['address'],
        phone=data['phone'],
        category=data['category'],
        logo=logo_url, # 使用上传或提供的URL
        description=description,
        business_hours=business_hours,
        min_price=min_price if min_price is not None else 0,
        delivery_fee=delivery_fee if delivery_fee is not None else 0,
        status=1
    )
    merchant.set_password(data['password'])
    
    try:
        db.session.add(merchant)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        # 可以记录更详细的错误日志 e
        return api_response(500, '数据库操作失败，注册失败')
        
    # 生成JWT令牌
    token_data = {
        'merchant_id': merchant.id,
        'exp': datetime.datetime.utcnow() + current_app.config['JWT_EXPIRATION_DELTA']
    }
    token = jwt.encode(token_data, current_app.config['SECRET_KEY'], algorithm='HS256')
    
    return api_response(message='注册成功', data={
        'token': token,
        'merchant': {
            'id': merchant.id,
            'name': merchant.name,
            'logo': merchant.logo,
            'status': merchant.status,
            'address': merchant.address,
            'phone': merchant.phone,
            'category': merchant.category
        }
    })

# 用户名密码登录（供已注册商家在开发/测试环境使用）
@bp.route('/api/merchant/login/password', methods=['POST'])
def merchant_password_login():
    data = request.json
    if not data:
        return api_response(400, '缺少必要参数')
    if 'username' not in data or 'password' not in data:
        return api_response(400, '缺少必要参数: username 和 password')

    merchant = Merchant.query.filter_by(username=data['username']).first()
    if not merchant:
        return api_response(401, '用户名或密码错误')
    if not merchant.check_password(data['password']):
        return api_response(401, '用户名或密码错误')

    token_data = {
        'merchant_id': merchant.id,
        'exp': datetime.datetime.utcnow() + current_app.config['JWT_EXPIRATION_DELTA']
    }
    token = jwt.encode(token_data, current_app.config['SECRET_KEY'], algorithm='HS256')

    return api_response(message='登录成功', data={
        'token': token,
        'merchant': {
            'id': merchant.id,
            'name': merchant.name,
            'logo': merchant.logo,
            'status': merchant.status,
            'address': merchant.address,
            'phone': merchant.phone,
            'category': merchant.category
        }
    })


# 微信登录
@bp.route('/api/merchant/login', methods=['POST'])
def merchant_login():
    data = request.json
    if not data or 'code' not in data:
        return api_response(400, '缺少必要参数: code')

    code = data.get('code')
    merchant_id_input = data.get('merchant_id')

    # 模拟微信登录，实际项目中需要调用微信API获取openid
    # 实际实现中，你需要替换这里为调用微信 jscode2session API 的逻辑
    # app_id = current_app.config.get('WECHAT_APP_ID')
    # app_secret = current_app.config.get('WECHAT_APP_SECRET')
    # if not app_id or not app_secret:
    #     return api_response(500, '微信小程序配置缺失')
    # wx_login_url = f"https://api.weixin.qq.com/sns/jscode2session?appid={app_id}&secret={app_secret}&js_code={code}&grant_type=authorization_code"
    # try:
    #     response = requests.get(wx_login_url)
    #     response.raise_for_status() # 如果请求失败则抛出HTTPError
    #     wx_data = response.json()
    # except requests.exceptions.RequestException as e:
    #     return api_response(500, f'调用微信服务失败: {e}')
    
    # if 'errcode' in wx_data and wx_data['errcode'] != 0:
    #     return api_response(400, f"微信登录失败: {wx_data.get('errmsg', '未知错误')}")
    # openid = wx_data.get('openid')
    # if not openid:
    #     return api_response(500, '获取openid失败')
    
    # ---- 模拟openid获取 ----
    if not code: # 简单校验
        return api_response(400, 'code 不能为空')
    openid = f"simulated_openid_for_{code}" # 模拟获取openid
    # ---- 模拟结束 ----

    merchant = None

    if merchant_id_input:
        try:
            merchant_id = int(merchant_id_input)
        except ValueError:
            return api_response(400, '商家ID格式不正确')

        merchant = Merchant.query.get(merchant_id)

        if not merchant:
            return api_response(404, '商家ID不存在')

        if merchant.openid:
            if merchant.openid == openid:
                # OpenID一致，登录成功
                pass
            else:
                return api_response(403, '该商家ID已被其他微信账号绑定，无法登录')
        else:
            # 商家未关联openid，进行关联
            merchant.openid = openid
            try:
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                return api_response(500, f'数据库更新失败: {str(e)}')
    else:
        # 请求中不包含 merchant_id，通过 openid 查找商家
        merchant = Merchant.query.filter_by(openid=openid).first()
        if not merchant:
            return api_response(401, '当前微信未绑定任何商家账号，请输入商家ID后重试或注册新商家')

    # 如果代码执行到这里，说明验证通过或绑定成功
    # 生成JWT令牌
    token_data = {
        'merchant_id': merchant.id,
        'exp': datetime.datetime.utcnow() + current_app.config['JWT_EXPIRATION_DELTA']
    }
    token = jwt.encode(token_data, current_app.config['SECRET_KEY'], algorithm='HS256')

    return api_response(message='登录成功', data={
        'token': token,
        'merchant': {
            'id': merchant.id,
            'name': merchant.name,
            'logo': merchant.logo,
            'status': merchant.status
            # 根据需要可以返回更多商家信息，与注册接口保持一致
        }
    })

# 检查Token有效性
@bp.route('/api/merchant/check_token', methods=['GET'])
@token_required
@merchant_required
def check_merchant_token():
    merchant = g.current_user
    
    return api_response(message='Token有效', data={
        'id': merchant.id,
        'name': merchant.name,
        'logo': merchant.logo,
        'status': merchant.status
    })