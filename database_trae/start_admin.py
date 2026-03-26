# 启动校园外卖拼单平台数据库管理界面

import os
from db_admin import app

if __name__ == '__main__':
    # 设置环境变量，可以根据需要调整
    os.environ['FLASK_ENV'] = 'development'  # 设置为开发环境
    
    print("=" * 60)
    print("校园外卖拼单平台数据库管理界面启动中...")
    print("=" * 60)
    print("访问地址: http://localhost:5001/admin")
    print("默认管理员账号: admin")
    print("默认管理员密码: admin123")
    print("=" * 60)
    print("提示: 在生产环境中请修改默认密码!")
    print("=" * 60)
    
    # 启动应用
    app.run(host='0.0.0.0', port=5001, debug=True) 