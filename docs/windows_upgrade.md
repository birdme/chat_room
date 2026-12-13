# Windows 升级包说明

## 产物

- `dist_offline/ChatRoom-Upgrade-1.0.0-to-1.1.0-win10-x64.zip`
- `dist_offline/ChatRoom-Upgrade-1.0.0-to-1.1.0-win10-x64.zip.sha256`
- `dist_portable/ChatRoom-Portable-1.1.0-win10-x64.zip`
- `dist_portable/ChatRoom-Portable-1.1.0-win10-x64.zip.sha256`

## 升级包内容

升级包不重复携带 Python 运行时，只包含：

- `app/`：新的后端代码与前端构建产物
- `portable/`：便携版启动器、停止脚本与说明
- `installed/`：安装版安装/卸载脚本
- `upgrade.py`、`upgrade.bat`：升级入口
- `VERSION`、`LICENSE`、`THIRD-PARTY-NOTICES.md`

升级脚本使用目标安装目录中已有的 Python 运行时，因此目标机器无需另装 Python。

## 数据安全

升级过程只替换 `app/` 和启动文件，不触碰：

- `config/chatroom.env`
- `data/`（聊天数据库、上传文件）
- `logs/`
- 防火墙规则和快捷方式

替换前会把原 `app/` 备份到 `backups/upgrade-<时间>/`。
如果替换中途失败，脚本会尝试立即恢复原 `app/`。

## 使用步骤

1. 解压升级包到临时目录。
2. 双击 `upgrade.bat`，输入安装目录（默认 `C:\ChatRoom`）。
   也可直接把安装目录拖到 `upgrade.bat` 上。
3. 升级完成后双击安装目录中的 `start.bat`。
4. 打开设置页确认“当前版本 v1.1.0”。

安装到 `C:\ChatRoom` 且当前用户无写权限时，升级程序会自动请求管理员权限。

## 回滚

1. 运行 `stop.bat` 停止服务。
2. 删除安装目录下 `app/`。
3. 把 `backups/upgrade-<时间>/app/` 复制回 `app/`。
4. 重新运行 `start.bat`。

## 构建

```powershell
cd D:\chat_room
python build_offline/build_upgrade.py
python build_offline/build_portable.py
```

两个脚本都会重新同步 `backend/app` 与 `web/dist` 到打包暂存目录。
