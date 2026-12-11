import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useUnreadStore } from '@/stores/unread'
import { realtimeConfig } from '@/utils/realtimeConfig'

export function useGlobalNotifications() {
  const route = useRoute()
  const userStore = useUserStore()
  const unreadStore = useUnreadStore()

  const is_viewing_message_source = (message) => {
    if (!message) return false
    if (message.room_id != null) {
      return route.name === 'ChatRoom' && Number(route.params.id) === message.room_id
    }
    if (message.private_chat_id != null) {
      return route.name === 'PrivateChat' && Number(route.params.userId) === message.sender_id
    }
    return false
  }

  let ws = null
  let heartbeatTimer = null
  let reconnectTimer = null
  let wsConnId = 0
  const connected = ref(false)
  let disposed = false

  const getWebSocketUrl = () => {
    const token = localStorage.getItem('token')
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${proto}//${location.host}/ws/notifications?token=${token}`
  }

  const currentConnId = () => ws ? wsConnId : null

  const clearTimers = () => {
    if (heartbeatTimer) {
      clearInterval(heartbeatTimer)
      heartbeatTimer = null
    }
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  const disconnect = () => {
    disposed = true
    clearTimers()
    if (ws) {
      ws.onclose = null
      ws.close()
      ws = null
    }
    connected.value = false
  }

  const connect = () => {
    if (disposed || !userStore.is_logged_in) return
    disconnect()
    disposed = false

    ws = new WebSocket(getWebSocketUrl())
    wsConnId = Date.now()

    ws.onopen = () => {
      connected.value = true
      heartbeatTimer = setInterval(() => {
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping', conn_id: currentConnId() }))
        }
      }, realtimeConfig.heartbeatIntervalMs)
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'connected') {
          wsConnId = data.conn_id ?? wsConnId
        } else if (data.type === 'pong') {
          // 收到心跳响应，保持连接活跃。
        } else if (data.type === 'new_message_notification') {
          const message = data.message
          if (!message) return
          if (is_viewing_message_source(message)) return

          if (message.room_id != null) {
            unreadStore.increment(`room_${message.room_id}`)
          } else if (message.private_chat_id != null) {
            unreadStore.increment(`private_${message.sender_id}`)
          }
        }
      } catch {
        // ignore invalid JSON
      }
    }

    ws.onclose = () => {
      connected.value = false
      if (!disposed) {
        reconnectTimer = setTimeout(connect, realtimeConfig.reconnectIntervalMs)
      }
    }
  }

  onMounted(connect)
  onUnmounted(disconnect)

  return { connected }
}
