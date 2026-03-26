# 校园外卖拼单平台 Flask 后端示例代码
# 此文件展示了如何配置Flask后端以便通过内网穿透被微信小程序访问

from flask import Flask, request, jsonify
from flask_cors import CORS  # 用于处理跨域请求
import json
import os

app = Flask(__name__)
# 启用CORS，允许跨域请求，这对微信小程序访问很重要
CORS(app, resources={r"/*": {"origins": "*"}})

# 模拟数据库
orders = []
products = [
    {"id": 1, "name": "奶茶", "price": 12, "shop": "一点点", "image": "milktea.jpg"},
    {"id": 2, "name": "炸鸡", "price": 15, "shop": "麦当劳", "image": "chicken.jpg"},
    {"id": 3, "name": "汉堡", "price": 20, "shop": "肯德基", "image": "burger.jpg"}
]

# 首页 - 测试API是否正常工作
@app.route('/')
def index():
    return jsonify({"status": "success", "message": "校园外卖拼单平台API服务正常运行"})

# 获取所有商品
@app.route('/api/products', methods=['GET'])
def get_products():
    return jsonify({"status": "success", "data": products})

# 创建拼单
@app.route('/api/orders/create', methods=['POST'])
def create_order():
    try:
        data = request.json
        # 验证必要字段
        required_fields = ['product_id', 'initiator_id', 'max_participants', 'end_time']
        for field in required_fields:
            if field not in data:
                return jsonify({"status": "error", "message": f"缺少必要字段: {field}"}), 400
        
        # 创建新订单
        new_order = {
            "id": len(orders) + 1,
            "product_id": data['product_id'],
            "initiator_id": data['initiator_id'],
            "max_participants": data['max_participants'],
            "current_participants": 1,  # 发起人算一个
            "participants": [data['initiator_id']],
            "end_time": data['end_time'],
            "status": "pending"  # pending, completed, cancelled
        }
        
        orders.append(new_order)
        return jsonify({"status": "success", "data": new_order})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# 加入拼单
@app.route('/api/orders/join', methods=['POST'])
def join_order():
    try:
        data = request.json
        if 'order_id' not in data or 'user_id' not in data:
            return jsonify({"status": "error", "message": "缺少订单ID或用户ID"}), 400
        
        order_id = data['order_id']
        user_id = data['user_id']
        
        # 查找订单
        order = next((o for o in orders if o["id"] == order_id), None)
        if not order:
            return jsonify({"status": "error", "message": "订单不存在"}), 404
        
        # 检查订单状态
        if order["status"] != "pending":
            return jsonify({"status": "error", "message": "该订单已完成或已取消"}), 400
        
        # 检查是否已满
        if order["current_participants"] >= order["max_participants"]:
            return jsonify({"status": "error", "message": "该拼单已满"}), 400
        
        # 检查用户是否已加入
        if user_id in order["participants"]:
            return jsonify({"status": "error", "message": "您已加入该拼单"}), 400
        
        # 加入拼单
        order["participants"].append(user_id)
        order["current_participants"] += 1
        
        # 检查是否已满，更新状态
        if order["current_participants"] >= order["max_participants"]:
            order["status"] = "completed"
            # 这里可以添加发送通知的逻辑
        
        return jsonify({"status": "success", "data": order})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# 获取用户的拼单
@app.route('/api/orders/user/<user_id>', methods=['GET'])
def get_user_orders(user_id):
    user_orders = [o for o in orders if user_id in o["participants"]]
    return jsonify({"status": "success", "data": user_orders})

# 获取所有进行中的拼单
@app.route('/api/orders/active', methods=['GET'])
def get_active_orders():
    active_orders = [o for o in orders if o["status"] == "pending"]
    return jsonify({"status": "success", "data": active_orders})

if __name__ == '__main__':
    # 设置主机为0.0.0.0，允许外部访问
    # 默认情况下Flask只监听127.0.0.1，这样外部无法访问
    # 设置为0.0.0.0后，内网穿透工具才能正常工作
    app.run(host='0.0.0.0', port=5000, debug=True)