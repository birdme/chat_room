#!/usr/bin/env pwsh
<#
.SYNOPSIS
    内网聊天室系统 - 跨平台环境检查与一键安装脚本 (PowerShell)
.DESCRIPTION
    自动检测/安装 Python、Node.js、创建虚拟环境、安装后端/前端依赖、
    初始化数据库。
    支持 Windows / macOS / Linux (通过 PowerShell Core)
#>

param(
    [switch]$SkipFrontend,
    [switch]$SkipBackend,
    [switch]$SkipDbInit,
    [string]$ProjectDir = ""
)

# ===================== 配置 =====================
$PROJECT_NAME = "内网聊天室系统"
$REQUIRED_PYTHON = @("3.10", "3.11", "3.12", "3.13")
$REQUIRED_NODE = "18"
$REQUIRED_NPM = "9"

# 确定项目根目录
if (-not $ProjectDir) {
    $ProjectDir = Split-Path -Parent $PSCommandPath
}
$BACKEND_DIR = Join-Path $ProjectDir "backend"
$WEB_DIR = Join-Path $ProjectDir "web"
$MOBILE_DIR = Join-Path $ProjectDir "mobile"
$DOCS_DIR = Join-Path $ProjectDir "docs"

# ===================== 工具函数 =====================
function Write-Color {
    param([string]$Text, [string]$Color = "White")
    Write-Host $Text -ForegroundColor $Color
}

function Write-Section {
    param([string]$Title)
    Write-Color ("`n" + "=" * 60) "Cyan"
    Write-Color ("  " + $Title) "Cyan"
    Write-Color ("=" * 60) "Cyan"
}

function Write-Step {
    param([string]$Msg, [string]$Status = "⏳")
    Write-Color ("  {0} {1}" -f $Status, $Msg)
}

function Write-Result {
    param([bool]$Success, [string]$Msg)
    if ($Success) {
        Write-Color ("  ✅ " + $Msg) "Green"
    } else {
        Write-Color ("  ❌ " + $Msg) "Red"
    }
}

# ===================== 系统检测 =====================
function Test-OS {
    if ($IsWindows -or $env:OS -match "Windows") {
        return "Windows"
    } elseif ($IsMacOS) {
        return "macOS"
    } elseif ($IsLinux) {
        return "Linux"
    }
    return "Unknown"
}

# ===================== 环境检查 =====================
function Check-Python {
    Write-Step "检查 Python 版本 ..."
    try {
        $pyVersion = & python --version 2>&1
        if ($LASTEXITCODE -ne 0) { throw "python not found" }
        $versionStr = ($pyVersion -replace "Python ", "").Trim()
        Write-Result $true "Python $versionStr"

        # 检查版本是否在允许范围内
        $major, $minor = $versionStr.Split(".")[0..1] | ForEach-Object { [int]$_ }
        $ok = $false
        foreach ($req in $REQUIRED_PYTHON) {
            $rMajor, $rMinor = $req.Split(".") | ForEach-Object { [int]$_ }
            if ($major -eq $rMajor -and ($minor -eq $rMinor -or $minor -eq $rMinor + 1)) {
                $ok = $true
                break
            }
        }
        # 宽松匹配: 3.10 - 3.13
        if ($major -eq 3 -and $minor -ge 10 -and $minor -le 13) {
            $ok = $true
        }

        if (-not $ok) {
            Write-Result $false "Python 版本不在推荐范围 (3.10 ~ 3.13)"
            return $false
        }
        return $true
    } catch {
        Write-Result $false "未检测到 Python，请安装 Python 3.10 ~ 3.13"
        return $false
    }
}

function Check-Pip {
    Write-Step "检查 pip ..."
    try {
        $pipVer = & python -m pip --version 2>&1
        if ($LASTEXITCODE -ne 0) { throw "pip not found" }
        $verStr = ($pipVer -split " ")[1]
        Write-Result $true "pip $verStr"
        return $true
    } catch {
        Write-Result $false "pip 未安装，尝试安装 ..."
        try {
            & python -m ensurepip --upgrade 2>&1 | Out-Null
            Write-Result $true "pip 安装成功"
            return $true
        } catch {
            Write-Result $false "pip 安装失败，请手动安装"
            return $false
        }
    }
}

