"""校区与楼栋"""
from extensions import db


class Campus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    buildings = db.relationship("Building", backref="campus", lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Campus {self.name}>"


class Building(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    campus_id = db.Column(db.Integer, db.ForeignKey("campus.id"), nullable=False)

    def __repr__(self):
        return f"<Building {self.name} (Campus ID: {self.campus_id})>"
