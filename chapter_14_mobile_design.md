# 14. 手机端详细设计

## 14.1 技术选型

### 14.1.1 框架选择：uni-app

考虑到团队自己开发，且需要同时支持 Android 和 iOS，推荐使用 **uni-app**：

| 对比项     | 原生 App       | uni-app (Vue.js) | Flutter |
| ------- | ------------ | ---------------- | ------- |
| 开发语言    | Kotlin/Swift | Vue.js           | Dart    |
| 人员要求    | 两套人马         | 一套（前端）           | 一套      |
| 体验      | ★★★★★        | ★★★★☆            | ★★★★★   |
| 上手难度    | 较难           | 简单               | 中等      |
| 社区生态    | 好            | 很好               | 好       |
| **推荐度** | -            | **✓ 推荐**         | -       |

**uni-app 优势**：

- 一套代码同时输出 Android、iOS、H5
- 语法简单，前端团队可直接上手
- 配套 UI 组件库（uView）成熟
- 内网场景完全够用

### 14.1.2 服务器地址配置

- 支持用户在**设置页面**手动配置服务器地址
- 配置项包括：
  - API_BASE：HTTP 接口地址（如 http://192.168.1.100:3000）
  - WS_URL：WebSocket 地址（如 ws://192.168.1.100:3001）
- 配置信息存储在本地（uni.getStorageSync）
- 首次启动引导用户配置服务器地址

---

## 14.2 功能模块

| 功能模块    | 说明              | 优先级 |
| ------- | --------------- | --- |
| 启动页     | Logo + 加载动画     | P0  |
| 登录/注册   | 与 Web 端共用后端 API | P0  |
| 首页（消息）  | 聊天列表，类似微信对话列表   | P0  |
| 通讯录     | 在线用户列表 + 聊天室列表  | P0  |
| 聊天窗口    | 私聊/群聊消息收发       | P0  |
| 我的      | 个人信息、设置、退出登录    | P1  |
| 创建聊天室   | 发起新聊天室          | P1  |
| 文件/图片发送 | 本地文件选择上传        | P2  |

> **说明**：消息推送（离线通知）为可选功能，本次开发暂不实现。

---

## 14.3 页面流程图

`
                         App 启动
                           │
                           ▼
                    ┌───────────────┐
                    │   启动页      │  (1-2秒)
                    └───────┬───────┘
                            ▼
               ┌────────────┴────────────┐
               ▼                          ▼
         ┌─────────────┐          ┌─────────────┐
         │ 已登录？    │──否──→   │  登录/注册  │
         └──────┬──────┘          └──────┬──────┘
                 │ 是                     │
                 ▼                        │
          ┌───────────────┐               │
          │   底部导航栏   │               │
          │ 消息 | 通讯录 |               │
          │      | 我的   │               │
          └───────┬───────┘               │
                  │                       │
                  ▼                       │
          ┌───────────────┐               │
          │   消息列表页   │               │
          │ (聊天列表)    │               │
          └───────┬───────┘               │
                  │ 点击会话              │
                  ▼                       │
          ┌───────────────┐               │
          │   聊天窗口     │               │
          │ (私聊/群聊)   │               │
          └───────────────┘               │
                                                    │
                                                    ←── 登录成功后返回
`

---

## 14.4 页面详细设计

### 14.4.1 登录/注册页

- 邮箱 + 密码登录（与 Web 端一致）
- 注册页：邮箱 + 用户名 + 密码 + 确认密码
- 记住密码选项
- 背景使用渐变色（同 Web 端风格：蓝色主题）

### 14.4.2 首页（消息列表）

- 顶部标题：\"消息\"
- 列表项：头像 + 名称 + 最后一条消息 + 时间 + 未读数红点
- 右滑删除会话
- 下拉刷新
- 右上角\"+\"：发起私聊 / 创建群聊

### 14.4.3 通讯录页

- 顶部标题：\"通讯录\"
- 分段一：\"在线用户\"（带在线状态绿点）
- 分段二：\"聊天室\"（带人数）
- 点击用户 → 进入私聊
- 点击聊天室 → 进入群聊
- 右上角\"创建群聊\"按钮

### 14.4.4 聊天窗口

