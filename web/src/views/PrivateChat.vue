<template>
  <div class="private-chat">
    <div class="chat-header" ref="chat_header_ref">
      <el-button :icon="ArrowLeft" size="small" @click="goBack">返回</el-button>
      <div class="chat-title">
        <div class="user-avatar" :style="{ background: avatarColor(target_user_id, 1) }">
          {{ (target_user?.nickname || target_user?.username || '?')[0] }}
        </div>
        <span>{{ target_user?.nickname || target_user?.username || '未知用户' }}</span>
        <span class="status-dot" :class="connection_status.state" role="status">
          {{ connection_status.label }}
        </span>
      </div>
      <div class="chat-header-tools">
        <div class="chat-actions" :class="{ 'mobile-open': mobile_actions_open }">
          <el-button
            type="primary"
            size="small"
            :icon="Download"
            circle
            class="chat-desktop-action"
            @click="mobile_actions_open = false; exportMessages()"
            title="导出聊天记录"
          />
          <el-button
            class="chat-mobile-only"
            size="small"
            @click="mobile_actions_open = false; exportMessages()"
          >
            导出聊天记录
          </el-button>
          <el-button
            class="chat-mobile-only"
            size="small"
            @click="mobile_actions_open = false; router.push('/channels')"
          >
            频道列表
          </el-button>
        </div>
        <button
          class="chat-more-btn"
          type="button"
          :aria-expanded="mobile_actions_open"
          @click="mobile_actions_open = !mobile_actions_open"
        >
          更多
        </button>
      </div>
    </div>

    <div class="messages" ref="messagesRef">
      <div v-for="msg in messages" :key="msg.id" class="message-item" :class="{ self: msg.is_self }">
        <div class="msg-meta">
          <span class="msg-user">{{ msg.sender_name }}</span>
          <span class="msg-time">{{ formatTime(msg.created_at) }}</span>
        </div>
        <div v-if="msg.msg_type === 'file'" class="msg-content file-msg">
          <img
            v-if="isImageAttachment(msg)"
            class="image-preview"
            :src="msg.attachments[0].url"
            :alt="msg.attachments[0].original_name || '图片'"
            loading="lazy"
            @error="markImageBroken(msg)"
          />
          <span
            v-else-if="msg.attachments && msg.attachments.length"
            class="file-link"
            @click.prevent="downloadFile(msg)"
          >
            📎 {{ msg.attachments[0].original_name || msg.content }}
          </span>
          <span v-else>📎 {{ msg.content }}</span>
        </div>
        <div v-else class="msg-content">{{ msg.content }}</div>
      </div>
    </div>

    <div class="chat-input">
      <el-button :icon="Paperclip" circle size="small" @click="file_input_ref?.click()" title="发送文件" />
      <input
        ref="file_input_ref"
        type="file"
        style="display: none"
        @change="handleFileUpload"
      />
      <el-input
        v-model="inputText"
        type="textarea"
        :rows="2"
        placeholder="输入消息..."
        resize="none"
        @keydown.enter.ctrl="sendMessage"
        @focus="scrollToBottom"
        @click="scrollToBottom"
      />
      <el-button
        type="primary"
        :disabled="!inputText.trim() || !networkState.online"
        @click="sendMessage"
        style="margin-left: 12px"
      >
        {{ networkState.online ? '发送' : '离线' }}
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { ElMessage } from "element-plus"
import { ArrowLeft, Download, Paperclip } from "@element-plus/icons-vue"
import { useUserStore } from "@/stores/user"
import request from "@/api/request"
import { messageApi } from "@/api/message"
import { useUnreadStore } from "@/stores/unread"
import { realtimeConfig } from "@/utils/realtimeConfig"
import { useNetworkStatus } from "@/composables/useNetworkStatus"
import { useRealtimeLifecycle } from "@/composables/useRealtimeLifecycle"
import { merge_messages_by_id } from "@/utils/messageMerge"
import { describe_connection } from "@/utils/realtimeStatus"
import { setChatDraft, clearChatDraft } from "@/utils/chatDraft"

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const unreadStore = useUnreadStore()
const networkState = useNetworkStatus()

const target_user_id = ref(Number(route.params.userId))
const target_user = ref(null)
const private_chat_id = ref(null)
const messages = ref([])
const inputText = ref("")
const draft_source = ref(`private:${route.params.userId}`)
watch(inputText, (value) => {
  setChatDraft(value, draft_source.value)
})
onUnmounted(() => {
  clearChatDraft(draft_source.value)
})
const messagesRef = ref(null)
const connection_phase = ref("connecting")
const connection_status = computed(() =>
  describe_connection(networkState.online, connection_phase.value)
)
const file_input_ref = ref(null)
const mobile_actions_open = ref(false)
const chat_header_ref = ref(null)
// 图片附件加载失败（如断网且未缓存）时退回文件名链接，避免出现破图。
const broken_image_ids = ref(new Set())

