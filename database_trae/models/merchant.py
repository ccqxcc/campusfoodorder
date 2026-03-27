"""商家与菜品"""
import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


class Merchant(db.Model):
    """商家模型"""

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password_hash = db.Column(db.String(128))
    openid = db.Column(db.String(100), unique=True)
    name = db.Column(db.String(100), nullable=False)
    logo = db.Column(db.String(500))
    description = db.Column(db.Text)
    address = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    business_hours = db.Column(db.String(50))
    status = db.Column(db.Integer, default=1)
    min_price = db.Column(db.Float, default=0)
    delivery_fee = db.Column(db.Float, default=0)
    # 用户确认收货后累加的可结算菜款净额（已扣平台佣金）
    balance = db.Column(db.Float, default=0, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    food_categories = db.relationship("FoodCategory", backref="merchant", lazy=True)
    food_items = db.relationship("FoodItem", backref="merchant", lazy=True)
    orders = db.relationship("Order", backref="merchant", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class FoodCategory(db.Model):
    """菜品分类模型"""

    id = db.Column(db.Integer, primary_key=True)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    sort_order = db.Column(db.Integer, default=0)

    food_items = db.relationship("FoodItem", backref="category", lazy=True)


class FoodItem(db.Model):
    """菜品模型"""

    id = db.Column(db.Integer, primary_key=True)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("food_category.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    image_url = db.Column(db.String(500))
    status = db.Column(db.Integer, default=1)
    sales = db.Column(db.Integer, default=0)
    rating = db.Column(db.Float, default=5.0)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
