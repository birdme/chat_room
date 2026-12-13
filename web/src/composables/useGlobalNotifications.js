import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useUnreadStore } from '@/stores/unread'
import { realtimeConfig } from '@/utils/realtimeConfig'
import { useNetworkStatus } from '@/composables/useNetworkStatus'
import { useRealtimeLifecycle } from '@/composables/useRealtimeLifecycle'

export function useGlobalNotifications() {
  const route = useRoute()
  const userStore = useUserStore()
  const unreadStore = useUnreadStore()
  const networkState = useNetworkStatus()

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
  let last_pong_at = 0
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
    if (!networkState.online) return
    disconnect()
    disposed = false

    ws = new WebSocket(getWebSocketUrl())
    wsConnId = Date.now()

    ws.onopen = () => {
      connected.value = true
      last_pong_at = Date.now()
      heartbeatTimer = setInterval(() => {
        if (!ws || ws.readyState !== WebSocket.OPEN) return
        if (Date.now() - last_pong_at > realtimeConfig.heartbeatIntervalMs * 2) {
          // 半开连接：先主动关闭，onclose 会安排下一次重连。
          ws.close()
          return
        }
        ws.send(JSON.stringify({ type: 'ping', conn_id: currentConnId() }))
      }, realtimeConfig.heartbeatIntervalMs)
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'connected') {
          wsConnId = data.conn_id ?? wsConnId
        } else if (data.type === 'pong') {
          last_pong_at = Date.now()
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

  useRealtimeLifecycle({
    on_resume: ({ stale }) => {
      disposed = false
      if (stale) {
        connect()
        return
      }
      if (!ws || ws.readyState !== WebSocket.OPEN) {
        connect()
      } else {
        // 短时间切后台：立刻探活，不等下一个心跳周期。
        ws.send(JSON.stringify({ type: 'ping', conn_id: currentConnId() }))
      }
    },
    on_online: () => {
      // 从离线恢复时立刻重建通知连接，无需手动刷新页面。
      disposed = false
      connect()
    },
    on_offline: () => {
      clearTimers()
      if (ws) {
        ws.onclose = null
        ws.close()
        ws = null
      }
      connected.value = false
    }
  })

  return { connected }
}
