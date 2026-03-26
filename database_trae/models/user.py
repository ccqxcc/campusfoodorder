"""用户与地址"""
import datetime

from sqlalchemy.ext.associationproxy import association_proxy

from extensions import db


class User(db.Model):
    """用户模型"""

    id = db.Column(db.Integer, primary_key=True)
    openid = db.Column(db.String(100), unique=True, nullable=False)
    username = db.Column(db.String(64), unique=True, nullable=True, index=True)
    password_hash = db.Column(db.String(256), nullable=True)
    nickname = db.Column(db.String(100))
    avatar = db.Column(db.String(500))
    gender = db.Column(db.Integer, default=0)
    phone = db.Column(db.String(20))
    campus = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def set_password(self, password):
        from werkzeug.security import generate_password_hash

        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        from werkzeug.security import check_password_hash

        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    addresses = db.relationship("Address", backref="user", lazy=True)
    orders = db.relationship("Order", backref="user", lazy=True)
    cart_items = db.relationship("CartItem", backref="user", lazy=True)
    group_orders = db.relationship(
        "GroupOrder", backref="creator", lazy=True, foreign_keys="GroupOrder.creator_id"
    )
    favorite_entries = db.relationship(
        "UserFavoriteMerchant",
        back_populates="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    favorited_merchants = association_proxy("favorite_entries", "merchant")


class Address(db.Model):
    """用户地址模型"""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    gender = db.Column(db.Integer, default=0)
    campus = db.Column(db.String(50), nullable=False)
    building = db.Column(db.String(50), nullable=False)
    room = db.Column(db.String(20), nullable=False)
    is_default = db.Column(db.Boolean, default=False)

    @property
    def address_detail(self):
        return f"{self.campus}{self.building}{self.room}"
