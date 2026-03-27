"""订单分账记录（用户确认收货时生成，菜价扣佣后入账商家 balance）"""
import datetime

from extensions import db


class OrderSettlement(db.Model):
    __tablename__ = "order_settlement"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False, unique=True)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    # 菜价合计（订单行小计之和，不含配送费）——佣金计算基数
    food_subtotal = db.Column(db.Float, nullable=False)
    delivery_fee = db.Column(db.Float, nullable=False, default=0)
    order_total = db.Column(db.Float, nullable=False)
    commission_rate_percent = db.Column(db.Float, nullable=False)
    commission_amount = db.Column(db.Float, nullable=False)
    merchant_payable = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    order = db.relationship("Order", backref=db.backref("settlement", uselist=False))
    merchant = db.relationship("Merchant", backref="order_settlements")
