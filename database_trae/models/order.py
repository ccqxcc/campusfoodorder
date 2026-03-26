"""订单与评价"""
import datetime

from extensions import db


class Order(db.Model):
    """订单模型"""

    id = db.Column(db.Integer, primary_key=True)
    order_no = db.Column(db.String(50), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    group_order_id = db.Column(db.Integer, db.ForeignKey("group_order.id"))
    # 拼单多席位（含同用户占多席）时，订单与具体参团记录绑定；旧数据为 NULL
    group_order_participant_id = db.Column(
        db.Integer, db.ForeignKey("group_order_participant.id"), nullable=True
    )
    address_id = db.Column(db.Integer, db.ForeignKey("address.id"), nullable=False)
    status = db.Column(db.Integer, default=0)
    total_price = db.Column(db.Float, nullable=False)
    delivery_fee = db.Column(db.Float, default=0)
    payment_method = db.Column(db.String(20), default="微信支付")
    paid_at = db.Column(db.DateTime)
    remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    address = db.relationship("Address")
    items = db.relationship("OrderItem", backref="order", lazy=True)
    timeline = db.relationship("OrderTimeline", backref="order", lazy=True)

    @property
    def is_group_order(self):
        return self.group_order_id is not None

    @property
    def status_text(self):
        status_map = {
            0: "待支付",
            1: "待接单",
            2: "已接单",
            3: "已配送",
            4: "已完成",
            5: "已取消",
        }
        return status_map.get(self.status, "未知状态")


class OrderItem(db.Model):
    """订单项模型"""

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    food_id = db.Column(db.Integer, db.ForeignKey("food_item.id"), nullable=False)
    food_name = db.Column(db.String(100), nullable=False)
    food_image = db.Column(db.String(500))
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, default=1)

    food = db.relationship("FoodItem")

    @property
    def subtotal(self):
        return self.price * self.quantity


class OrderTimeline(db.Model):
    """订单时间线模型"""

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(100))
    time = db.Column(db.DateTime, default=datetime.datetime.utcnow)


class OrderRating(db.Model):
    """订单评价模型"""

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    content = db.Column(db.Text)
    anonymous = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    order = db.relationship("Order")
    user = db.relationship("User")
    merchant = db.relationship("Merchant")
