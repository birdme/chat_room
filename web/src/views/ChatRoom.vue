<template>
  <div class="chat-room">
    <div class="chat-header">
      <el-button :icon="ArrowLeft" size="small" @click="goBack">返回</el-button>
      <h3>{{ channel_name }}</h3>
      <el-tag type="info" size="small" effect="plain">
        {{ members.length }} 成员 / {{ online_count ?? 0 }} 在线
      </el-tag>
      <div class="chat-actions">
        <el-button
          type="primary"
          size="small"
          :icon="User"
          circle
          @click="openMembersDialog"
          title="成员列表"
        />
        <el-button
          v-if="is_room_admin"
          type="success"
          size="small"
          @click="openInviteDialog"
        >
          邀请
        </el-button>
        <el-button
          type="primary"
          size="small"
          :icon="Download"
          circle
          @click="exportMessages"
          title="导出聊天记录"
        />
        <el-button
          type="danger"
          size="small"
          @click="leaveRoom"
          title="退出聊天室"
        >
          退出
        </el-button>
      </div>
    </div>

    <div class="messages" ref="messagesRef" @scroll="handleScroll">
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

    <!-- 成员列表弹窗 -->
    <el-dialog v-model="showMembers" title="成员列表" width="400px">
      <div class="member-list">
        <div v-for="m in members" :key="m.id" class="member-item">
          <div class="user-avatar" :style="{ background: avatarColor(m.id) }">
            {{ (m.nickname || m.username || '?')[0] }}
          </div>
          <span class="member-name">{{ m.nickname || m.username }}</span>
          <el-tag
            v-if="m.role === 'founder'"
            class="member-role"
            type="danger"
            size="small"
            effect="plain"
          >
            群主
          </el-tag>
          <el-tag
            v-else-if="m.role === 'admin'"
            class="member-role"
            type="warning"
            size="small"
            effect="plain"
          >
            管理员
          </el-tag>
          <el-button
            v-if="is_room_owner && m.role !== 'founder'"
            class="member-role-action"
            link
            type="primary"
            size="small"
            @click="toggleMemberRole(m)"
          >
            {{ m.role === 'admin' ? '取消管理员' : '设为管理员' }}
          </el-button>
        </div>
      </div>
    </el-dialog>

    <!-- 邀请用户弹窗 -->
    <el-dialog v-model="showInviteUser" title="邀请用户加入" width="420px">
      <el-select
        v-model="invite_user_id"
        filterable
        clearable
        placeholder="选择用户"
        style="width: 100%"
      >
        <el-option
          v-for="u in invitable_users"
          :key="u.id"
          :label="u.nickname || u.username"
          :value="u.id"
        />
      </el-select>
      <template #footer>
        <el-button @click="showInviteUser = false">取消</el-button>
        <el-button type="primary" :disabled="!invite_user_id" @click="handleInviteUser">发送邀请</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { ElMessage, ElMessageBox } from "element-plus"
import { ArrowLeft, User, Download, Paperclip } from "@element-plus/icons-vue"
import { useUserStore } from "@/stores/user"
import { channelApi } from "@/api/channel"
import { useUnreadStore } from "@/stores/unread"
import { messageApi } from "@/api/message"
import request from "@/api/request"
import { realtimeConfig } from "@/utils/realtimeConfig"

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const unreadStore = useUnreadStore()

const room_id = ref(Number(route.params.id))
const channel_name = ref("")
const messages = ref([])
const inputText = ref("")
const messagesRef = ref(null)
const ws_connected = ref(false)
const online_count = ref(null)
const PAGE_SIZE = 50
const hasMore = ref(true)
const loadingMore = ref(false)
const showMembers = ref(false)
const members = ref([])
const room_detail = ref(null)
const is_room_owner = ref(false)
const is_room_admin = computed(() => {
  if (is_room_owner.value) return true
  const me = members.value.find(
    (m) => m.id === userStore.current_user?.id
  )
  return me?.role === "admin"
})
const showInviteUser = ref(false)
const invite_user_id = ref(null)
const invitable_users = ref([])
const file_input_ref = ref(null)

const openInviteDialog = async () => {
  showInviteUser.value = true
  invite_user_id.value = null
  await fetchMembers()
  await fetchInvitableUsers()
}

const openMembersDialog = async () => {
  showMembers.value = true
  await fetchMembers()
}

