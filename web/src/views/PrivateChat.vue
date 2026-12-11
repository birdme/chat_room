<template>
  <div class="private-chat">
    <div class="chat-header">
      <el-button :icon="ArrowLeft" size="small" @click="goBack">返回</el-button>
      <div class="chat-title">
        <div class="user-avatar" :style="{ background: avatarColor(target_user_id, 1) }">
          {{ (target_user?.nickname || target_user?.username || '?')[0] }}
        </div>
        <span>{{ target_user?.nickname || target_user?.username || '未知用户' }}</span>
        <span class="status-dot online" :class="{ offline: !online }">●</span>
      </div>
      <div class="chat-actions">
        <el-button
          type="primary"
          size="small"
          :icon="Download"
          circle
          @click="exportMessages"
          title="导出聊天记录"
        />
      </div>
    </div>

    <div class="messages" ref="messagesRef">
      <div v-for="msg in messages" :key="msg.id" class="message-item" :class="{ self: msg.is_self }">
        <div class="msg-meta">
          <span class="msg-user">{{ msg.sender_name }}</span>
          <span class="msg-time">{{ formatTime(msg.created_at) }}</span>
        </div>
        <div v-if="msg.msg_type === 'file'" class="msg-content file-msg">
          <span
            v-if="msg.attachments && msg.attachments.length"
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
      />
      <el-button type="primary" :disabled="!inputText.trim()" @click="sendMessage" style="margin-left: 12px">
        发送
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { ElMessage } from "element-plus"
import { ArrowLeft, Download, Paperclip } from "@element-plus/icons-vue"
import { useUserStore } from "@/stores/user"
import request from "@/api/request"
import { messageApi } from "@/api/message"
import { useUnreadStore } from "@/stores/unread"
import { realtimeConfig } from "@/utils/realtimeConfig"

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const unreadStore = useUnreadStore()

const target_user_id = ref(Number(route.params.userId))
const target_user = ref(null)
const private_chat_id = ref(null)
const messages = ref([])
const inputText = ref("")
const messagesRef = ref(null)
const online = ref(true)
const file_input_ref = ref(null)

let ws = null
let heartbeatTimer = null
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
    messages.value = (msgs || []).slice().reverse().map((m) => ({
      ...m,
      is_self: me && (m.sender_id === me.id),
    }))
    await scrollToBottom()
    await connectWebSocket(private_chat_id.value)
  } catch (err) {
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
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "ping", conn_id: wsConnId }))
    }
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
  const url = getWebSocketUrl(chatId)
  ws = new WebSocket(url)
  wsConnId = Date.now()

  ws.onopen = () => {
    online.value = true
    startHeartbeat()
  }

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      handleWsMessage(data)
    } catch {
      // ignore
    }
  }

  ws.onclose = () => {
    online.value = false
    stopHeartbeat()
    // 组件卸载后不再重连
    const current = private_chat_id.value
    if (current && !isUnmounted) {
      setTimeout(() => connectWebSocket(current), realtimeConfig.reconnectIntervalMs)
    }
  }

  ws.onerror = () => {
    online.value = false
  }
}

const disconnectWebSocket = () => {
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
      online.value = true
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

onMounted(() => {
  initChat()
})

onUnmounted(() => {
  isUnmounted = true
  disconnectWebSocket()
})

watch(
  () => route.params.userId,
  (newId) => {
    if (newId) {
      disconnectWebSocket()
      messages.value = []
      target_user_id.value = Number(newId)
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
  font-size: 14px;
}
.status-dot.online {
  color: #67c23a;
}
.status-dot.offline {
  color: #c0c4cc;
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
.chat-input {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  border-top: 1px solid #e4e7ed;
  background: #fff;
}
.chat-input .el-textarea {
  flex: 1;
}
</style>
