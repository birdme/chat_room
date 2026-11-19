<template>
  <div class="chat-room">
    <div class="chat-header">
      <el-button :icon="ArrowLeft" size="small" @click="goBack">返回</el-button>
      <h3>{{ channelName }}</h3>
    </div>

    <div class="messages" ref="messagesRef">
      <div v-for="msg in messages" :key="msg.id" class="message-item" :class="{ 'self': msg.isSelf }">
        <div class="msg-meta">
          <span class="msg-user">{{ msg.sender_nickname || msg.sender_name }}</span>
          <span class="msg-time">{{ formatTime(msg.created_at) }}</span>
        </div>
        <div class="msg-content">{{ msg.content }}</div>
      </div>
    </div>

    <div class="chat-input">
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
import { ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { channelApi } from '@/api/channel'
import { messageApi } from '@/api/message'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const channelId = Number(route.params.id)
const channelName = ref('')
const messages = ref([])
const inputText = ref('')
const messagesRef = ref(null)

let pollTimer = null

const formatTime = (ts) => {
  if (!ts) return ''
  const d = new Date(ts)
  return d.toLocaleString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

const scrollToBottom = async () => {
  await nextTick()
  const el = messagesRef.value
  if (el) el.scrollTop = el.scrollHeight
}

const fetchMessages = async () => {
  try {
    const res = await messageApi.list(channelId)
    if (res.data) {
      const me = userStore.currentUser
      messages.value = res.data.map((m) => ({
        ...m,
        isSelf: me && (m.username === me.username || m.userId === me.id)
      }))
      await scrollToBottom()
    }
  } catch {
    // polling silently
  }
}

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text) return
  try {
    await messageApi.send(channelId, text)
    inputText.value = ''
    await fetchMessages()
  } catch (err) {
    ElMessage.error(err.message || '发送失败')
  }
}

const goBack = () => {
  router.push('/channels')
}

const startPolling = () => {
  stopPolling()
  pollTimer = setInterval(fetchMessages, 3000)
}

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

onMounted(async () => {
  try {
    const res = await channelApi.getDetail(channelId)
    channelName.value = res.data?.name || `频道 #${channelId}`
  } catch {
    channelName.value = `频道 #${channelId}`
  }
  await fetchMessages()
  startPolling()
})

onUnmounted(stopPolling)

watch(() => route.params.id, async (newId) => {
  if (newId) {
    await fetchMessages()
    startPolling()
  }
})
</script>

<style scoped>
.chat-room {
  display: flex;
  flex-direction: column;
  height: 100%;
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
  box-shadow: 0 1px 2px rgba(0,0,0,0.08);
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
  text-align: left;
}
.message-item.self .msg-content {
  background: #d9ecff;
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

