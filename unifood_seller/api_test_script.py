import requests
import json
from collections import defaultdict
import time

class APITester:
    def __init__(self):
        self.URL = "https://8aa7-122-227-161-170.ngrok-free.app"
        self.BASE_URL =self.URL+ "/api"
        self.results = []
        self.stats = defaultdict(int)
        self.user_token = None
        self.merchant_token = None
        
        # 测试数据
        self.test_user = {
            "code": "test_wx_code",
            "user_info": {
                "nickname": "测试用户",
                "avatar": "https://example.com/avatar.jpg",
                "gender": 1
            }
        }
        
        # 使用时间戳生成唯一用户名
        timestamp = int(time.time())
        self.test_merchant = {
            "username": f"testmerchant_{timestamp}",
            "password": "apitest123",
            "name": f"测试商家_{timestamp}",
            "address": "测试地址",
            "phone": f"1234567{timestamp % 10000:04d}",
            "category": "中餐"
        }

    def _request(self, method, path, data=None, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        url = self.BASE_URL + path
        
        print(f"\n[请求] {method} {url}")
        if data:
            print("[请求数据]", json.dumps(data, indent=2, ensure_ascii=False))
        
        try:
            start_time = time.time()
            if method == "POST":
                resp = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == "GET":
                resp = requests.get(url, headers=headers, timeout=10)
            elif method == "PUT":
                resp = requests.put(url, json=data, headers=headers, timeout=10)
            elif method == "DELETE":
                resp = requests.delete(url, headers=headers, timeout=10)
            
            elapsed = (time.time() - start_time) * 1000
            print(f"[响应时间] {elapsed:.2f}ms")
            print(f"[状态码] {resp.status_code}")
            
            try:
                json_res = resp.json()
                print("[响应数据]", json.dumps(json_res, indent=2, ensure_ascii=False))
                return resp.status_code, json_res
            except ValueError:
                print("[响应数据] 非JSON格式:", resp.text)
                return resp.status_code, resp.text
                
        except requests.exceptions.RequestException as e:
            print("[请求异常]", str(e))
            return None, str(e)

    def check_server_connection(self):
        print("\n=== 检查服务器连接 ===")
        try:
            resp = requests.get(self.URL, timeout=5)
            if resp.status_code == 200:
                print("服务器连接正常")
                return True
            print(f"服务器返回异常状态码: {resp.status_code}")
            return False
        except Exception as e:
            print(f"无法连接到服务器: {str(e)}")
            return False

    def run_test(self, name, method, path, data=None, token=None, is_critical=False):
        code, res = self._request(method, path, data, token)
        self.results.append((name, method, path, code, res))
        
        if code == 200:
            self.stats["passed"] += 1
            status = "通过"
        else:
            self.stats["failed"] += 1
            status = "失败"
            if is_critical:
                print(f"!!! 关键测试失败: {name} !!!")
        
        print(f"[测试结果] {status} - {name}")
        return code, res

    def test_user_apis(self):
        print("\n=== 测试用户端API ===")
        
        # 1. 认证与账户管理API
        code, res = self.run_test("用户登录", "POST", "/user/login", self.test_user, is_critical=True)
        if code == 200:
            self.user_token = res.get("data", {}).get("token")
            print(f"获取到用户Token: {self.user_token}")
        else:
            print("用户登录失败，跳过后续用户端测试")
            return
            
        self.run_test("检查Token有效性", "GET", "/user/check_token", token=self.user_token)
        
        # 2. 地址管理API
        test_address = {
            "name": "测试收货人",
            "phone": "13800138000",
            "gender": 1,
            "campus": "东校区",
            "building": "1号宿舍楼",
            "room": "101",
            "is_default": True
        }
        self.run_test("添加地址", "POST", "/user/addresses", test_address, self.user_token)
        
        # 3. 商家浏览API
        self.run_test("获取商家列表", "GET", "/merchants", token=self.user_token)
        
        # 4. 购物车API
        cart_item = {
            "merchant_id": 1,
            "food_id": 1,
            "quantity": 2
        }
        self.run_test("添加商品到购物车", "POST", "/cart/items", cart_item, self.user_token)
        
        # 5. 拼单管理API
        group_order = {
            "merchant_id": 1,
            "address_id": 1,
            "required_persons": 4,
            "deadline": "2025-05-14 12:30:00",
            "items": [{"food_id": 1, "quantity": 2}]
        }
        self.run_test("创建拼单", "POST", "/group_orders", group_order, self.user_token)
        
        # 6. 订单管理API
        self.run_test("获取订单列表", "GET", "/orders", token=self.user_token)
        
    def test_merchant_apis(self):
        print("\n=== 测试商家端API ===")
        
        # 1. 商家注册与登录
        code, res = self.run_test("商家注册", "POST", "/merchant/register", self.test_merchant, is_critical=True)
        if code == 200:
            self.merchant_token = res.get("data", {}).get("token")
            if self.merchant_token:
                print(f"获取到商家Token: {self.merchant_token}")
            else:
                print("商家注册成功但未返回Token")
                return
        else:
            print(f"商家注册失败: {res.get('message', '未知错误')}")
            # 尝试使用测试商家登录
            login_data = {
                "code": "test_wx_code",
                "merchant_id": 1  # 假设测试商家ID为1
            }
            code, res = self.run_test("商家登录", "POST", "/merchant/login", login_data)
            if code == 200:
                self.merchant_token = res.get("data", {}).get("token")
                if self.merchant_token:
                    print(f"通过登录获取到商家Token: {self.merchant_token}")
                else:
                    print("登录成功但未返回Token")
                    return
            else:
                print("商家登录也失败，跳过后续商家端测试")
                return
            
        self.run_test("检查Token有效性", "GET", "/merchant/check_token", token=self.merchant_token)
        
        # 2. 商家信息管理
        self.run_test("获取商家信息", "GET", "/merchant/info", token=self.merchant_token)
        
        # 3. 菜品分类管理
        new_category = {"name": "测试分类", "sort_order": 1}
        self.run_test("添加菜品分类", "POST", "/merchant/food/categories", new_category, self.merchant_token)
        
        # 4. 菜品管理
        # 先获取现有菜品分类
        code, res = self.run_test("获取菜品分类", "GET", "/merchant/food/categories", token=self.merchant_token)
        if code != 200 or not res.get("data"):
            print("无法获取菜品分类，跳过菜品测试")
            return
            
        category_id = res["data"][0]["id"]  # 使用第一个分类
        
        new_food = {
            "name": f"测试菜品_{int(time.time())}",
            "description": "测试描述",
            "price": 20.5,
            "category_id": category_id,
            "status": 1
        }
        self.run_test("添加菜品", "POST", "/merchant/food/items", new_food, self.merchant_token)
        
        # 5. 订单管理
        self.run_test("获取订单列表", "GET", "/merchant/orders", token=self.merchant_token)
        
    def generate_report(self):
        print("\n=== API 测试报告 ===")
        print(f"总测试数: {len(self.results)}")
        print(f"通过: {self.stats['passed']}")
        print(f"失败: {self.stats['failed']}")
        print("\n详细结果:")
        
        for name, method, path, code, res in self.results:
            status = "✓ 通过" if code == 200 else "✗ 失败"
            print(f"{status} - {method} {path} ({name})")
            print(f"状态码: {code}")
            if code != 200:
                print(f"错误信息: {res}")
            print()

if __name__ == "__main__":
    tester = APITester()
    
    if not tester.check_server_connection():
        print("无法连接到服务器，终止测试")
        exit(1)
        
    tester.test_user_apis()
    tester.test_merchant_apis()
    tester.generate_report()
