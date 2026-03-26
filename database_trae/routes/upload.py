# 校园外卖拼单平台 - 文件上传路由

from flask import Blueprint, request, g, jsonify, send_from_directory

from auth import api_response, token_required
from extensions import db

bp = Blueprint("upload", __name__)
import os
import uuid
from werkzeug.utils import secure_filename

# 配置上传文件存储路径
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../uploads')
# 确保上传目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# 允许的文件类型
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@bp.route('/api/upload/image', methods=['POST'])
@token_required
def upload_image():
    """上传图片接口
    
    用于上传商家logo、菜品图片等
    ---
    tags:
      - 文件上传
    parameters:
      - name: file
        in: formData
        type: file
        required: true
        description: 要上传的图片文件
    responses:
      200:
        description: 上传成功
        schema:
          properties:
            code:
              type: integer
              example: 200
            message:
              type: string
              example: 上传成功
            data:
              type: object
              properties:
                url:
                  type: string
                  example: /uploads/202101/abc123.jpg
      400:
        description: 请求错误
    """
    # 检查是否有文件
    if 'file' not in request.files:
        return api_response(400, '没有文件部分')
    
    file = request.files['file']
    
    # 检查文件名是否为空
    if file.filename == '':
        return api_response(400, '没有选择文件')
    
    # 检查文件类型
    if not allowed_file(file.filename):
        return api_response(400, '不允许的文件类型')
    
    # 生成安全的文件名
    filename = secure_filename(file.filename)
    # 生成唯一文件名
    unique_filename = f"{uuid.uuid4().hex}_{filename}"
    
    # 按年月组织文件夹
    import datetime
    today = datetime.datetime.now()
    year_month = today.strftime('%Y%m')
    upload_path = os.path.join(UPLOAD_FOLDER, year_month)
    os.makedirs(upload_path, exist_ok=True)
    
    # 保存文件
    file_path = os.path.join(upload_path, unique_filename)
    file.save(file_path)
    
    # 返回可访问的URL路径
    url = f"/uploads/{year_month}/{unique_filename}"
    
    return api_response(data={'url': url})

# 静态文件服务
@bp.route('/uploads/<path:filename>')
def uploaded_file(filename):
    """提供上传文件的访问"""
    return send_from_directory(UPLOAD_FOLDER, filename)