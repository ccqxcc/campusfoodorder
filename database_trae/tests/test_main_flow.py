"""
主链路：用户登录 → 下单(模拟支付) → 商家登录 → 接单 → 用户订单状态为已接单。
"""

from extensions import db
from models import Address, FoodCategory, FoodItem, Merchant, OrderSettlement, User


def _seed_minimal_shop():
    m = Merchant(
        username="pytest_merchant",
        name="pytest店",
        address="校内",
        phone="13900000000",
        category="快餐",
        status=1,
        min_price=0,
        delivery_fee=1.0,
    )
    m.set_password("merchant_secret")
    db.session.add(m)
    db.session.flush()

    cat = FoodCategory(merchant_id=m.id, name="默认", sort_order=1)
    db.session.add(cat)
    db.session.flush()

    food = FoodItem(
        merchant_id=m.id,
        category_id=cat.id,
        name="测试饭",
        description="",
        price=10.0,
        image_url="",
        status=1,
        sales=0,
        rating=5.0,
    )
    db.session.add(food)

    u = User(openid="pytest_openid", username="pytest_student", nickname="测")
    u.set_password("user_secret")
    db.session.add(u)
    db.session.flush()

    addr = Address(
        user_id=u.id,
        name="测",
        phone="13800000000",
        campus="东校区",
        building="1号楼",
        room="101",
        is_default=True,
    )
    db.session.add(addr)
    db.session.commit()

    return u, m, food, addr


def test_user_order_merchant_accept_flow(client):
    with client.application.app_context():
        _seed_minimal_shop()

    # 用户登录
    r = client.post(
        "/api/user/login/password",
        json={"username": "pytest_student", "password": "user_secret"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["code"] == 200
    user_token = body["data"]["token"]

    # 商家登录
    r = client.post(
        "/api/merchant/login/password",
        json={"username": "pytest_merchant", "password": "merchant_secret"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["code"] == 200
    merchant_token = body["data"]["token"]

    with client.application.app_context():
        u = User.query.filter_by(username="pytest_student").first()
        m = Merchant.query.filter_by(username="pytest_merchant").first()
        food = FoodItem.query.filter_by(merchant_id=m.id).first()
        addr = Address.query.filter_by(user_id=u.id).first()
        mid, fid, aid = m.id, food.id, addr.id

    # 下单（模拟支付成功 → 待接单）
    r = client.post(
        "/api/payment/create",
        json={
            "merchant_id": mid,
            "address_id": aid,
            "items": [{"food_id": fid, "quantity": 1}],
            "remark": "pytest",
        },
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["code"] == 200
    order_id = body["data"]["order_id"]
    assert body["data"]["status"] == 1

    # 商家接单
    r = client.post(
        f"/api/merchant/orders/{order_id}/accept",
        headers={"Authorization": f"Bearer {merchant_token}"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["code"] == 200
    assert body["data"]["status"] == 2

    # 用户订单列表可见已接单
    r = client.get(
        "/api/orders",
        query_string={"page": 1, "per_page": 20},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["code"] == 200
    orders = body["data"]["orders"]
    mine = next((o for o in orders if o["id"] == order_id), None)
    assert mine is not None
    assert mine["status"] == 2


def test_confirm_receive_settlement_and_merchant_balance(client):
    """确认收货：菜价扣佣后入账商家 balance，并写入 order_settlement。"""
    with client.application.app_context():
        _seed_minimal_shop()

    r = client.post(
        "/api/user/login/password",
        json={"username": "pytest_student", "password": "user_secret"},
    )
    user_token = r.get_json()["data"]["token"]

    r = client.post(
        "/api/merchant/login/password",
        json={"username": "pytest_merchant", "password": "merchant_secret"},
    )
    merchant_token = r.get_json()["data"]["token"]

    with client.application.app_context():
        u = User.query.filter_by(username="pytest_student").first()
        m = Merchant.query.filter_by(username="pytest_merchant").first()
        food = FoodItem.query.filter_by(merchant_id=m.id).first()
        addr = Address.query.filter_by(user_id=u.id).first()
        mid, fid, aid = m.id, food.id, addr.id

    r = client.post(
        "/api/payment/create",
        json={
            "merchant_id": mid,
            "address_id": aid,
            "items": [{"food_id": fid, "quantity": 1}],
            "remark": "settle",
        },
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r.status_code == 200
    order_id = r.get_json()["data"]["order_id"]

    r = client.post(
        f"/api/merchant/orders/{order_id}/accept",
        headers={"Authorization": f"Bearer {merchant_token}"},
    )
    assert r.status_code == 200

    r = client.post(
        f"/api/merchant/orders/{order_id}/complete",
        headers={"Authorization": f"Bearer {merchant_token}"},
    )
    assert r.status_code == 200

    r = client.post(
        f"/api/orders/{order_id}/confirm",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["code"] == 200
    st = body["data"].get("settlement")
    assert st is not None
    assert st["food_subtotal"] == 10.0
    assert abs(st["commission_amount"] - 0.1) < 1e-6
    assert abs(st["merchant_credited"] - 9.9) < 1e-6

    with client.application.app_context():
        row = OrderSettlement.query.filter_by(order_id=order_id).first()
        assert row is not None
        assert row.commission_rate_percent == 1.0
        mer = Merchant.query.filter_by(id=mid).first()
        assert abs(float(mer.balance) - 9.9) < 1e-6


def test_orders_count_includes_pending_and_delivering(client):
    with client.application.app_context():
        _seed_minimal_shop()

    r = client.post(
        "/api/user/login/password",
        json={"username": "pytest_student", "password": "user_secret"},
    )
    user_token = r.get_json()["data"]["token"]

    r = client.get(
        "/api/orders/count",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert r.status_code == 200
    data = r.get_json()["data"]
    assert "pending_accept" in data
    assert "pending_delivery" in data
    assert "delivering" in data
