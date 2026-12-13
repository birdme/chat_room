"""Serve the local CA to a phone for PWA HTTPS acceptance.

Endpoints:
  /                     instructions page
  /ca.crt               raw CA certificate (Android / manual install)
  /chatroom-ca.mobileconfig   iOS configuration profile (recommended for iPhone)
  /qr.png               QR code pointing at this install page

Only the public CA certificate is exposed. Never serve ca.key or server.key.
"""
from __future__ import annotations

import argparse
import http.server
import io
import plistlib
import socket
import uuid
from pathlib import Path

CERT_DIR = Path(__file__).resolve().parent / ".certs"
CA_CRT = CERT_DIR / "ca.crt"
CA_DER = CERT_DIR / "ca.der"
PROFILE = CERT_DIR / "chatroom-ca.mobileconfig"
QR_CACHE: dict[str, bytes] = {}


def qr_png(url: str) -> bytes:
    if url in QR_CACHE:
        return QR_CACHE[url]
    import qrcode

    img = qrcode.make(url, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    QR_CACHE[url] = buf.getvalue()
    return QR_CACHE[url]


def build_mobileconfig(ca_der: bytes, display_name: str = "Chat Room Local CA") -> bytes:
    profile = {
        "PayloadType": "Configuration",
        "PayloadVersion": 1,
        "PayloadIdentifier": "com.chatroom.local.ca.profile",
        "PayloadUUID": str(uuid.uuid4()).upper(),
        "PayloadDisplayName": display_name,
        "PayloadOrganization": "Chat Room Local Dev",
        "PayloadDescription": "Install the local CA used for chat room HTTPS acceptance.",
        "PayloadRemovalDisallowed": False,
        "PayloadContent": [
            {
                "PayloadType": "com.apple.security.root",
                "PayloadVersion": 1,
                "PayloadIdentifier": "com.chatroom.local.ca",
                "PayloadUUID": str(uuid.uuid4()).upper(),
                "PayloadDisplayName": display_name,
                "PayloadCertificateFileName": "ca.crt",
                "PayloadContent": ca_der,
            }
        ],
    }
    return plistlib.dumps(profile, fmt=plistlib.FMT_XML)


INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>聊天室本地证书安装</title>
<style>
  body {{ font-family: -apple-system, "PingFang SC", sans-serif; margin: 0; padding: 24px; background: #f5f7fa; color: #1f2d3d; line-height: 1.65; }}
  h1 {{ font-size: 22px; margin: 0 0 8px; }}
  p.sub {{ color: #606266; margin-top: 0; }}
  .card {{ background: #fff; border-radius: 12px; padding: 18px; margin-bottom: 16px; box-shadow: 0 2px 10px rgba(0,0,0,.05); }}
  a.btn {{ display: block; text-align: center; padding: 14px; border-radius: 10px; text-decoration: none; font-weight: 600; margin: 10px 0; }}
  .ios {{ background: #409eff; color: #fff; }}
  .android {{ background: #67c23a; color: #fff; }}
  ol {{ padding-left: 20px; margin: 8px 0; }}
  code {{ background: #f0f2f5; padding: 2px 6px; border-radius: 4px; }}
  .warn {{ color: #e6a23c; }}
</style>
</head>
<body>
<h1>聊天室本地证书安装</h1>
<p class="sub">仅用于局域网 HTTPS 验收，安装后可访问 {host}</p>

<div class="card" style="text-align:center">
  <img src="/qr.png" alt="安装页二维码" style="width:220px;height:220px">
  <p class="sub">电脑上打开安装页后，可让手机扫这个二维码</p>
</div>

<div class="card">
  <h2>iPhone / iPad</h2>
  <a class="btn ios" href="/chatroom-ca.mobileconfig">下载 iOS 描述文件</a>
  <ol>
    <li>点击上方按钮，Safari 提示“此网站正尝试下载配置描述文件”，点“允许”。</li>
    <li>打开“设置” → 顶部“已下载描述文件” → 右上角“安装”。</li>
    <li>输入锁屏密码，一路“安装”。</li>
    <li>再进“设置 → 通用 → 关于本机 → 证书信任设置”，打开 “Chat Room Local CA” 的完全信任开关。</li>
  </ol>
</div>

<div class="card">
  <h2>Android</h2>
  <a class="btn android" href="/ca.crt">下载 CA 证书（ca.crt）</a>
  <ol>
    <li>下载后打开“设置 → 安全 → 加密与凭据 → 安装证书 → CA 证书”。</li>
    <li>选择下载的 <code>ca.crt</code> 并确认安装。</li>
  </ol>
</div>

<div class="card">
  <h2>安装完成后</h2>
  <p>用手机浏览器打开：<br><code>{host}/#/login</code></p>
  <p class="warn">证书只在本机局域网有效，不要分享给其他人。</p>
</div>
</body>
</html>
"""


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "ChatRoomCA/1.0"

    def _send(self, status: int, body: bytes, content_type: str, filename: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        ip = lan_ip()
        scheme_host = f"https://{ip}:8443"

        if path in ("/", "/index.html"):
            body = INDEX_HTML.format(host=scheme_host).encode("utf-8")
            self._send(200, body, "text/html; charset=utf-8")
        elif path == "/ca.crt":
            if not CA_CRT.is_file():
                self._send(404, b"ca.crt not found; run tools/gen_local_cert.py", "text/plain")
                return
            self._send(200, CA_CRT.read_bytes(), "application/x-x509-ca-cert", "ca.crt")
        elif path == "/chatroom-ca.mobileconfig":
            if not PROFILE.is_file():
                self._send(404, b"profile not found", "text/plain")
                return
            self._send(
                200,
                PROFILE.read_bytes(),
                "application/x-apple-aspen-config",
                "chatroom-ca.mobileconfig",
            )
        elif path == "/qr.png":
            body = qr_png(f"http://{ip}:{self.server.server_port}/")
            self._send(200, body, "image/png")
        else:
            self._send(404, b"not found", "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[ca-server] {self.address_string()} {fmt % args}", flush=True)


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.1.1", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()

    if not CA_CRT.is_file():
        raise SystemExit("Missing ca.crt. Run: python tools/gen_local_cert.py --ip <LAN-IP>")

    from cryptography import x509
    from cryptography.hazmat.primitives import serialization

    cert = x509.load_pem_x509_certificate(CA_CRT.read_bytes())
    CA_DER.write_bytes(cert.public_bytes(serialization.Encoding.DER))
    PROFILE.write_bytes(build_mobileconfig(CA_DER.read_bytes()))

    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"CA install page: http://{lan_ip()}:{args.port}/", flush=True)
    print(f"iOS profile:     http://{lan_ip()}:{args.port}/chatroom-ca.mobileconfig", flush=True)
    print(f"Android cert:    http://{lan_ip()}:{args.port}/ca.crt", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
