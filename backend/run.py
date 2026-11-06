\"\"\"
开发启动脚本
使用方法: python run.py
\"\"\"
import os
import sys

# 确保在正确的目录
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn
from app.database import init_db

def main():
    print(\"=\" * 50)
    print(\"🚀 启动内网聊天室后端服务\")
    print(\"=\" * 50)
    print(\"📍 服务地址: http://localhost:8000\")
    print(\"📚 API文档: http://localhost:8000/docs\")
    print(\"📚 API文档(备用): http://localhost:8000/redoc\")
    print(\"=\" * 50)
    
    # 初始化数据库
    print(\"📦 初始化数据库...\")
    init_db()
    print(\"✅ 数据库初始化完成\")
    
    # 启动服务
    uvicorn.run(
        \"main:app\",
        host=\"0.0.0.0\",
        port=8000,
        reload=True,
        log_level=\"info\"
    )

if __name__ == \"__main__\":
    main()