const isImageAttachment = (msg) => {
  const att = msg.attachments?.[0]
  if (!att?.url) return false
  if (!att.mime_type?.startsWith("image/")) return false
  return !broken_image_ids.value.has(msg.id)
}

const markImageBroken = (msg) => {
  const next = new Set(broken_image_ids.value)
  next.add(msg.id)
  broken_image_ids.value = next
}

let ws = null
let heartbeatTimer = null
let reconnectTimer = null
let last_pong_at = 0
let needs_sync = false
let wsConnId = 0
let isUnmounted = false

const avatarColors = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399', '#9254de', '#36a3f7']

const avatarColor = (id, offset = 0) => {
  return avatarColors[(id + offset) % avatarColors.length]
}

const formatTime = (ts) => {
  if (!ts) return ""
  const d = new Date(ts)
  return d.toLocaleString("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  })
}

const scrollToBottom = async () => {
  await nextTick()
  const el = messagesRef.value
  if (el) el.scrollTop = el.scrollHeight
}

const initChat = async () => {
  unreadStore.clear("private_" + target_user_id.value)
  if (!networkState.online) {
    connection_phase.value = "offline"
    return
  }
  connection_phase.value = "connecting"
  needs_sync = false
  try {
    const res = await request.get(`/private/${target_user_id.value}`)
    private_chat_id.value = res.private_chat_id
    target_user.value = {
      id: res.target_user_id,
      nickname: res.target_nickname,
      username: res.target_username,
      avatar: res.target_avatar,
    }
    // 加载历史消息
    const msgs = await messageApi.listPrivate(private_chat_id.value, { skip: 0, limit: 100 })
    const me = userStore.current_user
    messages.value = (msgs || [])
      .slice()
      .reverse()
      .map((m) => ({
        ...m,
        is_self: me && (m.sender_id === me.id),
      }))
    await scrollToBottom()
    await connectWebSocket(private_chat_id.value)
  } catch (err) {
    connection_phase.value = networkState.online ? "disconnected" : "offline"
    ElMessage.error(err.message || '初始化私聊失败')
  }
}

const getWebSocketUrl = (chatId) => {
  const token = localStorage.getItem("token")
  const proto = location.protocol === "https:" ? "wss:" : "ws:"
  return `${proto}//${location.host}/ws/private/${chatId}?token=${token}`
}

const startHeartbeat = () => {
  stopHeartbeat()
  heartbeatTimer = setInterval(() => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return
    if (Date.now() - last_pong_at > realtimeConfig.heartbeatIntervalMs * 2) {
      needs_sync = true
      connectWebSocket(private_chat_id.value)
      return
    }
    ws.send(JSON.stringify({ type: "ping", conn_id: wsConnId }))
  }, realtimeConfig.heartbeatIntervalMs)
}

const stopHeartbeat = () => {
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer)
    heartbeatTimer = null
  }
}

const connectWebSocket = (chatId) => {
  disconnectWebSocket()
  if (!networkState.online || isUnmounted) {
    connection_phase.value = networkState.online ? "disconnected" : "offline"
    return
  }
  connection_phase.value = "connecting"
  const url = getWebSocketUrl(chatId)
  const socket = new WebSocket(url)
  ws = socket
  wsConnId = Date.now()

  socket.onopen = () => {
    if (ws !== socket) return
    connection_phase.value = "connected"
    last_pong_at = Date.now()
    startHeartbeat()
    if (needs_sync) {
      needs_sync = false
      syncRecentMessages()
    }
  }

  socket.onmessage = (event) => {
    if (ws !== socket) return
    try {
      const data = JSON.parse(event.data)
      handleWsMessage(data)
    } catch {
      // ignore
    }
  }

  socket.onclose = () => {
    if (ws !== socket) return
    connection_phase.value = "disconnected"
    ws = null
    stopHeartbeat()
    // 组件卸载后不再重连
    const current = private_chat_id.value
    if (current && !isUnmounted && networkState.online) {
      clearReconnectTimer()
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null
        needs_sync = true
        connectWebSocket(current)
      }, realtimeConfig.reconnectIntervalMs)
    }
  }

  socket.onerror = () => {
    if (ws !== socket) return
    connection_phase.value = "disconnected"
  }
}

const clearReconnectTimer = () => {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer)
    reconnectTimer = null
  }
}

const disconnectWebSocket = () => {
  clearReconnectTimer()
  stopHeartbeat()
  if (ws) {
    ws.onclose = null
    ws.close()
    ws = null
  }
}

