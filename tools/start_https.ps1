param(
    [int]$Port = 8443,
    [string]$CertDir = (Join-Path $PSScriptRoot ".certs")
)

$ErrorActionPreference = "Stop"
$cert = Join-Path $CertDir "server.crt"
$key = Join-Path $CertDir "server.key"

if (-not (Test-Path -LiteralPath $cert) -or -not (Test-Path -LiteralPath $key)) {
    throw "Missing cert files. Run: python tools/gen_local_cert.py --ip <LAN-IP>"
}

$backend = Join-Path (Split-Path $PSScriptRoot -Parent) "backend"
$env:SERVE_FRONTEND = "true"

# uvicorn 0.24 defaults to ssl_ciphers="TLSv1", which disables TLS1.2 AES-GCM/ChaCha20
# (only CBC-SHA remains). iOS Safari ATS requires forward secrecy + AEAD, so the
# handshake fails and Safari reports "cannot open the page". Keep this explicit list.
$env:SSL_CIPHERS = "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:!aNULL:!eNULL:!MD5:!DSS"

Push-Location $backend
try {
    python -m uvicorn app:create_app --factory --host 0.0.0.0 --port $Port `
        --ssl-certfile $cert --ssl-keyfile $key `
        --ssl-ciphers $env:SSL_CIPHERS
}
finally {
    Pop-Location
}
