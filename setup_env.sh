#!/usr/bin/env bash
# ============================================================
#  内网聊天室系统 - 环境检查与一键安装脚本 (Bash)
#  支持: Linux / macOS
# ============================================================

set -euo pipefail

# ---- 颜色 ----
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
GRAY='\033[0;90m'
NC='\033[0m' # No Color

# ---- 配置 ----
PROJECT_NAME="内网聊天室系统"
REQUIRED_PYTHON_VERSIONS=("3.10" "3.11" "3.12" "3.13")

# ---- 获取项目根目录 ----
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${PROJECT_DIR:-$SCRIPT_DIR}"
BACKEND_DIR="$PROJECT_DIR/backend"
WEB_DIR="$PROJECT_DIR/web"
MOBILE_DIR="$PROJECT_DIR/mobile"

# ---- 参数 ----
SKIP_FRONTEND=false
SKIP_BACKEND=false
SKIP_DB_INIT=false
START_BACKEND=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --skip-frontend) SKIP_FRONTEND=true; shift ;;
        --skip-backend)  SKIP_BACKEND=true;  shift ;;
        --skip-db-init)  SKIP_DB_INIT=true;  shift ;;
        --start)         START_BACKEND=true;  shift ;;
        --project-dir)   PROJECT_DIR="$2";    shift 2 ;;
        *) echo -e "${RED}未知参数: $1${NC}"; exit 1 ;;
    esac
done

# ---- 工具函数 ----
print_section() {
    echo -e "\n${CYAN}============================================================${NC}"
    echo -e "${CYAN}  $1${NC}"
    echo -e "${CYAN}============================================================${NC}"
}

step() {
    echo -e "  ${YELLOW}⏳${NC} $1"
}

ok() {
    echo -e "  ${GREEN}✅${NC} $1"
}

fail() {
    echo -e "  ${RED}❌${NC} $1"
}

info() {
    echo -e "  ${GRAY}$1${NC}"
}

# ========== 检测系统 ==========
detect_os() {
    case "$(uname -s)" in
        Linux*)  echo "Linux" ;;
        Darwin*) echo "macOS" ;;
        *)       echo "Unknown" ;;
    esac
}

# ========== 检查 Python ==========
check_python() {
    step "检查 Python 版本 ..."
    if ! command -v python3 &>/dev/null; then
        if command -v python &>/dev/null; then
            PY_CMD="python"
        else
            fail "未检测到 Python，请安装 Python 3.10 ~ 3.13"
            return 1
        fi
    else
        PY_CMD="python3"
    fi

    local version_str
    version_str=$("$PY_CMD" --version 2>&1 | grep -oP 'Python \K[\d.]+' || true)
    if [[ -z "$version_str" ]]; then
        fail "无法获取 Python 版本"
        return 1
    fi

    ok "Python $version_str"

    # 解析主版本.次版本
    local major minor
    IFS='.' read -r major minor _ <<< "$version_str"

    if [[ "$major" -eq 3 && "$minor" -ge 10 && "$minor" -le 13 ]]; then
        return 0
    else
        fail "Python 版本不在推荐范围 (3.10 ~ 3.13)，当前: $version_str"
        return 1
    fi
}

# ========== 检查 pip ==========
check_pip() {
    step "检查 pip ..."
    if ! "$PY_CMD" -m pip --version &>/dev/null; then
        fail "pip 未安装，尝试安装 ..."
        "$PY_CMD" -m ensurepip --upgrade 2>&1 | tail -1 || {
            fail "pip 安装失败，请手动安装: python3 -m ensurepip"
            return 1
        }
    fi
    local pip_ver
    pip_ver=$("$PY_CMD" -m pip --version 2>&1 | awk '{print $2}')
    ok "pip $pip_ver"
    return 0
}

# ========== 检查 Node.js ==========
check_node() {
    step "检查 Node.js ..."
    if ! command -v node &>/dev/null; then
        fail "未检测到 Node.js，请安装 Node.js 18+"
        return 1
    fi
    local ver
    ver=$(node --version 2>&1)
    ok "Node.js $ver"
    return 0
}

# ========== 检查 npm ==========
check_npm() {
    step "检查 npm ..."
    if ! command -v npm &>/dev/null; then
        fail "npm 未安装"
        return 1
    fi
    local ver
    ver=$(npm --version 2>&1)
    ok "npm $ver"
    return 0
}

# ========== 检查 Git ==========
check_git() {
    step "检查 Git ..."
    if ! command -v git &>/dev/null; then
        fail "未检测到 Git（可选）"
        return 1
    fi
    local ver
    ver=$(git --version 2>&1)
    ok "$ver"
    return 0
}