const handleWsMessage = (data) => {
  switch (data.type) {
    case "connected":
      wsConnId = data.conn_id ?? wsConnId
      break
    case "new_message": {
      const msg = data.message
      if (msg) {
        const me = userStore.current_user
        msg.is_self = me && (msg.sender_id === me.id)
        if (!msg.is_self && msg.sender_id !== target_user_id.value) {
          unreadStore.increment("private_" + msg.sender_id)
        }
        const exists = messages.value.some((m) => m.id === msg.id)
        if (!exists) {
          messages.value.push(msg)
          scrollToBottom()
        }
      }
      break
    }
    case "pong":
      last_pong_at = Date.now()
      break

    case "error":
      ElMessage.warning(data.message || "WebSocket 错误")
      break
    default:
      break
  }
}

const sendMessage = () => {
  const text = inputText.value.trim()
  if (!text) return
  if (!networkState.online) {
    ElMessage.warning("网络已断开，消息未发送")
    return
  }

  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({
      type: "new_message",
      private_chat_id: private_chat_id.value,
      content: text,
    }))
    inputText.value = ""
  } else {
    ElMessage.warning("连接未建立，请稍后重试")
  }
}

// 重连后补拉最新一页，按 id 去重；历史分页仍走 skip=0 的首屏加载。
const syncRecentMessages = async () => {
  const chatId = private_chat_id.value
  if (!chatId || !networkState.online || isUnmounted) return
  try {
    const res = await messageApi.listPrivate(chatId, { skip: 0, limit: 100 })
    if (chatId !== private_chat_id.value) return
    const me = userStore.current_user
    const incoming = (res || [])
      .slice()
      .reverse()
      .map((m) => ({ ...m, is_self: me && (m.sender_id === me.id) }))
    const merged = merge_messages_by_id(messages.value, incoming)
    if (merged.added) {
      messages.value = merged.messages
      await scrollToBottom()
    }
  } catch {
    // 留待下一次恢复或重连重试。
  }
}

const exportMessages = async () => {
  try {
    const res = await request.get(`/private/${target_user_id.value}/export`, { responseType: 'blob' })
    const blob = new Blob([res])
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    const filename = `private_${target_user_id.value}_chats.txt`
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  } catch (err) {
    ElMessage.error(err.message || '导出失败')
  }
}

const downloadFile = async (msg) => {
  if (!msg.attachments || !msg.attachments.length) return
  try {
    const res = await request.get(`/messages/files/${msg.attachments[0].id}/download`, { responseType: "blob" })
    const blob = new Blob([res])
    const url = URL.createObjectURL(blob)
    const a = document.createElement("a")
    a.href = url
    a.download = msg.attachments[0].original_name || msg.content || "file"
    a.click()
    URL.revokeObjectURL(url)
  } catch (err) {
    ElMessage.error(err.message || "下载失败")
  }
}
const handleFileUpload = async (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  
  const formData = new FormData()
  formData.append('file', file)
  if (private_chat_id.value) {
    formData.append('private_chat_id', private_chat_id.value)
  }
  
  try {
    await request.post('/messages/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    ElMessage.success('文件上传成功')
    e.target.value = ''
  } catch (err) {
    ElMessage.error(err.message || '上传失败')
  }
}

const goBack = () => {
  router.push("/")
}

const closeMobileActions = (event) => {
  if (!mobile_actions_open.value) return
  const header = chat_header_ref.value
  if (header && !header.contains(event.target)) {
    mobile_actions_open.value = false
  }
}

const closeMobileActionsOnEscape = (event) => {
  if (event.key === "Escape") {
    mobile_actions_open.value = false
  }
}

onMounted(() => {
  initChat()
  document.addEventListener("pointerdown", closeMobileActions)
  document.addEventListener("keydown", closeMobileActionsOnEscape)
})

onUnmounted(() => {
  isUnmounted = true
  disconnectWebSocket()
  document.removeEventListener("pointerdown", closeMobileActions)
  document.removeEventListener("keydown", closeMobileActionsOnEscape)
})

// 切后台/锁屏回来：连接可能已被系统冻结，主动探测而不是等心跳。
useRealtimeLifecycle({
  on_resume: ({ stale }) => {
    if (isUnmounted || !networkState.online) return
    if (!private_chat_id.value) {
      initChat()
      return
    }
    // 长时间后台后旧连接可能仍是 OPEN 但实际已死，直接重建。
    if (stale) {
      needs_sync = true
      connectWebSocket(private_chat_id.value)
      return
    }
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      needs_sync = true
      connectWebSocket(private_chat_id.value)
    } else {
      // 连接看似正常也补拉，后台期间可能丢过推送。
      ws.send(JSON.stringify({ type: "ping", conn_id: wsConnId }))
      needs_sync = false
      syncRecentMessages()
    }
  },
  on_online: () => {
    if (isUnmounted) return
    last_pong_at = Date.now()
    needs_sync = true
    // 断线期间 private_chat_id 可能还没拿到，恢复后重新走一次初始化补数据。
    if (private_chat_id.value) {
      connectWebSocket(private_chat_id.value)
    } else {
      initChat()
    }
  },
  on_offline: () => {
    needs_sync = true
    connection_phase.value = "offline"
    if (ws) {
      ws.onclose = null
      ws.close()
      ws = null
    }
    stopHeartbeat()
    clearReconnectTimer()
  },
})

