"""用户收藏商家"""
import datetime

from extensions import db


class UserFavoriteMerchant(db.Model):
    __tablename__ = "user_favorite_merchant"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey("merchant.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("user_id", "merchant_id", name="_user_merchant_uc"),)

    user = db.relationship("User", back_populates="favorite_entries")
    merchant = db.relationship("Merchant")

    def __repr__(self):
        return f"<UserFavoriteMerchant User {self.user_id} - Merchant {self.merchant_id}>"
