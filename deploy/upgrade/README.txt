内网聊天室 Windows 升级包
==========================

适用对象
- Windows 10/11 x64
- 内网聊天室 1.0.0 便携版或安装版
- 本升级包只替换程序文件，不需要重新安装，也不会改动聊天数据

升级步骤
1. 将升级包解压到任意临时目录。
2. 双击 upgrade.bat。
3. 输入聊天室安装目录；默认 C:\ChatRoom。
   便携版请填写解压后的目录，例如 D:\ChatRoom。
   也可以直接把聊天室目录拖到 upgrade.bat 上。
4. 升级程序会自动停止旧服务，并备份原程序到：
   <安装目录>\backups\upgrade-<时间>\
5. 升级完成后双击安装目录中的 start.bat 重新启动。

不会改动的内容
- config\chatroom.env：端口、SECRET_KEY 等配置保持不变
- data\：聊天数据库与上传文件保持不变
- logs\：原日志保持不变
- Windows 防火墙规则和快捷方式保持不变

注意事项
- 安装到 C:\ChatRoom 时可能需要管理员权限，程序会自动弹出 UAC。
- 如果提示当前版本已是目标版本，无需重复升级；需要修复时可运行：
  python\python\python.exe upgrade.py --dir <安装目录> --force
- 升级前请确保磁盘空间充足。程序备份只包含 app\ 和启动文件，不复制 data\。

回滚
1. 双击安装目录中的 stop.bat 停止服务。
2. 删除 <安装目录>\app。
3. 将 <安装目录>\backups\upgrade-<时间>\app 复制回 <安装目录>\app。
4. 重新运行 start.bat。

开源许可
本项目自身代码见 LICENSE（Apache-2.0）；第三方组件许可证见
THIRD-PARTY-NOTICES.md。
