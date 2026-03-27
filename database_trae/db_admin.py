# 校园外卖拼单平台 - 数据库管理界面
# 基于Flask-Admin的后端数据库可视化操作界面

from flask import Flask, redirect, url_for, request, flash
from flask_admin import Admin as FlaskAdmin, BaseView, expose, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_admin.form import SecureForm
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from wtforms import PasswordField

# 导入应用及数据库模型
from app import app, db
from app import User, Address, Merchant, FoodCategory, FoodItem, CartItem
from app import GroupOrder, GroupOrderParticipant, GroupOrderItem
from app import Order, OrderItem, OrderTimeline, OrderRating, OrderSettlement
from app import Campus, Building
from models import SystemSetting

# 设置登录管理
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'admin_login'

# 创建管理员模型
class AdminAccount(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# 创建AdminAccount表（如果不存在）
with app.app_context():
    db.create_all()
    # 创建默认管理员账户（如果不存在）
    if not AdminAccount.query.filter_by(username='admin').first():
        admin_user = AdminAccount(username='admin')
        admin_user.set_password('admin123')  # 初始密码，应在生产环境中修改
        db.session.add(admin_user)
        db.session.commit()

@login_manager.user_loader
def load_user(user_id):
    return AdminAccount.query.get(int(user_id))

# 访问控制
class SecureModelView(ModelView):
    form_base_class = SecureForm
    
    def is_accessible(self):
        return current_user.is_authenticated
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('admin_login', next=request.url))

# 自定义首页视图
class AdminHomeView(AdminIndexView):
    def __init__(self, name=None, category=None, endpoint=None, url=None):
        super(AdminHomeView, self).__init__(name=name, category=category,
                                          endpoint=endpoint, url=url)
    
    @expose('/')
    def index(self):
        if not current_user.is_authenticated:
            return redirect(url_for('admin_login'))
        return self.render('admin/index.html')

# 创建管理界面
admin = FlaskAdmin(app, name='校园外卖拼单平台管理系统', template_mode='bootstrap4', 
              index_view=AdminHomeView(name='首页', url='/admin'))

# 用户模型视图
class UserModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'openid': 'OpenID',
        'nickname': '昵称',
        'avatar': '头像',
        'gender': '性别',
        'phone': '电话',
        'campus': '校区',
        'created_at': '创建时间',
        'addresses': '地址',
        'orders': '订单',
        'cart_items': '购物车',
        'group_orders': '拼单'
    }
    column_formatters = {
        'gender': lambda v, c, m, p: {0: '未知', 1: '男', 2: '女'}.get(m.gender, '未知')
    }
    column_searchable_list = ['nickname', 'phone']
    column_filters = ['campus', 'created_at']
    column_exclude_list = ['openid', 'avatar']

# 商家模型视图
class MerchantModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'username': '用户名',
        'password_hash': '密码哈希',
        'openid': 'OpenID',
        'name': '商家名称',
        'logo': 'Logo',
        'description': '描述',
        'address': '地址',
        'phone': '电话',
        'business_hours': '营业时间',
        'status': '状态',
        'min_price': '起送价',
        'delivery_fee': '配送费',
        'category': '分类',
        'balance': '可结算余额(确认收货累计)',
        'created_at': '创建时间',
        'food_categories': '菜品分类',
        'food_items': '菜品',
        'orders': '订单'
    }
    column_formatters = {
        'status': lambda v, c, m, p: {0: '休息中', 1: '正常营业'}.get(m.status, '未知')
    }
    column_searchable_list = ['name', 'phone']
    column_filters = ['category', 'status', 'created_at']
    form_excluded_columns = ['password_hash', 'openid']
    form_extra_fields = {
        'password': PasswordField('密码')
    }
    
    def on_model_change(self, form, model, is_created):
        if form.password.data:
            model.set_password(form.password.data)

# 菜品分类模型视图
class FoodCategoryModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'merchant_id': '商家ID',
        'merchant': '商家',
        'name': '分类名称',
        'sort_order': '排序',
        'food_items': '菜品'
    }
    column_searchable_list = ['name']
    column_filters = ['merchant.name']

# 菜品模型视图
class FoodItemModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'merchant_id': '商家ID',
        'merchant': '商家',
        'category_id': '分类ID',
        'category': '分类',
        'name': '菜品名称',
        'description': '描述',
        'price': '价格',
        'image_url': '图片URL',
        'status': '状态',
        'sales': '销量',
        'rating': '评分',
        'created_at': '创建时间'
    }
    column_formatters = {
        'status': lambda v, c, m, p: {0: '下架', 1: '上架'}.get(m.status, '未知')
    }
    column_searchable_list = ['name']
    column_filters = ['category.name', 'merchant.name', 'status', 'created_at']

# 订单模型视图
class OrderModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'order_no': '订单号',
        'user_id': '用户ID',
        'user': '用户',
        'merchant_id': '商家ID',
        'merchant': '商家',
        'group_order_id': '拼单ID',
        'group_order': '拼单',
        'address_id': '地址ID',
        'address': '地址',
        'status': '状态',
        'total_price': '总价',
        'delivery_fee': '配送费',
        'payment_method': '支付方式',
        'paid_at': '支付时间',
        'remark': '备注',
        'created_at': '创建时间',
        'items': '订单项',
        'timeline': '时间线'
    }
    column_formatters = {
        'status': lambda v, c, m, p: m.status_text
    }
    column_searchable_list = ['order_no']
    column_filters = ['status', 'created_at', 'merchant.name']