# ========== 安装后端 ==========
install_backend() {
    print_section "📍 后端环境安装"

    local venv_dir="$BACKEND_DIR/venv"
    local req_file="$BACKEND_DIR/requirements.txt"

    # 1. 虚拟环境
    if [[ ! -d "$venv_dir" ]]; then
        step "创建 Python 虚拟环境 ..."
        "$PY_CMD" -m venv "$venv_dir" 2>&1 | tail -1
        ok "虚拟环境创建成功: $venv_dir"
    else
        ok "虚拟环境已存在: $venv_dir"
    fi

    # 2. 安装依赖
    step "安装后端 Python 依赖 ..."

    local pip_path="$venv_dir/bin/pip"
    if [[ ! -f "$pip_path" ]]; then
        pip_path="$venv_dir/Scripts/pip"  # Windows cross
    fi

    if [[ ! -f "$req_file" ]]; then
        fail "未找到 requirements.txt: $req_file"
        return 1
    fi

    # 升级 pip
    "$pip_path" install --upgrade pip 2>&1 | tail -1

    # 安装依赖
    if ! "$pip_path" install -r "$req_file" 2>&1 | tail -5; then
        fail "依赖安装失败，尝试使用国内镜像 ..."
        if ! "$pip_path" install -r "$req_file" -i https://mirrors.aliyun.com/pypi/simple/ 2>&1 | tail -5; then
            fail "依赖安装失败"
            echo -e "  ${YELLOW}    尝试手动安装: pip install -r $req_file${NC}"
            return 1
        fi
    fi
    ok "后端依赖安装完成"

    # 3. .env
    if [[ -f "$BACKEND_DIR/.env.example" && ! -f "$BACKEND_DIR/.env" ]]; then
        step "从 .env.example 创建 .env ..."
        cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
        ok ".env 已创建"
    elif [[ -f "$BACKEND_DIR/.env" ]]; then
        ok ".env 已存在"
    fi

    # 4. 验证
    step "验证关键依赖 ..."
    local python_path="$venv_dir/bin/python"
    if [[ ! -f "$python_path" ]]; then
        python_path="$venv_dir/Scripts/python"
    fi
    if "$python_path" -c "import fastapi; import sqlalchemy; import uvicorn; print('fastapi:', fastapi.__version__); print('sqlalchemy:', sqlalchemy.__version__)" 2>&1; then
        ok "核心依赖验证通过"
    else
        fail "依赖验证失败"
    fi

    return 0
}

# ========== 安装前端 ==========
install_frontend() {
    local dir="$1"
    local name="$2"
    print_section "📍 ${name} 前端依赖安装"

    if [[ ! -f "$dir/package.json" ]]; then
        fail "未找到 package.json，跳过"
        return 1
    fi

    # 检测包管理器
    local use_pnpm=false
    local use_yarn=false
    if command -v pnpm &>/dev/null; then
        use_pnpm=true
    elif command -v yarn &>/dev/null; then
        use_yarn=true
    fi

    if [[ -d "$dir/node_modules" ]]; then
        ok "node_modules 已存在"
        return 0
    fi

    step "安装前端依赖 ..."
    (
        cd "$dir"
        if $use_pnpm; then
            info "使用 pnpm ..."
            pnpm install 2>&1 | tail -3
        elif $use_yarn; then
            info "使用 yarn ..."
            yarn install 2>&1 | tail -3
        else
            info "使用 npm ..."
            npm install 2>&1 | tail -3
        fi
    )

    if [[ -d "$dir/node_modules" ]]; then
        ok "${name} 前端依赖安装完成"
        return 0
    else
        fail "${name} 依赖安装失败"
        return 1
    fi
}

# ========== 初始化数据库 ==========
init_database() {
    print_section "🗄️  数据库初始化"

    # 寻找 init_db.py
    local init_script
    if [[ -f "$BACKEND_DIR/scripts/init_db.py" ]]; then
        init_script="$BACKEND_DIR/scripts/init_db.py"
    elif [[ -f "$BACKEND_DIR/init_db.py" ]]; then
        init_script="$BACKEND_DIR/init_db.py"
    else
        fail "未找到数据库初始化脚本"
        return 1
    fi

    local venv_dir="$BACKEND_DIR/venv"
    local python_path="$venv_dir/bin/python"
    if [[ ! -f "$python_path" ]]; then
        python_path="$venv_dir/Scripts/python"
    fi

    step "执行数据库初始化 ..."
    (
        cd "$BACKEND_DIR"
        "$python_path" "$init_script"
    )

    local exit_code=$?
    if [[ $exit_code -eq 0 ]]; then
        ok "数据库初始化完成"
        return 0
    else
        fail "数据库初始化失败 (exit code: $exit_code)"
        return 1
    fi
}

# ========== 启动后端 ==========
start_backend() {
    print_section "🚀 启动后端服务"

    local run_script="$BACKEND_DIR/run.py"
    if [[ ! -f "$run_script" ]]; then
        fail "未找到启动脚本: $run_script"
        return 1
    fi

    local venv_dir="$BACKEND_DIR/venv"
    local python_path="$venv_dir/bin/python"
    if [[ ! -f "$python_path" ]]; then
        python_path="$venv_dir/Scripts/python"
    fi

    echo -e "  ${YELLOW}🔗 API 文档: http://localhost:8000/docs${NC}"
    echo -e "  ${YELLOW}🔗 备用文档: http://localhost:8000/redoc${NC}"
    echo
    step "启动后端 (按 Ctrl+C 停止) ..."

    (
        cd "$BACKEND_DIR"
        "$python_path" "$run_script"
    )
}

