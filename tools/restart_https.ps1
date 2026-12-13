$ErrorActionPreference = "Stop"

$proc = Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -like "*--port 8443*" -and $_.Name -like "python*" }
foreach ($p in $proc) {
    Write-Host "stopping $($p.ProcessId)"
    Stop-Process -Id $p.ProcessId -Force
}
Start-Sleep -Seconds 2

$cert = Join-Path $PSScriptRoot ".certs\server.crt"
$key = Join-Path $PSScriptRoot ".certs\server.key"
$backend = Join-Path (Split-Path $PSScriptRoot -Parent) "backend"
$env:SERVE_FRONTEND = "true"
$env:SSL_CIPHERS = "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:!aNULL:!eNULL:!MD5:!DSS"

Start-Process -FilePath "C:\Python313\python.exe" -WindowStyle Hidden `
    -WorkingDirectory $backend `
    -ArgumentList @("-m", "uvicorn", "app:create_app", "--factory",
        "--host", "0.0.0.0", "--port", "8443",
        "--ssl-certfile", $cert, "--ssl-keyfile", $key,
        "--ssl-ciphers", $env:SSL_CIPHERS)

# Windows PowerShell 5.1 没有 -SkipCertificateCheck，用 Python 做自签证书
# 环境的健康检查，避免脚本在重启成功后误报失败。
$code = ""
for ($i = 1; $i -le 15; $i++) {
    Start-Sleep -Seconds 2
    $code = & "C:\Python313\python.exe" -c "import ssl,urllib.request; print(urllib.request.urlopen('https://localhost:8443/api/health', context=ssl._create_unverified_context(), timeout=5).status)" 2>$null
    if ($LASTEXITCODE -eq 0 -and "$code".Trim() -eq "200") {
        Write-Host "health status: $code"
        exit 0
    }
}
Write-Host "health check failed: $code"
exit 1
