"""
主链路：用户登录 → 下单(模拟支付) → 商家登录 → 接单 → 用户订单状态为已接单。
"""

from extensions import db
from models import Address, FoodCategory, FoodItem, Merchant, User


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