# 添加视图
admin.add_view(UserModelView(User, db.session, name='用户管理'))
admin.add_view(MerchantModelView(Merchant, db.session, name='商家管理'))
admin.add_view(FoodCategoryModelView(FoodCategory, db.session, name='菜品分类管理'))
admin.add_view(FoodItemModelView(FoodItem, db.session, name='菜品管理'))
admin.add_view(OrderModelView(Order, db.session, name='订单管理'))


class OrderSettlementModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'order_id': '订单ID',
        'merchant_id': '商家ID',
        'food_subtotal': '菜价合计',
        'delivery_fee': '配送费(快照)',
        'order_total': '订单总额(快照)',
        'commission_rate_percent': '佣金比例%',
        'commission_amount': '佣金金额',
        'merchant_payable': '入账商家净额',
        'created_at': '分账时间',
    }
    column_list = [
        'id',
        'order_id',
        'merchant_id',
        'food_subtotal',
        'commission_amount',
        'merchant_payable',
        'created_at',
    ]
    can_create = False
    can_edit = True
    can_delete = False

    def after_model_change(self, form, model, is_created):
        try:
            from services.order_settlement import notify_console_settlement_updated

            notify_console_settlement_updated(model)
        except Exception:
            pass


admin.add_view(
    OrderSettlementModelView(OrderSettlement, db.session, name='订单分账记录')
)
admin.add_view(SecureModelView(OrderItem, db.session, name='订单项管理'))
admin.add_view(SecureModelView(OrderTimeline, db.session, name='订单时间线'))
admin.add_view(SecureModelView(OrderRating, db.session, name='订单评价'))
admin.add_view(SecureModelView(Address, db.session, name='地址管理'))
admin.add_view(SecureModelView(CartItem, db.session, name='购物车项'))
admin.add_view(SecureModelView(GroupOrder, db.session, name='拼单管理'))
admin.add_view(SecureModelView(GroupOrderParticipant, db.session, name='拼单参与者'))
admin.add_view(SecureModelView(GroupOrderItem, db.session, name='拼单项'))
admin.add_view(SecureModelView(Campus, db.session, name='校区管理'))
admin.add_view(SecureModelView(Building, db.session, name='楼栋管理'))


class SystemSettingModelView(SecureModelView):
    column_labels = {
        'id': 'ID',
        'key': '键',
        'value': '值',
        'description': '说明',
        'updated_at': '更新时间',
    }
    column_list = ['key', 'value', 'description', 'updated_at']
    column_searchable_list = ['key', 'description']
    can_create = True
    can_delete = False

    def after_model_change(self, form, model, is_created):
        try:
            from services.app_settings import invalidate_setting_cache

            invalidate_setting_cache(getattr(model, 'key', None))
        except Exception:
            pass


admin.add_view(
    SystemSettingModelView(SystemSetting, db.session, name='全局配置(system_setting)')
)

# 登录、登出路由
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for('admin.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin_user = AdminAccount.query.filter_by(username=username).first()
        
        if admin_user and admin_user.check_password(password):
            login_user(admin_user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('admin.index'))
        else:
            flash('用户名或密码错误')
    
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>管理员登录</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
        <style>
            body {
                background-color: #f8f9fa;
                padding-top: 40px;
                padding-bottom: 40px;
                height: 100vh;
            }
            .login-form {
                width: 100%;
                max-width: 330px;
                padding: 15px;
                margin: auto;
                background-color: white;
                border-radius: 5px;
                box-shadow: 0 0 10px rgba(0,0,0,0.1);
            }
            .login-form .form-control {
                position: relative;
                box-sizing: border-box;
                height: auto;
                padding: 10px;
                font-size: 16px;
            }
            .login-form .form-control:focus {
                z-index: 2;
            }
            .login-form input[type="text"] {
                margin-bottom: -1px;
                border-bottom-right-radius: 0;
                border-bottom-left-radius: 0;
            }
            .login-form input[type="password"] {
                margin-bottom: 10px;
                border-top-left-radius: 0;
                border-top-right-radius: 0;
            }
        </style>
    </head>
    <body class="text-center">
        <form class="login-form" method="post">
            <h1 class="h3 mb-3 font-weight-normal">校园外卖拼单平台</h1>
            <h2 class="h4 mb-3 font-weight-normal">管理员登录</h2>
            <input type="text" name="username" class="form-control" placeholder="用户名" required autofocus>
            <input type="password" name="password" class="form-control" placeholder="密码" required>
            <button class="btn btn-lg btn-primary btn-block mt-3" type="submit">登录</button>
            <p class="mt-5 mb-3 text-muted">&copy; 2023 校园外卖拼单平台</p>
        </form>
    </body>
    </html>
    '''

@app.route('/admin/logout')
@login_required
def admin_logout():
    logout_user()
    return redirect(url_for('admin_login'))

if __name__ == '__main__':
    app.run(debug=True, port=5001) 