- 顶部：对方头像/名称 + 在线状态
- 中间：消息列表（气泡样式，左侧对方/右侧自己）
- 底部：输入框 + 发送按钮 + 附件按钮（图片/文件）
- 键盘弹出时界面自动上推

### 14.4.5 我的（个人中心）

- 头像 + 用户名 + 邮箱
- 功能项：服务器地址设置、修改密码、清理缓存、关于、退出登录

---

## 14.5 与后端通信设计

### 14.5.1 接口地址配置

在\"我的\"页面提供服务器地址配置功能：
- 首次使用时引导用户配置
- 支持修改 API 地址和 WebSocket 地址
- 配置成功后保存到本地存储

配置文件示例：
`javascript
// 本地存储的配置
const config = {
  API_BASE: 'http://192.168.1.100:3000',
  WS_URL: 'ws://192.168.1.100:3001'
};
`

### 14.5.2 API 接口清单

| 接口                                               | 方法   | 说明             |
| -------------------------------------------------- | ---- | -------------- |
| /api/auth/login                                    | POST | 登录             |
| /api/auth/register                                 | POST | 注册             |
| /api/auth/logout                                   | POST | 退出登录           |
| /api/auth/send_code                                | POST | 发送邮箱验证码       |
| /api/auth/login_code                               | POST | 验证码登录          |
| /api/auth/refresh                                  | POST | 刷新Token        |
| /api/users/online                                     | GET  | 在线用户列表        |
| /api/rooms                                     | GET  | 聊天室列表          |
| /api/rooms                                   | POST | 创建聊天室          |
| /api/rooms/{room_id}/apply                                 | POST | 加入聊天室          |
| /api/rooms/{room_id}/members                          | GET  | 获取聊天室成员        |
| /api/rooms/{room_id}/messages                         | GET  | 获取聊天室历史消息      |
| /api/rooms/{room_id}/applications                    | GET  | 获取聊天室入群申请列表   |
| /api/rooms/{room_id}/apply                            | POST | 申请加入聊天室       |
| /api/rooms/{room_id}/applications/{application_id}     | POST | 处理入群申请         |
| /api/rooms/{room_id}/export                           | GET  | 导出聊天室聊天记录     |
| /api/rooms/{room_id}/leave                         | POST | 用户主动退群         |
| /api/private/{user_id}                               | GET  | 获取私聊会话信息       |
| /api/private/{user_id}/messages                      | GET  | 获取私聊历史消息       |
| /api/messages/room/{room_id}/index                    | GET  | 获取群聊消息索引列表    |
| /api/messages/private/{user_id}/index                 | GET  | 获取私聊消息索引列表    |
| /api/messages/room/{room_id}/read                     | POST | 已读群聊消息         |
| /api/messages/private/{user_id}/read                  | POST | 已读私聊消息         |
| /api/rooms/{room_id}/files                                  | POST | 上传文件           |
| /api/files/{file_id}                                 | GET  | 下载文件            |
| /api/private/{user_id}                        | DELETE | 删除私聊会话        |

### 14.5.3 WebSocket 消息

| 事件                  | 方向 | 说明             |
| ------------------- | -- | -------------- |
| connect             | →  | 建立连接           |
| auth                | →  | 认证 token        |
| online_users        | ←  | 在线用户列表更新      |
| private_message     | ↔  | 私聊消息           |
| room_message        | ↔  | 群聊消息           |
| room_application    | ←  | 入群申请通知        |
| application_result  | ←  | 入群申请审批结果      |
| user_join_room      | ←  | 用户加入聊天室       |
| user_leave_room     | ←  | 用户离开聊天室       |
| message_read        | ←  | 消息已读通知        |
| disconnect          | ←  | 断开连接           |


#### 14.5.3.1 断线重连机制

采用**指数退避算法**实现自动重连：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| 初始间隔 | 1000ms | 首次重连等待时间 |
| 最大间隔 | 30000ms | 最大等待时间（30秒） |
| 退避系数 | 2 | 每次失败后间隔翻倍 |
| 最大重试次数 | 10 | 超过后停止自动重连 |

**重连流程：**
`
1. 监听 onClose / onError 事件
2. 检查重试次数是否超限
3. 计算等待时间：interval = min(initialInterval * (factor ^ retryCount), maxInterval)
4. 等待 interval 毫秒后尝试重新连接
5. 连接成功后重置重试计数器和间隔
6. 若达到最大重试次数，提示用户手动重试
`

