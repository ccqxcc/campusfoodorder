"""Flask 扩展（与 Application Factory 配合，避免循环导入）"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
