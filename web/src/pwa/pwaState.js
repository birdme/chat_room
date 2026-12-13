import { reactive } from 'vue'

/**
 * Service Worker 的全局可见状态。
 *
 * 约束：
 * - 这里只存“状态”，不在这里做任何刷新/导航，避免注册逻辑与页面生命周期互相纠缠；
 * - 所有字段都允许保持 false/null，应用在未注册 SW 时必须照常工作。
 */
export const pwaState = reactive({
  /** 已检测到新版本，等待用户确认后才激活 */
  need_refresh: false,
  /** 用户点击“稍后”，本次会话内不再自动弹出，但保留待更新状态 */
  update_postponed: false,
  /** 当前构建版本号，由 Vite define 注入 */
  version: __APP_VERSION__,
  /** 首次预缓存完成，断网可打开应用壳 */
  offline_ready: false,
  /** 注册/更新失败信息；仅记录，不阻塞页面 */
  registration_error: null,
  /** 当前页面是否已由 SW 控制 */
  controlled: false
})

export function resetPwaError() {
  pwaState.registration_error = null
}

/** 用户选择“稍后”：只隐藏提示条，不丢弃待更新状态。 */
export function postponePwaUpdate() {
  pwaState.update_postponed = true
}

/** 用户主动打开“有新版本”入口时，重新展示提示。 */
export function revealPwaUpdate() {
  pwaState.update_postponed = false
}
