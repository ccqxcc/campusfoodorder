# 校园外卖拼单平台 - 主入口文件
# 路由与 WebSocket 在 app_factory.create_app 中注册

from app import app, db
import os

# 创建数据库表（启动时 create_app 已执行 init_db_tables；此处供手动再跑一遍）
def create_tables():
    """确保所有数据库表已创建"""
    from models.sqlite_fixes import init_db_tables

    init_db_tables(app)


# 添加示例数据的函数
def add_sample_data():
    """添加示例数据，方便测试"""
    from models import User, Merchant, FoodCategory, FoodItem, Address

    # 检查是否已有数据
    if User.query.count() > 0 or Merchant.query.count() > 0:
        return

    # 创建示例用户
    user = User(
        openid='sample_openid_123',
        nickname='测试用户',
        avatar='https://via.placeholder.com/100',
        gender=1,
        phone='13800138000',
        campus='东校区'
    )
    db.session.add(user)

    # 创建示例地址
    address = Address(
        user=user,
        name='张三',
        phone='13800138000',
        gender=1,
        campus='东校区',
        building='1号宿舍楼',
        room='101',
        is_default=True
    )
    db.session.add(address)

    # 创建示例商家
    merchant = Merchant(
        username='merchant1',
        name='示例餐厅',
        logo='https://via.placeholder.com/200',
        description='这是一家示例餐厅，提供各种美食。',
        address='校园东路123号',
        phone='13900139000',
        business_hours='09:00-22:00',
        status=1,
        min_price=15,
        delivery_fee=3,
        category='中式快餐'
    )
    merchant.set_password('password123')
    db.session.add(merchant)

    # 提交以获取ID
    db.session.commit()

    # 创建示例菜品分类
    categories = [
        FoodCategory(merchant=merchant, name='热销套餐', sort_order=1),
        FoodCategory(merchant=merchant, name='招牌小吃', sort_order=2),
        FoodCategory(merchant=merchant, name='饮品甜点', sort_order=3)
    ]
    db.session.add_all(categories)
    db.session.commit()

    # 创建示例菜品
    foods = [
        # 热销套餐
        FoodItem(
            merchant=merchant,
            category=categories[0],
            name='宫保鸡丁套餐',
            description='麻辣鲜香，口感丰富',
            price=28.5,
            image_url='https://via.placeholder.com/300',
            status=1,
            sales=58,
            rating=4.9
        ),
        FoodItem(
            merchant=merchant,
            category=categories[0],
            name='回锅肉套餐',
            description='肥而不腻，入口即化',
            price=32.0,
            image_url='https://via.placeholder.com/300',
            status=1,
            sales=45,
            rating=4.8
        ),
        # 招牌小吃
        FoodItem(
            merchant=merchant,
            category=categories[1],
            name='酸辣土豆丝',
            description='爽脆开胃',
            price=12.5,
            image_url='https://via.placeholder.com/300',
            status=1,
            sales=30,
            rating=4.7
        ),
        FoodItem(
            merchant=merchant,
            category=categories[1],
            name='麻婆豆腐',
            description='麻辣鲜香，豆腐嫩滑',
            price=16.0,
            image_url='https://via.placeholder.com/300',
            status=1,
            sales=25,
            rating=4.6
        ),
        # 饮品甜点
        FoodItem(
            merchant=merchant,
            category=categories[2],
            name='珍珠奶茶',
            description='香浓奶茶，弹牙珍珠',
            price=9.0,
            image_url='https://via.placeholder.com/300',
            status=1,
            sales=40,
            rating=4.5
        ),
        FoodItem(
            merchant=merchant,
            category=categories[2],
            name='红豆双皮奶',
            description='香甜红豆，滑嫩双皮奶',
            price=12.0,
            image_url='https://via.placeholder.com/300',
            status=1,
            sales=35,
            rating=4.7
        )
    ]
    db.session.add_all(foods)
    db.session.commit()

    print('示例数据添加成功！')

# 如果直接运行此文件，则启动应用
if __name__ == '__main__':
    with app.app_context():
        create_tables()
        if not os.path.exists('campus_food.db'):
            add_sample_data()

    # 启动应用
    app.run(debug=True, host='0.0.0.0', port=5000)