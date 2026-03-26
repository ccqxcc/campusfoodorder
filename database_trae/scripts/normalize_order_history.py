#!/usr/bin/env python3
"""
订单历史数据与前后端状态约定对齐（幂等修复 + 可选一次性旧编码迁移）。

当前约定（与 models/order.py、商家/学生端一致）：
  0 待支付 | 1 待接单 | 2 已接单 | 3 已配送 | 4 已完成 | 5 已取消

用法（在 database_trae 目录下执行）：
  python scripts/normalize_order_history.py              # 仅预览
  python scripts/normalize_order_history.py --apply      # 写入：安全修复（推荐发版/联调前执行）
  python scripts/normalize_order_history.py --apply --legacy-v2
      # 额外执行「旧版状态码」一次性迁移（仅确认是老库时执行一次）

警告：--legacy-v2 会将「当前」status=4 全部改为 5、status=3 全部改为 4。
仅适用于旧编码库（旧版 4=已取消、3=已完成）。新库若已有「已完成=4」切勿使用。
"""

from __future__ import annotations

import argparse
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from sqlalchemy import inspect, or_, text

from app import app, db
from models import GroupOrder, Order

PATCH_TABLE = "app_data_patches"
LEGACY_PATCH_ID = "order_status_v2_legacy"


def _is_sqlite() -> bool:
    return "sqlite" in (app.config.get("SQLALCHEMY_DATABASE_URI") or "").lower()


def _patch_table_exists() -> bool:
    try:
        return inspect(db.engine).has_table(PATCH_TABLE)
    except Exception:
        return False


def _ensure_patch_table() -> None:
    if not _is_sqlite():
        raise SystemExit("--legacy-v2 的补丁表当前仅支持 SQLite，请改用 ORM 手工迁移。")
    with db.engine.begin() as conn:
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS {PATCH_TABLE} (
                    patch_id VARCHAR(64) PRIMARY KEY,
                    applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )


def _legacy_patch_applied() -> bool:
    if not _patch_table_exists():
        return False
    try:
        with db.engine.connect() as conn:
            r = conn.execute(
                text(f"SELECT 1 FROM {PATCH_TABLE} WHERE patch_id = :p"),
                {"p": LEGACY_PATCH_ID},
            ).fetchone()
            return r is not None
    except Exception:
        return False


def _record_legacy_patch() -> None:
    with db.engine.begin() as conn:
        conn.execute(
            text(f"INSERT INTO {PATCH_TABLE} (patch_id) VALUES (:p)"),
            {"p": LEGACY_PATCH_ID},
        )


def preview_and_apply_repairs(*, apply: bool) -> dict:
    """
    安全、可重复执行：
    - 已写入 paid_at 仍为待支付(0) -> 待接单(1)
    - 拼单已成团(group_order.status=2) 订单仍为 0 -> 1，并补 paid_at
    - status 不在 0..5 -> 置 0
    """
    import datetime as dt

    stats = {"paid_but_zero": 0, "group_done_but_zero": 0, "clamped": 0}

    with app.app_context():
        q1 = Order.query.filter(Order.status == 0, Order.paid_at.isnot(None))
        stats["paid_but_zero"] = q1.count()
        if apply and stats["paid_but_zero"]:
            for o in q1.all():
                o.status = 1

        q2 = Order.query.join(GroupOrder, Order.group_order_id == GroupOrder.id).filter(
            GroupOrder.status == 2,
            Order.status == 0,
        )
        stats["group_done_but_zero"] = q2.count()
        if apply and stats["group_done_but_zero"]:
            now = dt.datetime.utcnow()
            for o in q2.all():
                o.status = 1
                if o.paid_at is None:
                    o.paid_at = now

        q3 = Order.query.filter(or_(Order.status < 0, Order.status > 5))
        stats["clamped"] = q3.count()
        if apply and stats["clamped"]:
            for o in q3.all():
                o.status = 0

        if apply and (
            stats["paid_but_zero"] or stats["group_done_but_zero"] or stats["clamped"]
        ):
            db.session.commit()

    return stats


def preview_and_apply_legacy_v2(*, apply: bool) -> dict:
    """旧编码 -> 新编码（SQLite 补丁表保证只执行一次）。"""
    stats = {"cancel_4_to_5": 0, "done_3_to_4": 0, "skipped_patch": False}

    with app.app_context():
        if _legacy_patch_applied():
            stats["skipped_patch"] = True
            return stats

        stats["cancel_4_to_5"] = Order.query.filter_by(status=4).count()
        stats["done_3_to_4"] = Order.query.filter_by(status=3).count()

        if not apply:
            return stats

        _ensure_patch_table()

        if stats["cancel_4_to_5"]:
            Order.query.filter_by(status=4).update(
                {Order.status: 5}, synchronize_session=False
            )
        if stats["done_3_to_4"]:
            Order.query.filter_by(status=3).update(
                {Order.status: 4}, synchronize_session=False
            )
        db.session.commit()
        _record_legacy_patch()

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="订单历史数据与状态约定对齐",
        epilog="切勿在新数据已使用「已完成=4」的库上执行 --legacy-v2。",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="写入数据库（默认仅预览数量）",
    )
    parser.add_argument(
        "--legacy-v2",
        action="store_true",
        help="一次性旧版状态码迁移（已记录补丁后自动跳过）",
    )
    args = parser.parse_args()
    apply = args.apply

    with app.app_context():
        if not inspect(db.engine).has_table("order"):
            print("未找到 order 表，跳过。")
            return 0

    print("=== 订单状态修复（幂等，与前后端约定一致）===")
    rstats = preview_and_apply_repairs(apply=apply)
    for k, label in (
        ("paid_but_zero", "已付(paid_at 非空)仍为待支付(0) -> 待接单(1)"),
        ("group_done_but_zero", "拼单已成团仍为待支付(0) -> 待接单(1)"),
        ("clamped", "非法 status 归一为 0"),
    ):
        n = rstats[k]
        tag = " [已写入]" if apply and n else ""
        print(f"  {label}: {n} 条{tag}")

    if args.legacy_v2:
        print("=== 旧版状态码迁移（慎用，见脚本顶部说明）===")
        if not _is_sqlite():
            print("  非 SQLite，跳过 legacy-v2。")
        else:
            lstats = preview_and_apply_legacy_v2(apply=apply)
            if lstats.get("skipped_patch"):
                print(f"  已存在补丁 {LEGACY_PATCH_ID}，跳过。")
            elif not apply:
                print(
                    f"  将把 status=4 改为 5(已取消): {lstats['cancel_4_to_5']} 条"
                )
                print(
                    f"  将把 status=3 改为 4(已完成): {lstats['done_3_to_4']} 条"
                )
            else:
                print(
                    f"  status 4->5: {lstats['cancel_4_to_5']} 条, 3->4: {lstats['done_3_to_4']} 条 [已写入并记录补丁]"
                )

    if not apply:
        print("\n预览结束。写入请执行: python scripts/normalize_order_history.py --apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
