# 内网聊天室系统

面向内网环境的实时通讯系统，支持 Web 端登录、群聊与私聊、文件上传、消息搜索和在线状态同步。

- 后端：FastAPI + SQLAlchemy + SQLite，WebSocket 实时消息
- 前端：Vue 3 + Vite + Element Plus + Pinia
- 部署：Windows 便携包（内置 Python 运行时，双击 `start.bat` 启动）

## 目录结构

```
backend/     FastAPI 后端（api / crud / services / websocket / models）
web/         Vue 3 前端
docs/        详细设计、需求与任务文档
backend/tests 后端 pytest 用例
web/tests     前端 vitest 用例
```

## 本地开发

后端：

```powershell
cd backend
python -m pip install -r requirements.txt
python run.py          # http://127.0.0.1:8000 ，接口文档 /docs
```

前端：

```powershell
cd web
npm install
npm run dev            # http://127.0.0.1:5173
```

默认使用 SQLite（`backend/data/chat.db`），可通过环境变量 `DATABASE_URL` 覆盖数据库连接。

## 测试

```powershell
cd backend; python -m pytest -q
cd web;     npm test
```

## 便携部署

运行 `build_offline/build_portable.py` 生成 Windows 便携包，目标机器无需安装 Python，
双击包内 `start.bat` 即可启动（首次运行需管理员权限放行防火墙端口）。

> 打包与远程部署脚本中的服务器地址、账号等本地配置不纳入版本库。

## 版权

Copyright © 2026 liudq10. All rights reserved.

本软件及源代码受版权法保护。未经版权所有者书面许可，不得复制、修改、
分发、再许可或用于创作衍生作品。详见 [LICENSE](LICENSE)。