function Check-Node {
    Write-Step "检查 Node.js ..."
    try {
        $nodeVer = & node --version 2>&1
        if ($LASTEXITCODE -ne 0) { throw "node not found" }
        $verStr = $nodeVer.Trim()
        Write-Result $true "Node.js $verStr"
        return $true
    } catch {
        Write-Result $false "未检测到 Node.js，请安装 Node.js 18+"
        return $false
    }
}

function Check-Npm {
    Write-Step "检查 npm ..."
    try {
        $npmVer = & npm --version 2>&1
        if ($LASTEXITCODE -ne 0) { throw "npm not found" }
        $verStr = $npmVer.Trim()
        Write-Result $true "npm $verStr"
        return $true
    } catch {
        Write-Result $false "npm 未安装"
        return $false
    }
}

function Check-Git {
    Write-Step "检查 Git ..."
    try {
        $gitVer = & git --version 2>&1
        if ($LASTEXITCODE -ne 0) { throw "git not found" }
        Write-Result $true ($gitVer.Trim())
        return $true
    } catch {
        Write-Result $false "未检测到 Git（可选）"
        return $false
    }
}

# ===================== 安装函数 =====================
function Install-Backend {
    Write-Section "📍 后端环境安装"

    $venvDir = Join-Path $BACKEND_DIR "venv"
    $reqFile = Join-Path $BACKEND_DIR "requirements.txt"

    # 1. 创建虚拟环境
    if (-not (Test-Path $venvDir)) {
        Write-Step "创建 Python 虚拟环境 ..."
        try {
            & python -m venv $venvDir 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "venv create failed" }
            Write-Result $true "虚拟环境创建成功: $venvDir"
        } catch {
            Write-Result $false "虚拟环境创建失败: $_"
            return $false
        }
    } else {
        Write-Result $true "虚拟环境已存在: $venvDir"
    }

    # 2. 激活并安装依赖
    Write-Step "安装后端 Python 依赖 ..."
    try {
        # 确定 pip 路径
        $pipPath = Join-Path $venvDir "Scripts" "pip"
        if ($IsLinux -or $IsMacOS) {
            $pipPath = Join-Path $venvDir "bin" "pip"
        }

        if (-not (Test-Path $reqFile)) {
            Write-Result $false "未找到 requirements.txt: $reqFile"
            return $false
        }

        # 升级 pip
        & $pipPath install --upgrade pip 2>&1 | Out-Null

        # 安装依赖
        $output = & $pipPath install -r $reqFile 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Result $false "依赖安装失败，尝试使用国内镜像 ..."
            $output = & $pipPath install -r $reqFile -i https://mirrors.aliyun.com/pypi/simple/ 2>&1
            if ($LASTEXITCODE -ne 0) {
                Write-Result $false "依赖安装失败: $_"
                Write-Color "    尝试手动安装: pip install -r $reqFile" "Yellow"
                return $false
            }
        }
        Write-Result $true "后端依赖安装完成"
    } catch {
        Write-Result $false "依赖安装异常: $_"
        return $false
    }

    # 3. 复制 .env 配置
    $envExample = Join-Path $BACKEND_DIR ".env.example"
    $envFile = Join-Path $BACKEND_DIR ".env"
    if ((Test-Path $envExample) -and -not (Test-Path $envFile)) {
        Write-Step "从 .env.example 创建 .env ..."
        Copy-Item $envExample $envFile
        Write-Result $true ".env 已创建"
    } elseif (Test-Path $envFile) {
        Write-Result $true ".env 已存在"
    }

    # 4. 验证关键包
    Write-Step "验证关键依赖 ..."
    $pythonPath = Join-Path $venvDir "Scripts" "python"
    if ($IsLinux -or $IsMacOS) {
        $pythonPath = Join-Path $venvDir "bin" "python"
    }
    try {
        $checkOutput = & $pythonPath -c "import fastapi; import sqlalchemy; import uvicorn; print('fastapi:', fastapi.__version__); print('sqlalchemy:', sqlalchemy.__version__)" 2>&1
        Write-Result $true "核心依赖验证通过"
        foreach ($line in $checkOutput) { Write-Color ("      " + $line) "Gray" }
    } catch {
        Write-Result $false "依赖验证失败: $_"
    }

    return $true
}

