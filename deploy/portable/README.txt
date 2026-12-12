内网聊天室 便携版 1.0.0
========================

使用步骤
1. 把整个文件夹解压到任意位置（建议路径不含空格，例如 D:\ChatRoom）。
2. 双击 start.bat。首次启动最多弹一次 UAC 提权窗口（用于放行防火墙端口），
   点“是”即可；点“否”也能继续启动，只是局域网其他电脑可能访问不了。
3. 浏览器会自动打开 http://127.0.0.1:8010/ ；
   局域网内其他电脑访问 http://本机IP:8010/。
4. 停止服务：双击 stop.bat。

说明
- 不需要预装 Python，运行时已打包在 python\ 目录中。
- 配置文件：config\chatroom.env（端口、SECRET_KEY 等，修改后重新启动生效）。
- 数据目录：data\（聊天数据库与上传文件），移动文件夹不会丢数据。
- 日志目录：logs\server.log，启动失败时先看这里。
- 卸载：停止服务后直接删除整个文件夹。
- 默认端口 8010。若该端口已被占用，启动脚本会自动顺延到下一个空闲端口，
  并把实际端口写回 config\chatroom.env。
- 如果需要换端口：修改 config\chatroom.env 中的 PORT，
  然后以管理员身份运行一次 start.bat 以放行新端口。
- 如果局域网无法访问，可删除 config\.firewall_ready 后重新运行 start.bat，
  或手动在 Windows 防火墙放行对应 TCP 端口。
- 开源许可：本项目自身代码见 LICENSE（Apache-2.0）；内置 Python 运行时、
  Python/npm 依赖等第三方组件的许可证与版权声明见 THIRD-PARTY-NOTICES.md。
