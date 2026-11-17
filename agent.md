# Agent 项目配置

## 0. 项目进度与变更记录
- 项目进度和所有变更记录统一以 project_status.md 为准
- 不再维护独立的 CHANGELOG.md 文件（已于 2026-11-17 删除）

## 1. 项目概述
- 项目名称: [请填写项目名称]
- 项目路径: D:\chat_room
- 描述: [请填写项目描述]

## 2. Git 管理配置

### 2.1 仓库信息
- 远程仓库: [请填写仓库地址]
- 分支: main

### 2.2 提交规范
- 提交信息格式: [type]: [description]
- type 类型:
  - feat: 新功能
  - fix: 修复bug
  - docs: 文档更新
  - style: 代码格式调整
  - refactor: 代码重构
  - perf: 性能优化
  - test: 测试相关

## 3. 每次修改后的 Git 操作流程

### 3.1 查看变更
`
git status
git diff
`

### 3.2 添加文件到暂存区
`
git add .
git add [文件名]
`

### 3.3 提交变更
`
git commit -m TYPE: 具体描述
`

### 3.4 推送到远程
`
git push origin main
`

## 4. 代码文件管理

### 4.1 需要纳入 Git 管理的文件类型
- 源代码文件 (.js, .ts, .py, .java, .cpp 等)
- 配置文件 (.json, .yaml, .xml, .env 等)
- 文档文件 (.md, .txt, .doc 等)
- 资源文件 (.png, .jpg, .svg 等，排除大文件)

### 4.2 忽略的文件 (.gitignore)
- 编译产物 (dist/, build/, out/)
- 依赖目录 (node_modules/, vendor/)
- 临时文件 (*.tmp, *.log)
- 系统文件 (.DS_Store, Thumbs.db)
- 环境敏感文件 (.env.local, secrets.json)

## 5. 常用 Git 命令速查

| 命令 | 说明 |
|------|------|
| git add . | 添加所有修改 |
| git commit -m feat: 添加新功能 | 提交变更 |
| git push | 推送到远程 |
| git pull | 拉取远程更新 |
| git status | 查看状态 |
| git log --oneline | 查看提交历史 |
| git diff | 查看变更内容 |
| git branch | 查看分支 |
| git checkout -b 分支名 | 创建并切换分支 |
