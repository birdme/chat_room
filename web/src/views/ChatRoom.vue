<template>
  <div class="chat-room">
    <div class="chat-header" ref="chat_header_ref">
      <el-button :icon="ArrowLeft" size="small" @click="goBack">返回</el-button>
      <h3>{{ channel_name }}</h3>
      <span class="connection-status" :class="connection_status.state" role="status">
        {{ connection_status.label }}
      </span>
      <el-tag type="info" size="small" effect="plain">
        {{ members.length }} 成员 / {{ online_count ?? 0 }} 在线
      </el-tag>
      <div class="chat-header-tools">
        <div class="chat-actions" :class="{ 'mobile-open': mobile_actions_open }">
          <el-button
            type="primary"
            size="small"
            :icon="User"
            circle
            title="成员列表"
            @click="mobile_actions_open = false; openMembersDialog()"
          />
          <el-button
            v-if="is_room_admin"
            type="success"
            size="small"
            @click="mobile_actions_open = false; openInviteDialog()"
          >
            邀请
          </el-button>
          <el-button
            type="primary"
            size="small"
            :icon="Download"
            circle
            title="导出聊天记录"
            @click="mobile_actions_open = false; exportMessages()"
          />
          <el-button
            type="danger"
            size="small"
            title="退出聊天室"
            @click="mobile_actions_open = false; leaveRoom()"
          >
            退出
          </el-button>
          <el-button
            class="chat-mobile-only"
            size="small"
            @click="mobile_actions_open = false; go_channels()"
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

    <div class="messages" ref="messagesRef" @scroll="handleScroll">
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

const room_id = ref(Number(route.params.id))
const channel_name = ref("")
const messages = ref([])
const inputText = ref("")
const draft_source = ref(`room:${route.params.id}`)
watch(inputText, (value) => {
  setChatDraft(value, draft_source.value)
})
onUnmounted(() => {
  clearChatDraft(draft_source.value)
})
const messagesRef = ref(null)
const ws_connected = ref(false)
const connection_phase = ref("connecting")
const connection_status = computed(() =>
  describe_connection(networkState.online, connection_phase.value)
)
const room_ready = ref(false)
const online_count = ref(null)
const PAGE_SIZE = 50
// 历史分页游标：从“最新”往前的条数。补拉新消息时同步增加，
// 避免 skip 仍按 messages.length 计算而跳过旧消息。
const history_loaded = ref(0)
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
let reconnectTimer = null
let last_pong_at = 0
let needs_sync = false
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
    const skip = history_loaded.value
    const res = await messageApi.list(roomId, { skip, limit: PAGE_SIZE })
    const list = res || []
    history_loaded.value += list.length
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

// 重连/回前台后补拉最新一页，按 id 去重，避免漏掉 WebSocket 断线期间的消息。
const syncRecentMessages = async () => {
  const current = room_id.value
  if (!current || !networkState.online || isUnmounted) return
  try {
    const res = await messageApi.list(current, { skip: 0, limit: PAGE_SIZE })
    if (current !== room_id.value) return
    const merged = merge_messages_by_id(messages.value, mark_is_self(res || []))
    if (merged.added) {
      history_loaded.value += merged.added
      messages.value = merged.messages
      await scrollToBottom()
    }
  } catch {
    // 网络再次抖动时保持现有消息，下一次恢复会重试。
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
  if (!networkState.online || isUnmounted) {
    connection_phase.value = networkState.online ? "disconnected" : "offline"
    return
  }

  connection_phase.value = "connecting"
  const url = getWebSocketUrl(roomId)
  const socket = new WebSocket(url)
  ws = socket
  wsConnId = Date.now()

  socket.onopen = () => {
    if (ws !== socket) return
    ws_connected.value = true
    connection_phase.value = "connected"
    last_pong_at = Date.now()
    startHeartbeat()
    // 首次连接不补拉，避免与 initRoom 的历史加载重复请求。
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
    ws_connected.value = false
    connection_phase.value = "disconnected"
    ws = null
    stopHeartbeat()
    // 组件卸载后不再重连
    const current = room_id.value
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
    ws_connected.value = false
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
          // 新消息会插入分页窗口最前面，游标同步 +1，避免下次翻页重复。
          history_loaded.value += 1
          scrollToBottom()
        }
      }
      break
    }

    case "message_deleted": {
      const before = messages.value.length
      messages.value = messages.value.filter((m) => m.id !== data.message_id)
      // 分页游标按“从最新往前数”计数，消息被删后整体前移一位。
      if (messages.value.length !== before && history_loaded.value > 0) {
        history_loaded.value -= 1
      }
      break
    }

    case "message_edited": {
      const target = messages.value.find((m) => m.id === data.message_id)
      if (target) target.content = data.content
      break
    }

    case "online_count":
      online_count.value = data.count ?? null
      break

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