# ============================================================
# 主流程
# ============================================================
main() {
    local os
    os=$(detect_os)

    echo -e "${MAGENTA}"
    echo "╔══════════════════════════════════════════════════╗"
    echo "║     ${PROJECT_NAME}                            ║"
    echo "║     环境检查与一键安装脚本 (Bash)               ║"
    echo "╚══════════════════════════════════════════════════╝"
    echo -e "${NC}"

    echo -e "  ${CYAN}操作系统:${NC} $os"
    echo -e "  ${CYAN}项目目录:${NC} $PROJECT_DIR"

    # ===== 第一步：环境检查 =====
    print_section "🔍 环境检查"

    PY_CMD="python3"
    if ! command -v python3 &>/dev/null; then
        if command -v python &>/dev/null; then
            PY_CMD="python"
        fi
    fi

    py_ok=false
    if check_python; then py_ok=true; fi

    pip_ok=false
    if $py_ok && check_pip; then pip_ok=true; fi

    check_git || true

    node_ok=false
    npm_ok=false
    if ! $SKIP_FRONTEND; then
        if check_node; then
            node_ok=true
            if check_npm; then npm_ok=true; fi
        fi
    fi

    # 环境概要
    print_section "📋 环境概要"
    if $py_ok; then echo -e "  ${GREEN}✅${NC} Python";   else echo -e "  ${RED}❌${NC} Python";   fi
    if $pip_ok; then echo -e "  ${GREEN}✅${NC} pip";      else echo -e "  ${RED}❌${NC} pip";      fi
    if $SKIP_FRONTEND; then
        echo -e "  ${YELLOW}⏭️${NC}  Node.js (跳过)"
        echo -e "  ${YELLOW}⏭️${NC}  npm (跳过)"
    else
        if $node_ok; then echo -e "  ${GREEN}✅${NC} Node.js"; else echo -e "  ${RED}❌${NC} Node.js"; fi
        if $npm_ok; then echo -e "  ${GREEN}✅${NC} npm";     else echo -e "  ${RED}❌${NC} npm";     fi
    fi

    if ! $py_ok; then
        echo -e "\n${RED}❌ Python 环境不满足要求，请安装 Python 3.10 ~ 3.13 后重试${NC}"
        echo -e "${YELLOW}   下载地址: https://www.python.org/downloads/${NC}"
        exit 1
    fi

    # ===== 第二步：后端安装 =====
    if ! $SKIP_BACKEND; then
        install_backend
    else
        print_section "📍 后端环境安装"
        ok "已跳过 (--skip-backend)"
    fi

    # ===== 第三步：前端安装 =====
    if ! $SKIP_FRONTEND; then
        if [[ -d "$WEB_DIR" ]]; then
            install_frontend "$WEB_DIR" "Web"
        fi
        if [[ -f "$MOBILE_DIR/package.json" ]]; then
            install_frontend "$MOBILE_DIR" "Mobile"
        fi
    else
        print_section "📍 前端环境安装"
        ok "已跳过 (--skip-frontend)"
    fi

    # ===== 第四步：数据库初始化 =====
    if ! $SKIP_DB_INIT; then
        init_database
    else
        print_section "🗄️  数据库初始化"
        ok "已跳过 (--skip-db-init)"
    fi

    # ===== 完成 =====
    print_section "🎉 环境准备完成！"
    echo ""
    echo -e "  启动后端服务:"
    echo -e "    ${YELLOW}cd $BACKEND_DIR${NC}"
    echo -e "    ${YELLOW}source venv/bin/activate${NC}"
    echo -e "    ${YELLOW}python run.py${NC}"
    echo ""
    echo -e "  或直接使用本脚本启动:"
    echo -e "    ${YELLOW}$0 --start${NC}"
    echo ""
    echo -e "  启动 Web 前端:"
    echo -e "    ${YELLOW}cd $WEB_DIR${NC}"
    echo -e "    ${YELLOW}pnpm dev  # 或 npm run dev${NC}"
    echo -e "    ${YELLOW}访问 http://localhost:5173${NC}"
    echo ""
    echo -e "  一键启动 (后端 + 前端):"
    echo -e "    ${YELLOW}# 终端1: cd $BACKEND_DIR && source venv/bin/activate && python run.py${NC}"
    echo -e "    ${YELLOW}# 终端2: cd $WEB_DIR && pnpm dev${NC}"
    echo ""
}

# ============================================================
# 入口
# ============================================================
if $START_BACKEND; then
    start_backend
    exit $?
fi

main "$@"