function Install-Frontend {
    param([string]$Dir, [string]$Name)
    Write-Section "📍 ${Name} 前端依赖安装"

    $pkgFile = Join-Path $Dir "package.json"
    if (-not (Test-Path $pkgFile)) {
        Write-Result $false "未找到 package.json，跳过"
        return $false
    }

    # 检测包管理器偏好
    $hasPnpm = $false
    try {
        & pnpm --version 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { $hasPnpm = $true }
    } catch {}

    $hasYarn = $false
    try {
        & yarn --version 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { $hasYarn = $true }
    } catch {}

    # 检查 node_modules
    $nmDir = Join-Path $Dir "node_modules"
    if (Test-Path $nmDir) {
        Write-Result $true "node_modules 已存在"
        return $true
    }

    Write-Step "安装前端依赖 ..."
    try {
        if ($hasPnpm) {
            Write-Step "使用 pnpm ..."
            Push-Location $Dir
            & pnpm install 2>&1 | Out-Null
            Pop-Location
        } elseif ($hasYarn) {
            Write-Step "使用 yarn ..."
            Push-Location $Dir
            & yarn install 2>&1 | Out-Null
            Pop-Location
        } else {
            Write-Step "使用 npm ..."
            Push-Location $Dir
            & npm install 2>&1 | Out-Null
            Pop-Location
        }

        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $nmDir)) {
            # 再用 npm 试一次
            Write-Step "重试: npm install ..."
            Push-Location $Dir
            & npm install 2>&1 | Out-Null
            Pop-Location
        }

        if (Test-Path $nmDir) {
            Write-Result $true "${Name} 前端依赖安装完成"
            return $true
        } else {
            Write-Result $false "${Name} 依赖安装失败"
            return $false
        }
    } catch {
        Write-Result $false "${Name} 依赖安装异常: $_"
        return $false
    }
}

function Init-Database {
    Write-Section "🗄️  数据库初始化"

    # 查找 init_db 脚本
    $initScripts = @(
        (Join-Path $BACKEND_DIR "scripts" "init_db.py"),
        (Join-Path $BACKEND_DIR "init_db.py")
    )

    $initScript = $null
    foreach ($s in $initScripts) {
        if (Test-Path $s) {
            $initScript = $s
            break
        }
    }

    if (-not $initScript) {
        Write-Result $false "未找到数据库初始化脚本"
        return $false
    }

    $venvDir = Join-Path $BACKEND_DIR "venv"
    $pythonPath = Join-Path $venvDir "Scripts" "python"
    if ($IsLinux -or $IsMacOS) {
        $pythonPath = Join-Path $venvDir "bin" "python"
    }

    Write-Step "执行数据库初始化 ..."
    try {
        Push-Location $BACKEND_DIR
        & $pythonPath $initScript 2>&1
        Pop-Location
        if ($LASTEXITCODE -eq 0) {
            Write-Result $true "数据库初始化完成"
            return $true
        } else {
            Write-Result $false "数据库初始化失败 (exit code: $LASTEXITCODE)"
            return $false
        }
    } catch {
        Write-Result $false "数据库初始化异常: $_"
        return $false
    }
}

function Start-Backend {
    Write-Section "🚀 启动后端服务"

    $runScript = Join-Path $BACKEND_DIR "run.py"
    if (-not (Test-Path $runScript)) {
        Write-Result $false "未找到启动脚本: $runScript"
        return $false
    }

    $venvDir = Join-Path $BACKEND_DIR "venv"
    $pythonPath = Join-Path $venvDir "Scripts" "python"
    if ($IsLinux -or $IsMacOS) {
        $pythonPath = Join-Path $venvDir "bin" "python"
    }

    Write-Color ("  🔗 API 文档: http://localhost:8000/docs") "Yellow"
    Write-Color ("  🔗 备用文档: http://localhost:8000/redoc") "Yellow"

    try {
        Write-Step "启动后端 (按 Ctrl+C 停止) ..."
        Push-Location $BACKEND_DIR
        & $pythonPath $runScript
        Pop-Location
    } catch {
        Pop-Location
        Write-Result $false "启动失败: $_"
    }
}

