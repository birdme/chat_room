\"\"\"
数据库初始化脚本
\"\"\"
import os
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_db, SessionLocal
from app.models.user import User
from app.models.chat_room import ChatRoom
from app.core.security import get_password_hash

def create_initial_data():
    \"\"\"创建初始数据\"\"\"
    init_db()
    db = SessionLocal()
    
    try:
        # 检查是否已有用户
        existing_user = db.query(User).filter(User.email == \"admin@chinaunicom.cn\").first()
        if existing_user:
            print(\"✅ 初始数据已存在\")
            return
        
        # 创建测试用户
        users = [
            User(
                email=\"zhangsan@chinaunicom.cn\",
                username=\"张三\",
                hashed_password=get_password_hash(\"123456\"),
                avatar=\"张\",
                status=\"online\"
            ),
            User(
                email=\"lisi@chinaunicom.cn\",
                username=\"李四\",
                hashed_password=get_password_hash(\"123456\"),
                avatar=\"李\",
                status=\"online\"
            ),
            User(
                email=\"wangwu@chinaunicom.cn\",
                username=\"王五\",
                hashed_password=get_password_hash(\"123456\"),
                avatar=\"王\",
                status=\"online\"
            ),
            User(
                email=\"zhaoliu@chinaunicom.cn\",
                username=\"赵六\",
                hashed_password=get_password_hash(\"123456\"),
                avatar=\"赵\",
                status=\"online\"
            ),
        ]
        
        for user in users:
            db.add(user)
        
        db.commit()
        
        # 创建默认聊天室
        rooms = [
            ChatRoom(name=\"技术交流\", description=\"技术讨论和问题交流\", creator_id=1),
            ChatRoom(name=\"休闲娱乐\", description=\"休闲聊天区\", creator_id=1),
            ChatRoom(name=\"项目讨论\", description=\"项目相关讨论\", creator_id=1),
        ]
        
        for room in rooms:
            db.add(room)
        
        db.commit()
        print(\"✅ 初始数据创建成功!\")
        print(\"   - 4个测试用户 (密码: 123456)\")
        print(\"   - 3个默认聊天室\")
        
    except Exception as e:
        print(f\"❌ 错误: {e}\")
        db.rollback()
    finally:
        db.close()

if __name__ == \"__main__\":
    print(\"=\" * 50)
    print(\"📦 初始化数据库...\")
    print(\"=\" * 50)
    create_initial_data()
