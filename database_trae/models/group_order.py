"""拼单"""
import datetime

from extensions import db


class GroupOrder(db.Model):
    """拼单模型"""

    id = db.Column(db.Integer, primary_key=True)
    share_code = db.Column(db.String(20), unique=True, nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    address_id = db.Column(db.Integer, db.ForeignKey("address.id"), nullable=False)
    required_persons = db.Column(db.Integer, default=2)
    deadline = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.Integer, default=0)
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    merchant = db.relationship("Merchant")
    address = db.relationship("Address")
    participants = db.relationship("GroupOrderParticipant", backref="group_order", lazy=True)
    orders = db.relationship("Order", backref="group_order", lazy=True)

    @property
    def current_persons(self):
        return len(self.participants)

    @property
    def is_full(self):
        return self.current_persons >= self.required_persons


class GroupOrderParticipant(db.Model):
    """拼单参与者模型"""

    id = db.Column(db.Integer, primary_key=True)
    group_order_id = db.Column(db.Integer, db.ForeignKey("group_order.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    is_creator = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    user = db.relationship("User")
    items = db.relationship("GroupOrderItem", backref="participant", lazy=True)


class GroupOrderItem(db.Model):
    """拼单项模型"""

    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.Integer, db.ForeignKey("group_order_participant.id"), nullable=False)
    food_id = db.Column(db.Integer, db.ForeignKey("food_item.id"), nullable=False)
    quantity = db.Column(db.Integer, default=1)
    price = db.Column(db.Float, nullable=False)

    food = db.relationship("FoodItem")
