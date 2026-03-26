"""
诊断数据库中“拼单订单但无商品/0元”的原因。

输出内容：
- Order：id、order_no、user_id、merchant_id、group_order_id、status、total_price
- 订单项数量：OrderItem数量
- 对应拼单参与者：GroupOrderParticipant 是否存在
- 参与者拼单项数量：GroupOrderItem数量
- 如果参与者不存在：同一group_order_id下其它参与者的 items 数量（最多打印前3个）
"""

from app import app, db
from app import Order, OrderItem, GroupOrderParticipant, GroupOrderItem, GroupOrder


def main():
    with app.app_context():
        orders = Order.query.filter(
            Order.group_order_id.isnot(None),
            (Order.total_price.is_(None)) | (Order.total_price <= 0)
        ).order_by(Order.created_at.desc()).limit(50).all()

        print(f"候选订单数量: {len(orders)}")
        if not orders:
            return

        for o in orders:
            order_items_count = OrderItem.query.filter_by(order_id=o.id).count()
            participant = GroupOrderParticipant.query.filter_by(
                group_order_id=o.group_order_id,
                user_id=o.user_id
            ).first()

            if participant:
                participant_items_count = GroupOrderItem.query.filter_by(
                    participant_id=participant.id
                ).count()
                participant_info = {
                    "participant_id": participant.id,
                    "participant_is_creator": bool(participant.is_creator),
                    "participant_items_count": participant_items_count,
                }
            else:
                participant_info = None

            group_order = GroupOrder.query.get(o.group_order_id)
            group_participants = []
            if not participant:
                # 参与者缺失：展示同一拼单下其它参与者，帮助判断user_id关联是否错了
                all_participants = GroupOrderParticipant.query.filter_by(group_order_id=o.group_order_id).all()
                for p in all_participants[:3]:
                    p_items_count = GroupOrderItem.query.filter_by(participant_id=p.id).count()
                    group_participants.append({
                        "participant_id": p.id,
                        "user_id": p.user_id,
                        "is_creator": bool(p.is_creator),
                        "items_count": p_items_count
                    })

            print("-----")
            print(f"order_id={o.id} order_no={o.order_no}")
            print(f"user_id={o.user_id} merchant_id={o.merchant_id} group_order_id={o.group_order_id}")
            print(f"status={o.status} total_price={o.total_price} created_at={getattr(o.created_at,'strftime',lambda x:o.created_at)('%Y-%m-%d %H:%M:%S') if o.created_at else None}")
            print(f"order_items_count={order_items_count}")
            print(f"group_order_status={(group_order.status if group_order else None)} required_persons={(group_order.required_persons if group_order else None)})")
            print(f"participant_info={participant_info}")
            if not participant and group_participants:
                print(f"other_group_participants_sample={group_participants}")


if __name__ == "__main__":
    main()