const fetchInvitableUsers = async () => {
  try {
    const res = await request.get("/rooms/invitable-users")
    const member_ids = new Set(members.value.map((m) => m.id))
    invitable_users.value = (res || []).filter((u) => !member_ids.has(u.id))
  } catch {
    invitable_users.value = []
  }
}

const handleInviteUser = async () => {
  if (!invite_user_id.value) return
  try {
    await channelApi.inviteMember(room_id.value, invite_user_id.value)
    ElMessage.success("邀请已发送")
    showInviteUser.value = false
    invite_user_id.value = null
  } catch (err) {
    ElMessage.error(err.message || "邀请失败")
  }
}

let ws = null
let heartbeatTimer = null
let wsConnId = 0
let isUnmounted = false

// ---- 工具函数 ----

const formatTime = (ts) => {
  if (!ts) return ""
  const d = new Date(ts)
  return d.toLocaleString("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  })
}

const avatarColors = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399', '#9254de', '#36a3f7']

const avatarColor = (id) => {
  return avatarColors[id % avatarColors.length]
}

const scrollToBottom = async () => {
  await nextTick()
  const el = messagesRef.value
  if (el) el.scrollTop = el.scrollHeight
}

// ---- 加载历史消息（HTTP）----

const mark_is_self = (list) => {
  const me = userStore.current_user
  return list.map((m) => ({
    ...m,
    is_self: me && (m.sender_id === me.id || m.username === me.username),
  }))
}

const loadMoreMessages = async (roomId) => {
  if (loadingMore.value || !hasMore.value) return
  loadingMore.value = true
  try {
    const skip = messages.value.length
    const res = await messageApi.list(roomId, { skip, limit: PAGE_SIZE })
    const list = res || []
    if (list.length < PAGE_SIZE) {
      hasMore.value = false
    }
    if (list.length > 0) {
      // API 返回 desc(created_at)，反转成旧→新，插入到列表前面
      const older = mark_is_self(list.slice().reverse())
      messages.value = older.concat(messages.value)
      if (skip === 0) {
        await scrollToBottom()
      }
    }
  } catch {
    // ignore
  } finally {
    loadingMore.value = false
  }
}

const handleScroll = (e) => {
  const el = e.target
  // 滚动到顶部附近时加载更多
  if (el && el.scrollTop < 30) {
    loadMoreMessages(room_id.value)
  }
}

const exportMessages = async () => {
  try {
    const res = await request.get(`/rooms/${room_id.value}/export`, { responseType: 'blob' })
    const blob = new Blob([res])
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `room_${room_id.value}_chats.txt`
    a.click()
    URL.revokeObjectURL(url)
  } catch (err) {
    ElMessage.error(err.message || '导出失败')
  }
}

const fetchMembers = async () => {
  try {
    const res = await request.get(`/rooms/${room_id.value}/members`)
    members.value = res || []
  } catch {
    members.value = []
  }
}

const toggleMemberRole = async (member) => {
  const next_role = member.role === "admin" ? "member" : "admin"
  try {
    await request.put(
      `/rooms/${room_id.value}/members/${member.id}/role`,
      { role: next_role }
    )
    ElMessage.success(
      next_role === "admin" ? "已设为管理员" : "已取消管理员"
    )
    await fetchMembers()
  } catch (err) {
    ElMessage.error(err.message || "操作失败")
  }
}

const leaveRoom = async () => {
  try {
    await ElMessageBox.confirm(`确定退出"${channel_name.value}"？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await channelApi.leave(room_id.value)
    ElMessage.success('已退出聊天室')
    disconnectWebSocket()
    router.push("/")
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error(err.message || '退出失败')
    }
  }
}

const downloadFile = async (msg) => {
  if (!msg.attachments || !msg.attachments.length) return
  try {
    const res = await request.get(`/messages/files/${msg.attachments[0].id}/download`, { responseType: 'blob' })
    const blob = new Blob([res])
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = msg.attachments[0].original_name || msg.content || 'file'
    a.click()
    URL.revokeObjectURL(url)
  } catch (err) {
    ElMessage.error(err.message || '下载失败')
  }
}

const handleFileUpload = async (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  const formData = new FormData()
  formData.append('file', file)
  formData.append('room_id', room_id.value)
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

// ---- WebSocket ----

const getWebSocketUrl = (roomId) => {
  const token = localStorage.getItem("token")
  const proto = location.protocol === "https:" ? "wss:" : "ws:"
  return `${proto}//${location.host}/ws/room/${roomId}?token=${token}`
}

const connectWebSocket = (roomId) => {
  disconnectWebSocket()

  const url = getWebSocketUrl(roomId)
  ws = new WebSocket(url)
  wsConnId = Date.now()

  ws.onopen = () => {
    ws_connected.value = true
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
    ws_connected.value = false
    stopHeartbeat()
    // 组件卸载后不再重连
    const current = room_id.value
    if (current && !isUnmounted) {
      setTimeout(() => connectWebSocket(current), realtimeConfig.reconnectIntervalMs)
    }
  }

  ws.onerror = () => {
    ws_connected.value = false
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
      online_count.value = data.online_count ?? null
      break

    case "new_message": {
      const msg = data.message
      if (msg) {
        const me = userStore.current_user
        msg.is_self = me && (msg.sender_id === me.id)
        if (msg.room_id && msg.room_id !== room_id.value) {
          unreadStore.increment("room_" + msg.room_id)
        }
        // 去重：避免 WebSocket 推送和 HTTP 加载重复
        const exists = messages.value.some((m) => m.id === msg.id)
        if (!exists) {
          messages.value.push(msg)
          scrollToBottom()
        }
      }
      break
    }

    case "message_deleted":
      messages.value = messages.value.filter((m) => m.id !== data.message_id)
      break

    case "message_edited": {
      const target = messages.value.find((m) => m.id === data.message_id)
      if (target) target.content = data.content
      break
    }

    case "online_count":
      online_count.value = data.count ?? null
      break

    case "pong":
      // heartbeat response
      break

    case "error":
      ElMessage.warning(data.message || "WebSocket 错误")
      break

    default:
      break
  }
}

// ---- 心跳 ----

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

// ---- 发送消息（WebSocket）----

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text) return

  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(
      JSON.stringify({
        type: "new_message",
        room_id: room_id.value,
        content: text,
      })
    )
    inputText.value = ""
  } else {
    // WebSocket 未连接，降级为 HTTP 发送
    try {
      await messageApi.send(room_id.value, text)
      inputText.value = ""
    } catch (err) {
      ElMessage.error(err.message || "发送失败")
    }
  }
}

