import { reactive } from 'vue'

/**
 * 全局网络状态（单例）。
 *
 * 说明：
 * - `navigator.onLine` 只能判断“网卡是否有连接”，不能证明后端可达；
 * - 所以离线时前端一律不发鉴权请求，恢复后再由各页面自行刷新；
 * - `notice_visible` 在恢复后保留 2 秒，用于展示“网络已恢复”。
 */
export const networkState = reactive({
  online: typeof navigator === 'undefined' ? true : navigator.onLine !== false,
  notice_visible: typeof navigator === 'undefined' ? false : navigator.onLine === false,
  just_restored: false
})

let hide_timer = null

function clearHideTimer() {
  if (hide_timer) {
    clearTimeout(hide_timer)
    hide_timer = null
  }
}

function markOffline() {
  clearHideTimer()
  networkState.online = false
  networkState.just_restored = false
  networkState.notice_visible = true
}

function markOnline() {
  if (networkState.online) return
  clearHideTimer()
  networkState.online = true
  networkState.just_restored = true
  networkState.notice_visible = true
  hide_timer = setTimeout(() => {
    hide_timer = null
    networkState.just_restored = false
    networkState.notice_visible = false
  }, 2000)
}

if (typeof window !== 'undefined') {
  window.addEventListener('offline', markOffline)
  window.addEventListener('online', markOnline)

  // DevTools 勾选 Offline 时通常只触发一次事件，初始化时再校正一次。
  if (navigator.onLine === false) markOffline()
}

export function useNetworkStatus() {
  return networkState
}