// ---- 心跳 ----

const startHeartbeat = () => {
  stopHeartbeat()
  heartbeatTimer = setInterval(() => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return
    // 休眠恢复后旧连接可能一直是 OPEN 但实际已死，等待 pong 超时即重建。
    if (Date.now() - last_pong_at > realtimeConfig.heartbeatIntervalMs * 2) {
      needs_sync = true
      connectWebSocket(room_id.value)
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

// ---- 发送消息（WebSocket）----

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text) return
  if (!networkState.online) {
    ElMessage.warning("网络已断开，消息未发送")
    return
  }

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

const go_channels = () => {
  mobile_actions_open.value = false
  router.push("/channels")
}

const initRoom = async (roomId) => {
  unreadStore.clear("room_" + roomId)
  channel_name.value = `频道 #${roomId}`
  hasMore.value = true
  history_loaded.value = 0
  needs_sync = false
  messages.value = []
  if (!networkState.online) {
    // 离线仅展示应用壳，不请求鉴权接口，也不伪装成已加入房间。
    room_ready.value = false
    connection_phase.value = "offline"
    room_detail.value = null
    members.value = []
    return
  }
  connection_phase.value = "connecting"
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
  room_ready.value = true
}

onMounted(() => {
  initRoom(room_id.value)
  document.addEventListener("pointerdown", closeMobileActions)
  document.addEventListener("keydown", closeMobileActionsOnEscape)
})

// 回到前台时主动探测连接，不能等下一个心跳周期（iOS 后台会冻结 JS）。
useRealtimeLifecycle({
  on_resume: ({ stale }) => {
    if (isUnmounted || !networkState.online) return
    if (!room_ready.value) {
      initRoom(room_id.value)
      return
    }
    // 长时间后台后旧连接可能仍是 OPEN 但实际已死，直接重建。
    if (stale) {
      needs_sync = true
      connectWebSocket(room_id.value)
      return
    }
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      needs_sync = true
      connectWebSocket(room_id.value)
    } else {
      // 连接看似正常也要补拉，后台期间 WebSocket 可能已经丢过推送。
      ws.send(JSON.stringify({ type: "ping", conn_id: wsConnId }))
      needs_sync = false
      syncRecentMessages()
    }
  },
  on_online: () => {
    if (isUnmounted) return
    last_pong_at = Date.now()
    needs_sync = true
    if (!room_ready.value) {
      initRoom(room_id.value)
    } else {
      connectWebSocket(room_id.value)
    }
  },
  on_offline: () => {
    needs_sync = true
    connection_phase.value = "offline"
    // 离线时主动断开，避免 TCP 半开连接让界面误以为在线。
    if (ws) {
      ws.onclose = null
      ws.close()
      ws = null
    }
    stopHeartbeat()
    clearReconnectTimer()
  },
})

onUnmounted(() => {
  isUnmounted = true
  disconnectWebSocket()
  document.removeEventListener("pointerdown", closeMobileActions)
  document.removeEventListener("keydown", closeMobileActionsOnEscape)
})

watch(
  () => route.params.id,
  (newId) => {
    if (newId) {
      mobile_actions_open.value = false
      disconnectWebSocket()
      messages.value = []
      history_loaded.value = 0
      const id = Number(newId)
      room_id.value = id
      clearChatDraft(draft_source.value)
      draft_source.value = `room:${id}`
      inputText.value = ""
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
.connection-status {
  flex: none;
  padding: 1px 8px;
  border-radius: 10px;
  background: #f4f4f5;
  color: #909399;
  font-size: 12px;
  line-height: 18px;
}
.connection-status.online {
  background: #f0f9eb;
  color: #529b2e;
}
.connection-status.connecting {
  background: #fdf6ec;
  color: #b88230;
}
.connection-status.disconnected,
.connection-status.offline {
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
.chat-header-tools {
  display: flex;
  align-items: center;
  margin-left: auto;
}
.chat-more-btn,
.chat-mobile-only {
  display: none;
}

@media (max-width: 768px) {
  .chat-header {
    position: relative;
    gap: 8px;
    padding: 10px 12px;
  }
  .chat-header h3 {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .connection-status {
    flex: none;
  }
  .chat-header > .el-tag {
    display: none;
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
