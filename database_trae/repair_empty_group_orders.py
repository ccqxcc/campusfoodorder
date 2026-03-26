"""
一次性修复数据库中“0 元空订单”的脚本。

适用场景：
- group_order_id 不为空的订单
- 订单要么没有 OrderItem，要么 total_price <= 0

修复策略：
1) 先根据 order.items 是否为空决定是否重建订单项
2) 从 GroupOrderParticipant(participant) 的 items 重建 OrderItem
3) 重新计算 order.total_price = sum(item.price * item.quantity) + order.delivery_fee
"""

from app import app, db
from app import Order, OrderItem, GroupOrderParticipant
from app import OrderTimeline
from sqlalchemy import func


def repair():
    fixed_orders = 0
    rebuilt_orders = 0
    cancelled_unrepairable = 0
    skipped = 0

    with app.app_context():
        # 只修复拼单订单，避免影响单独下单的逻辑
        candidate_orders = db.session.query(Order).filter(
            Order.group_order_id.isnot(None)
        ).all()

        for order in candidate_orders:
            # items 为空或 total_price 异常才修复
            order_items_count = len(order.items) if order.items is not None else 0
            total_price_is_bad = (order.total_price is None) or (order.total_price <= 0)
            need_rebuild_items = (order_items_count == 0)

            if not need_rebuild_items and not total_price_is_bad:
                continue

            participant = GroupOrderParticipant.query.filter_by(
                group_order_id=order.group_order_id,
                user_id=order.user_id,
            ).first()

            # 无法重建的情况：参与者不存在或参与者 items 为空
            # 这类订单会导致商家看到“0元无商品待接单”，因此直接标记为已取消以从待接单消失
            if not participant or not participant.items:
                if order.status != 4:
                    order.status = 4
                    order.total_price = 0
                    db.session.add(OrderTimeline(
                        order_id=order.id,
                        status='cancelled',
                        description='自动修复：订单无商品数据'
                    ))
                    cancelled_unrepairable += 1
                    fixed_orders += 1
                else:
                    skipped += 1
                continue

            # 重建订单项（先删后建，避免重复/残留脏数据）
            if need_rebuild_items:
                rebuilt_orders += 1
                db.session.query(OrderItem).filter_by(order_id=order.id).delete()

                for group_item in participant.items:
                    db.session.add(OrderItem(
                        order_id=order.id,
                        food_id=group_item.food_id,
                        food_name=group_item.food.name,
                        food_image=group_item.food.image_url,
                        price=group_item.price,
                        quantity=group_item.quantity,
                    ))

            # 重新计算 total_price（不管是否重建都重新算一次）
            # 这里读取 order.items 需要刷新 session（简单做法：直接用 query 汇总）
            items_sum = db.session.query(
                func.sum(OrderItem.price * OrderItem.quantity)
            ).filter(OrderItem.order_id == order.id).scalar() or 0

            order.total_price = float(items_sum) + float(order.delivery_fee or 0)

            fixed_orders += 1

        db.session.commit()

    print("修复完成：")
    print(f"- 已修复/处理订单数: {fixed_orders}")
    print(f"- 重建订单项数: {rebuilt_orders}")
    print(f"- 已标记取消订单数: {cancelled_unrepairable}")
    print(f"- 跳过（无变化）: {skipped}")


if __name__ == "__main__":
    repair()

