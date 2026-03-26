# 校园外卖拼单平台 - 启动Flask服务并配置内网穿透
# 此脚本可以一键启动完整的Flask后端并自动配置ngrok内网穿透

import os
import sys
import time
import subprocess
import threading
import webbrowser
import json
import datetime

try:
    from pyngrok import ngrok, conf
    from flask import Flask
except ImportError:
    print("正在安装必要的依赖包...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    from pyngrok import ngrok, conf
    from flask import Flask

def start_flask_app():
    """启动Flask应用"""
    print("正在启动Flask后端服务...")
    # 使用subprocess启动Flask应用，这样ngrok可以在同一个脚本中运行
    flask_process = subprocess.Popen(
        [sys.executable, "run.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    # 等待Flask启动
    print("等待Flask服务启动...")
    time.sleep(3)
    return flask_process

def setup_ngrok(port=5000):  # 确保端口与Flask应用一致
    """配置并启动ngrok隧道"""
    print("正在配置ngrok内网穿透...")
    
    # 设置ngrok路径（使用项目目录中的ngrok.exe）
    ngrok_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ngrok.exe")
    if os.path.exists(ngrok_path):
        conf.get_default().ngrok_path = ngrok_path
        print(f"使用本地ngrok: {ngrok_path}")
    
    # 设置authtoken
    # 首先尝试从环境变量获取
    authtoken = os.environ.get("NGROK_AUTH_TOKEN")
    
    # 如果环境变量中没有，则提示用户输入
    if not authtoken:
        print("\n请输入您的ngrok authtoken (在 https://dashboard.ngrok.com/get-started/your-authtoken 获取):")
        print("如果没有，请直接按回车键继续使用免费隧道")
        user_input = input("> ")
        if user_input.strip():
            authtoken = user_input.strip()
    
    # 如果有authtoken，则配置
    if authtoken:
        conf.get_default().auth_token = authtoken
        print("已配置ngrok authtoken")
    else:
        print("未设置authtoken，将使用免费隧道，可能会有连接限制")
        print("获取authtoken: https://dashboard.ngrok.com/get-started/your-authtoken")
    
    
    # 创建ngrok隧道
    try:
        # 使用新版ngrok API连接
        # 如果没有设置authtoken，则使用免费隧道
        if authtoken:
            tunnel = ngrok.connect(port, bind_tls=True)
        else:
            # 免费隧道模式
            tunnel = ngrok.connect(port, bind_tls=True, authtoken_from_env=False)
        public_url = tunnel.public_url
        
        print(f"\n✅ 内网穿透已配置成功!")
        print(f"📱 微信小程序可通过以下URL访问API:")
        print(f"   {public_url}/api")
        print(f"\n🌐 API文档访问地址:")
        print(f"   {public_url}/")
        print(f"\n⚠️ 请确保在微信公众平台添加此域名到request合法域名列表")
        
        # 保存URL到文件，方便查看
        with open("ngrok_url.txt", "w") as f:
            f.write(f"API URL: {public_url}/api\n")
            f.write(f"文档URL: {public_url}/\n")
            f.write(f"配置时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        print("\n💾 URL已保存到 ngrok_url.txt 文件")
        return public_url
    except Exception as e:
        print(f"❌ 配置ngrok失败: {str(e)}")
        print("\n可能的解决方案:")
        print("1. 确保网络连接正常")
        print("2. 检查ngrok.exe是否存在于项目目录中")
        print("3. 确认authtoken是否有效")
        print("4. 确保5000端口未被其他应用占用")
        return None

def monitor_flask_output(process):
    """监控Flask进程的输出"""
    for line in iter(process.stdout.readline, ''):
        if line:
            print(f"[Flask] {line.strip()}")
        else:
            break

def main():
    print("=== 校园外卖拼单平台后端服务启动工具 ===")
    print("此工具将启动Flask后端并配置ngrok内网穿透，使微信小程序能访问本地API")
    print("使用新版ngrok进行内网穿透配置")
    print("\n使用说明:")
    print("1. 首次使用时，建议注册ngrok账号并获取authtoken")
    print("2. 启动后会自动配置内网穿透，生成可供微信小程序访问的URL")
    print("3. 生成的URL会保存在ngrok_url.txt文件中，方便后续查看")
    print("4. 按Ctrl+C可随时停止服务")
    print("\n准备启动服务...")
    
    # 启动Flask应用
    flask_process = start_flask_app()
    
    # 启动线程监控Flask输出
    output_thread = threading.Thread(target=monitor_flask_output, args=(flask_process,))
    output_thread.daemon = True
    output_thread.start()
    
    # 配置ngrok
    public_url = setup_ngrok()
    
    if public_url:
        # 尝试打开浏览器访问API文档
        try:
            print("\n🔍 正在打开浏览器访问API文档...")
            webbrowser.open(public_url)
        except:
            print("无法自动打开浏览器，请手动访问上面的URL")
    
    print("\n⚠️ 按Ctrl+C停止服务\n")
    
    try:
        # 保持脚本运行
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在关闭服务...")
        ngrok.kill()
        flask_process.terminate()
        print("服务已关闭")

if __name__ == "__main__":
    main()