**实现示例（uni-app）：**
`javascript
let retryCount = 0;
let reconnectTimer = null;
const initialInterval = 1000;
const maxInterval = 30000;
const factor = 2;
const maxRetries = 10;

function handleClose() {
    if (retryCount >= maxRetries) {
        uni.showToast({ title: '连接已断开，请手动重试', icon: 'none' });
        return;
    }
    const interval = Math.min(initialInterval * Math.pow(factor, retryCount), maxInterval);
    reconnectTimer = setTimeout(() => {
        connectWebSocket();
        retryCount++;
    }, interval);
}

function connectWebSocket() {
    uni.connectSocket({ url: WS_URL });
    // ... 配置监听器
}

uni.onSocketClose(() => {
    retryCount = 0;
    handleClose();
});
`

**注意事项：**
- 重连前需检查网络状态，无网络时延长检测间隔
- 重连成功后需重新认证 token
- App 进入后台时可暂停重连，进入前台后恢复
- 用户主动断开连接时应清除重连状态

### 14.5.4 消息未读状态同步

- 进入聊天窗口时，自动调用已读 API 标记消息为已读
- 消息列表页面显示每个会话的未读数红点
- 退出 App 时保留未读状态，下次登录后从服务端同步
- WebSocket 实时接收消息时更新本地未读数

---

## 14.6 UI 设计规范

### 14.6.1 颜色主题（与 Web 端统一）

`css
--primary-color: #409eff;    /* 主色：蓝色 */
--success-color: #67c23a;   /* 成功：绿色 */
--warning-color: #e6a23c;   /* 警告：橙色 */
--danger-color: #f56c6c;    /* 危险：红色 */
--text-primary: #303133;    /* 主文字 */
--text-secondary: #909399;  /* 次要文字 */
--background-color: #f5f7fa; /* 背景色 */
`

### 14.6.2 消息气泡样式

`
┌─────────────────┐
│ 对方发的消息     │  ← 灰色背景(#e9e9e9)，左侧对齐
└─────────────────┘

        ┌─────────────────┐
        │ 我发的消息       │  ← 蓝色背景(#409eff)，右侧对齐，白色文字
        └─────────────────┘
`

### 14.6.3 布局规范

- 底部导航栏高度：50px
- 顶部导航栏高度：44px
- 列表项高度：60px
- 消息气泡最大宽度：屏幕宽度的 70%
- 消息气泡圆角：8px
- 消息气泡内边距：10px

---

## 14.7 iOS 打包部署

### 14.7.1 打包方式

使用 uni-app 官方打包方案：
- 使用 HBuilderX 进行 iOS 打包
- 输出 .ipa 安装包

### 14.7.2 部署方式

| 方式 | 说明 | 适用场景 |
|------|------|----------|
| 企业分发 | 使用企业证书打包 .ipa，通过内部网站或二维码分发 | 企业内部使用（推荐） |
| TestFlight | 上传至 TestFlight，邀请测试用户安装 | 正式发布前的测试 |
| Ad Hoc | 限制设备数量的测试分发 | 少量设备测试 |

### 14.7.3 打包前检查清单

- [ ] 配置 App 图标（1024x1024）
- [ ] 配置启动页图片
- [ ] 设置 App 名称和 Bundle ID
- [ ] 配置 iOS 证书（企业证书或开发证书）
- [ ] 开启 WebSocket 域名白名单（若需要）
- [ ] 测试证书是否过期

---

## 14.8 开发计划

`
阶段一：基础框架（1周）
├── uni-app 项目初始化
├── 底部导航栏 + 页面框架
└── 登录/注册页

阶段二：核心功能（2周）
├── HTTP API 对接
├── WebSocket 连接
├── 消息列表 + 聊天窗口
└── 通讯录 + 用户列表

阶段三：完善功能（1周）
├── 创建聊天室
├── 个人信息页
├── 服务器地址配置
└── 文件/图片发送

阶段四：测试优化（1周）
├── 真机测试
├── 性能优化
└── iOS 打包测试
`

---

## 14.9 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-05 | 初始版本：新增手机端详细设计章节，包含 uni-app 技术选型、页面设计、API 接口、与后端通信设计、iOS 打包部署方案 |