watch(
  () => route.params.userId,
  (newId) => {
    if (newId) {
      mobile_actions_open.value = false
      disconnectWebSocket()
      messages.value = []
      target_user_id.value = Number(newId)
      clearChatDraft(draft_source.value)
      draft_source.value = `private:${newId}`
      inputText.value = ""
      initChat()
    }
  }
)
</script>

<style scoped>
.private-chat {
  display: flex;
  flex-direction: column;
  height: 100%;
  width: 100%;
}
.chat-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid #e4e7ed;
  background: #fff;
}
.chat-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
}
.chat-actions {
  display: flex;
  gap: 8px;
  margin-left: auto;
}
.chat-header-tools {
  display: flex;
  align-items: center;
  margin-left: auto;
}
.chat-more-btn,
.chat-mobile-only {
  display: none;
}
.chat-title .user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  flex-shrink: 0;
}
.status-dot {
  flex: none;
  padding: 1px 8px;
  border-radius: 10px;
  background: #f4f4f5;
  color: #909399;
  font-size: 12px;
  line-height: 18px;
}
.status-dot.online {
  background: #f0f9eb;
  color: #529b2e;
}
.status-dot.connecting {
  background: #fdf6ec;
  color: #b88230;
}
.status-dot.disconnected,
.status-dot.offline {
  background: #f4f4f5;
  color: #909399;
}
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #f5f7fa;
}
.message-item {
  margin-bottom: 12px;
}
.message-item.self {
  text-align: right;
}
.msg-meta {
  margin-bottom: 4px;
}
.msg-user {
  font-weight: 600;
  font-size: 13px;
  color: #409eff;
}
.msg-time {
  margin-left: 8px;
  font-size: 12px;
  color: #909399;
}
.msg-content {
  display: inline-block;
  max-width: 70%;
  padding: 8px 14px;
  border-radius: 8px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
  text-align: left;
}
.message-item.self .msg-content {
  background: #d9ecff;
}
.msg-content.file-msg {
  background: #f0f9eb;
  border: 1px solid #e4e7ed;
  padding: 8px 12px;
}
.file-link {
  color: #409eff;
  text-decoration: none;
  font-size: 14px;
}
.file-link:hover {
  text-decoration: underline;
}
.image-preview {
  display: block;
  max-width: 240px;
  max-height: 240px;
  border-radius: 6px;
  background: #f5f7fa;
}
.chat-input {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  padding-bottom: calc(12px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid #e4e7ed;
  background: #fff;
}
.chat-input .el-textarea {
  flex: 1;
}

@media (max-width: 768px) {
  .chat-header {
    position: relative;
    gap: 8px;
    padding: 10px 12px;
  }
  /* 头部按钮在窄屏收进“更多”，标题占据剩余宽度并省略超长昵称 */
  .chat-title {
    flex: 1;
    min-width: 0;
    overflow: hidden;
  }
  .chat-title > span:not(.status-dot) {
    flex: 1;
    min-width: 0;
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .chat-header-tools {
    position: relative;
    flex: none;
  }
  .chat-actions {
    display: none;
  }
  .chat-more-btn {
    display: inline-flex;
    align-items: center;
    min-height: 36px;
    padding: 0 10px;
    border: 1px solid #dcdfe6;
    border-radius: 6px;
    background: #fff;
    color: #606266;
    font-size: 13px;
  }
  .chat-actions.mobile-open {
    display: flex;
    position: absolute;
    top: calc(100% + 4px);
    right: 0;
    z-index: 30;
    flex-direction: column;
    align-items: stretch;
    gap: 6px;
    min-width: 132px;
    padding: 8px;
    border: 1px solid #e4e7ed;
    border-radius: 10px;
    background: #fff;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.14);
  }
  .chat-actions.mobile-open > .el-button {
    display: inline-flex;
    justify-content: center;
    width: 100%;
    margin-left: 0;
  }
  .chat-actions.mobile-open > .chat-desktop-action {
    display: none;
  }
  .messages {
    padding: 12px;
    padding-bottom: calc(12px + env(safe-area-inset-bottom, 0px));
  }
  .image-preview {
    max-width: min(240px, 62vw);
    max-height: 240px;
  }
  .chat-input {
    gap: 6px;
    padding: 8px 10px;
    padding-bottom: calc(8px + env(safe-area-inset-bottom, 0px));
  }
}
</style>