# ===================== 主流程 =====================
function Main {
    Write-Color @"
╔══════════════════════════════════════════════════╗
║     ${PROJECT_NAME}                           ║
║     环境检查与一键安装脚本 (PowerShell)          ║
╚══════════════════════════════════════════════════╝
"@ "Magenta"

    $os = Test-OS
    Write-Color ("  操作系统: " + $os) "Cyan"
    $currentDir = (Get-Location).Path
    Write-Color ("  项目目录: " + $ProjectDir) "Cyan"
    Write-Color ("  执行目录: " + $currentDir) "Cyan"

    # ===== 第一步：环境检查 =====
    Write-Section "🔍 环境检查"

    $pyOk = Check-Python
    $pipOk = $false
    if ($pyOk) { $pipOk = Check-Pip }
    $gitOk = Check-Git
    $nodeOk = $null
    $npmOk = $null
    if (-not $SkipFrontend) {
        $nodeOk = Check-Node
        if ($nodeOk) { $npmOk = Check-Npm }
    }

    # 环境概要
    Write-Section "📋 环境概要"
    Write-Color ("  Python:    " + $(if ($pyOk) { "✅" } else { "❌" })) $(if ($pyOk) { "Green" } else { "Red" })
    Write-Color ("  pip:       " + $(if ($pipOk) { "✅" } else { "❌" })) $(if ($pipOk) { "Green" } else { "Red" })
    Write-Color ("  Node.js:   " + $(if ($nodeOk) { "✅" } else { if ($SkipFrontend) { "⏭️  跳过" } else { "❌" } })) $(if ($nodeOk) { "Green" } elseif ($SkipFrontend) { "Yellow" } else { "Red" })
    Write-Color ("  npm:       " + $(if ($npmOk) { "✅" } else { if ($SkipFrontend) { "⏭️  跳过" } else { "❌" } })) $(if ($npmOk) { "Green" } elseif ($SkipFrontend) { "Yellow" } else { "Red" })
    Write-Color ("  Git:       " + $(if ($gitOk) { "✅" } else { "⚠️  可选" })) $(if ($gitOk) { "Green" } else { "Yellow" })

    if (-not $pyOk) {
        Write-Color "`n❌ Python 环境不满足要求，请安装 Python 3.10 ~ 3.13 后重试" "Red"
        Write-Color "   下载地址: https://www.python.org/downloads/" "Yellow"
        exit 1
    }

    # ===== 第二步：后端安装 =====
    if (-not $SkipBackend) {
        $backendOk = Install-Backend
        if (-not $backendOk) {
            Write-Color "`n⚠️  后端安装未能全部完成，请检查上方错误信息" "Yellow"
        }
    } else {
        Write-Section "📍 后端环境安装"
        Write-Result $true "已跳过 (--SkipBackend)"
    }

    # ===== 第三步：前端安装 =====
    if (-not $SkipFrontend) {
        # Web 前端
        if (Test-Path $WEB_DIR) {
            $webOk = Install-Frontend -Dir $WEB_DIR -Name "Web"
        }

        # Mobile 前端（如果是 Node.js 项目）
        if (Test-Path (Join-Path $MOBILE_DIR "package.json")) {
            $mobileOk = Install-Frontend -Dir $MOBILE_DIR -Name "Mobile"
        }
    } else {
        Write-Section "📍 前端环境安装"
        Write-Result $true "已跳过 (--SkipFrontend)"
    }

    # ===== 第四步：数据库初始化 =====
    if (-not $SkipDbInit) {
        Init-Database
    } else {
        Write-Section "🗄️  数据库初始化"
        Write-Result $true "已跳过 (--SkipDbInit)"
    }

    # ===== 完成 =====
    Write-Section "🎉 环境准备完成！"
    Write-Color ""
    Write-Color "  启动后端服务:"
    Write-Color "    cd $BACKEND_DIR" "Yellow"
    Write-Color "    .\venv\Scripts\activate  # Windows" "Yellow"
    Write-Color "    source venv/bin/activate # macOS/Linux" "Yellow"
    Write-Color "    python run.py" "Yellow"
    Write-Color ""
    Write-Color "  或直接使用本脚本启动:"
    Write-Color "    .\setup_env.ps1 -Start" "Yellow"
    Write-Color ""
    Write-Color "  启动 Web 前端:"
    Write-Color "    cd $WEB_DIR" "Yellow"
    Write-Color "    pnpm dev  # 或 npm run dev" "Yellow"
    Write-Color "    访问 http://localhost:5173" "Yellow"
    Write-Color ""
    Write-Color "  一键启动 (后端 + 前端):"
    Write-Color "    cd $ProjectDir" "Yellow"
    Write-Color "    # Windows: 打开两个终端分别启动" "Yellow"
    Write-Color "    # 终端1: backend\venv\Scripts\python backend\run.py" "Yellow"
    Write-Color "    # 终端2: cd web && pnpm dev" "Yellow"
    Write-Color ""
}

# ===================== 入口 =====================
# 支持 -Start 参数直接启动后端
if ($args -contains "-Start") {
    Start-Backend
    exit
}

Main