// ---- 生命周期 ----

const goBack = () => {
  router.push("/")
}

const initRoom = async (roomId) => {
  unreadStore.clear("room_" + roomId)
  channel_name.value = `频道 #${roomId}`
  hasMore.value = true
  messages.value = []
  // 先加入聊天室（已是成员则幂等成功）
  try {
    await channelApi.join(roomId)
  } catch (err) {
    // 如果加入失败（例如房间已满），仍然可以查看但不能发消息
    ElMessage.warning(err.message || '加入聊天室失败')
  }
  try {
    const res = await channelApi.getDetail(roomId)
    room_detail.value = res
    channel_name.value = res?.name || channel_name.value
    is_room_owner.value = userStore.current_user?.id === res?.owner_id
    await fetchMembers()
  } catch {
    // keep default
  }
  await loadMoreMessages(roomId)
  connectWebSocket(roomId)
  fetchMembers()
}

onMounted(() => {
  initRoom(room_id.value)
})

onUnmounted(() => {
  isUnmounted = true
  disconnectWebSocket()
})

watch(
  () => route.params.id,
  (newId) => {
    if (newId) {
      disconnectWebSocket()
      messages.value = []
      const id = Number(newId)
      room_id.value = id
      initRoom(id)
    }
  }
)
</script>

<style scoped>
.chat-room {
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
.chat-header h3 {
  margin: 0;
  font-size: 16px;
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
.chat-actions {
  display: flex;
  gap: 8px;
  margin-left: auto;
}
.member-list {
  max-height: 400px;
  overflow-y: auto;
}
.member-item {
  display: flex;
  align-items: center;
  padding: 8px 16px;
  border-bottom: 1px solid #ebeef5;
}
.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  margin-right: 10px;
  flex-shrink: 0;
}
.member-name {
  flex: 1;
  font-size: 14px;
  color: #303133;
}
.member-role {
  margin-right: 4px;
}
.member-role-action {
  margin-left: 8px;
}
.chat-actions .el-button + .el-button {
  margin-left: 0;
}
</style>
