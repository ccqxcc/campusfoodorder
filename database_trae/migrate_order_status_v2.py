"""
一次性迁移订单状态编码（已整合进脚本，请优先使用）：

  python scripts/normalize_order_history.py --apply --legacy-v2

以下说明保留供对照。直接运行本文件仍会执行旧逻辑（无补丁表，重复执行会误伤数据）。

旧编码：
- 0: 待支付
- 1: 待接单
- 2: 已接单
- 3: 已完成
- 4: 已取消

新编码：
- 0: 待支付
- 1: 待接单
- 2: 已接单
- 3: 已配送
- 4: 已完成
- 5: 已取消

迁移规则（仅针对历史数据）：
- status=4 -> 5
- status=3 -> 4
"""

from app import app, db, Order


def run():
    moved_cancelled = 0
    moved_completed = 0

    with app.app_context():
        cancelled_orders = Order.query.filter_by(status=4).all()
        for o in cancelled_orders:
            o.status = 5
            moved_cancelled += 1

        completed_orders = Order.query.filter_by(status=3).all()
        for o in completed_orders:
            o.status = 4
            moved_completed += 1

        db.session.commit()

    print("状态迁移完成：")
    print(f"- 已取消: 4 -> 5 数量: {moved_cancelled}")
    print(f"- 已完成: 3 -> 4 数量: {moved_completed}")


if __name__ == "__main__":
    run()

