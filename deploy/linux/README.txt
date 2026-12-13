内网聊天室 Linux 便携版 1.1.0
============================

使用步骤
1. 把整个目录解压到任意位置（建议路径不含空格，例如 /opt/ChatRoom）。
   Linux 下需保留可执行权限；用 unzip 解压会自动保留，复制到 U 盘等
   FAT 分区后如权限丢失，执行：chmod +x start.sh stop.sh runtime/python/bin/python3.12
2. 执行 ./start.sh。首次启动会自动生成 config/chatroom.env（随机 SECRET_KEY）。
3. 浏览器访问 http://127.0.0.1:8010/ ；
   局域网内其他电脑访问 http://本机IP:8010/。
   默认端口为 8010；若该端口已被占用，启动脚本会自动顺延到下一个
   空闲端口，并把实际端口写回 config/chatroom.env。
4. 停止服务：./stop.sh。

说明
- 不需要预装 Python，运行时已打包在 runtime/python 目录中。
- 要求的 glibc 版本不高于 2.17（CentOS 7 / Ubuntu 16.04 及以上均可）。
- 内存建议 512 MB 以上；单机默认监听 0.0.0.0:8010。
- 配置文件：config/chatroom.env（端口、SECRET_KEY 等，修改后重新启动生效）。
- 数据目录：data/（聊天数据库与上传文件），移动目录不会丢数据。
- 日志目录：logs/server.log，启动失败时先看这里。
- 卸载：执行 ./stop.sh 后直接删除整个目录。
- 本脚本不会修改系统防火墙，如需局域网访问请自行放行 TCP 端口：
    ufw:        sudo ufw allow 8010/tcp
    firewalld:  sudo firewall-cmd --permanent --add-port=8010/tcp && sudo firewall-cmd --reload
- 如需后台常驻/开机自启，可配合 systemd 使用，ExecStart 指向本目录 start.sh。
- 开源许可：本项目自身代码见 LICENSE（Apache-2.0）；内置 Python 运行时、
  Python/npm 依赖等第三方组件的许可证与版权声明见 THIRD-PARTY-NOTICES.md。

