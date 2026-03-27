"""SQLite 存量库结构补丁（幂等）"""
import datetime

from sqlalchemy import inspect, or_, text

from extensions import db


def ensure_user_password_auth_columns(app) -> None:
    """为已有 SQLite 库幂等补充 user.username / user.password_hash"""
    uri = (app.config.get("SQLALCHEMY_DATABASE_URI") or "").lower()
    if "sqlite" not in uri:
        return
    try:
        inspector = inspect(db.engine)
        if not inspector.has_table("user"):
            return
        cols = {c["name"] for c in inspector.get_columns("user")}
        with db.engine.begin() as conn:
            if "username" not in cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN username VARCHAR(64)"))
            if "password_hash" not in cols:
                conn.execute(text("ALTER TABLE user ADD COLUMN password_hash VARCHAR(256)"))
    except Exception as e:
        print("[ensure_user_password_auth_columns] 跳过或失败:", e)


def ensure_order_group_order_participant_id(app) -> None:
    """为已有 SQLite 库幂等补充 order.group_order_participant_id（拼单多席位）"""
    uri = (app.config.get("SQLALCHEMY_DATABASE_URI") or "").lower()
    if "sqlite" not in uri:
        return
    try:
        inspector = inspect(db.engine)
        if not inspector.has_table("order"):
            return
        cols = {c["name"] for c in inspector.get_columns("order")}
        with db.engine.begin() as conn:
            if "group_order_participant_id" not in cols:
                conn.execute(
                    text(
                        'ALTER TABLE "order" ADD COLUMN group_order_participant_id INTEGER'
                    )
                )
    except Exception as e:
        print("[ensure_order_group_order_participant_id] 跳过或失败:", e)


def ensure_order_status_data_consistency(app) -> None:
    """
    与前后端约定对齐的订单状态修正（任意数据库上幂等，测试环境跳过）。
    与 scripts/normalize_order_history.py 中「安全修复」一致。
    """
    if app.config.get("TESTING"):
        return
    try:
        from models import GroupOrder, Order
    except Exception as e:
        print("[ensure_order_status_data_consistency] 模型未就绪，跳过:", e)
        return
    try:
        with app.app_context():
            if not inspect(db.engine).has_table("order"):
                return

            changed = 0
            for o in Order.query.filter(
                Order.status == 0, Order.paid_at.isnot(None)
            ).all():
                o.status = 1
                changed += 1

            now = datetime.datetime.utcnow()
            q = Order.query.join(
                GroupOrder, Order.group_order_id == GroupOrder.id
            ).filter(
                GroupOrder.status == 2,
                Order.status == 0,
            )
            for o in q.all():
                o.status = 1
                if o.paid_at is None:
                    o.paid_at = now
                changed += 1

            for o in Order.query.filter(
                or_(Order.status < 0, Order.status > 5)
            ).all():
                o.status = 0
                changed += 1

            if changed:
                db.session.commit()
                print(
                    f"[ensure_order_status_data_consistency] 已修正 {changed} 条订单状态相关字段"
                )
    except Exception as e:
        print("[ensure_order_status_data_consistency] 跳过或失败:", e)


def ensure_default_campus_buildings(app) -> None:
    """
    若 campus 表为空，写入默认校区与楼栋，供 /api/config/campus 与地址编辑页使用。
    与 run.py 中示例地址「东校区 / 1号宿舍楼」一致；已有数据时不修改。
    """
    if app.config.get("TESTING"):
        return
    try:
        from models import Building, Campus

        if Campus.query.count() > 0:
            return

        c = Campus(name="东校区")
        db.session.add(c)
        db.session.flush()
        for bname in ("1号宿舍楼", "2号宿舍楼", "图书馆", "食堂"):
            db.session.add(Building(name=bname, campus_id=c.id))
        db.session.commit()
        print("[ensure_default_campus_buildings] 已写入默认校区「东校区」及楼栋")
    except Exception as e:
        db.session.rollback()
        print("[ensure_default_campus_buildings] 跳过或失败:", e)


def ensure_merchant_balance_column(app) -> None:
    """SQLite 存量库：merchant.balance（确认收货分账累计）"""
    uri = (app.config.get("SQLALCHEMY_DATABASE_URI") or "").lower()
    if "sqlite" not in uri:
        return
    try:
        inspector = inspect(db.engine)
        if not inspector.has_table("merchant"):
            return
        cols = {c["name"] for c in inspector.get_columns("merchant")}
        with db.engine.begin() as conn:
            if "balance" not in cols:
                conn.execute(text("ALTER TABLE merchant ADD COLUMN balance REAL NOT NULL DEFAULT 0"))
                print("[ensure_merchant_balance_column] 已为 merchant 增加 balance")
    except Exception as e:
        print("[ensure_merchant_balance_column] 跳过或失败:", e)


def ensure_system_setting_columns(app) -> None:
    """SQLite 存量库：为 system_setting 补充 description 列（value 在 SQLite 中已可为 TEXT）"""
    uri = (app.config.get("SQLALCHEMY_DATABASE_URI") or "").lower()
    if "sqlite" not in uri:
        return
    try:
        inspector = inspect(db.engine)
        if not inspector.has_table("system_setting"):
            return
        cols = {c["name"] for c in inspector.get_columns("system_setting")}
        with db.engine.begin() as conn:
            if "description" not in cols:
                conn.execute(
                    text("ALTER TABLE system_setting ADD COLUMN description VARCHAR(255)")
                )
                print("[ensure_system_setting_columns] 已为 system_setting 增加 description")
    except Exception as e:
        print("[ensure_system_setting_columns] 跳过或失败:", e)


def ensure_system_settings_defaults(app) -> None:
    """按 settings_catalog 幂等补齐 system_setting 缺省行（非 TESTING）"""
    if app.config.get("TESTING"):
        return
    try:
        from services.app_settings import seed_missing_settings

        seed_missing_settings(app)
    except Exception as e:
        print("[ensure_system_settings_defaults] 跳过或失败:", e)


def init_db_tables(app) -> None:
    """创建全部表并执行 SQLite 补丁"""
    with app.app_context():
        db.create_all()
        ensure_merchant_balance_column(app)
        ensure_system_setting_columns(app)
        ensure_user_password_auth_columns(app)
        ensure_order_group_order_participant_id(app)
        ensure_order_status_data_consistency(app)
        ensure_default_campus_buildings(app)
        ensure_system_settings_defaults(app)

