import { computed, reactive } from 'vue'

/**
 * PWA 安装引导状态（单例）。
 *
 * 约束：
 * - 只被动捕获 `beforeinstallprompt`，绝不超时后强行弹窗；
 * - 不实现自定义安装弹窗，入口必须可关闭、不遮挡首屏；
 * - iOS Safari 没有安装 API，只展示“分享 → 添加到主屏幕”说明，不伪造按钮。
 */
const DISMISS_KEY = 'pwa_install_dismissed_until'
const DISMISS_DURATION = 7 * 24 * 60 * 60 * 1000

function read_dismissed_until() {
  if (typeof localStorage === 'undefined') return 0
  const raw = Number(localStorage.getItem(DISMISS_KEY))
  return Number.isFinite(raw) && raw > 0 ? raw : 0
}

function detect_standalone() {
  if (typeof window === 'undefined') return false
  if (window.navigator?.standalone === true) return true
  if (typeof window.matchMedia !== 'function') return false
  try {
    return window.matchMedia('(display-mode: standalone)').matches === true
  } catch {
    return false
  }
}

/**
 * 判断 iOS Safari。
 * iPadOS 13+ 默认伪装成 Macintosh，需要结合 maxTouchPoints 判断；
 * iOS 上的 Chrome/Edge/Firefox 没有“添加到主屏幕”入口，避免给出无效引导。
 */
export function is_ios_safari(
  user_agent = typeof navigator === 'undefined' ? '' : navigator.userAgent,
  platform = typeof navigator === 'undefined' ? '' : navigator.platform,
  max_touch_points = typeof navigator === 'undefined' ? 0 : navigator.maxTouchPoints
) {
  const is_ios_device =
    /iphone|ipad|ipod/i.test(user_agent) ||
    (platform === 'MacIntel' && Number(max_touch_points) > 1)
  if (!is_ios_device) return false
  return !/CriOS|FxiOS|EdgiOS|OPiOS/i.test(user_agent)
}

const state = reactive({
  deferred_event: null,
  can_install: false,
  is_ios: is_ios_safari(),
  is_standalone: detect_standalone(),
  installed: detect_standalone(),
  dismissed_until: read_dismissed_until()
})

let listeners_bound = false
let display_mode_query = null
let expire_timer = null

function sync_standalone() {
  const standalone = detect_standalone()
  state.is_standalone = standalone
  if (standalone) {
    state.installed = true
    state.can_install = false
    state.deferred_event = null
  }
}

function handle_before_install_prompt(event) {
  // Chrome 要求 preventDefault，否则浏览器可能自行显示默认安装提示。
  event.preventDefault?.()
  if (state.is_standalone || state.installed) return
  state.deferred_event = event
  state.can_install = true
}

function handle_app_installed() {
  state.installed = true
  state.is_standalone = true
  state.can_install = false
  state.deferred_event = null
}

function bind_listeners() {
  if (typeof window === 'undefined' || listeners_bound) return
  listeners_bound = true
  window.addEventListener('beforeinstallprompt', handle_before_install_prompt)
  window.addEventListener('appinstalled', handle_app_installed)
  if (typeof window.matchMedia === 'function') {
    try {
      display_mode_query = window.matchMedia('(display-mode: standalone)')
      display_mode_query.addEventListener?.('change', sync_standalone)
    } catch {
      display_mode_query = null
    }
  }
}

const visible = computed(() => {
  if (state.is_standalone || state.installed) return false
  if (!state.can_install && !state.is_ios) return false
  return Date.now() >= state.dismissed_until
})

async function prompt_install() {
  if (state.is_standalone || state.installed) return false
  const event = state.deferred_event
  if (!event) return false

  state.deferred_event = null
  state.can_install = false
  try {
    event.prompt()
    const choice = event.userChoice
      ? await event.userChoice
      : { outcome: 'accepted' }
    // 用户明确拒绝系统弹窗后同样静默 7 天，避免每次进入页面都打扰。
    if (choice?.outcome !== 'accepted') dismiss()
    return choice?.outcome === 'accepted'
  } catch {
    return false
  }
}

function dismiss() {
  const until = Date.now() + DISMISS_DURATION
  state.dismissed_until = until
  try {
    localStorage.setItem(DISMISS_KEY, String(until))
  } catch {
    /* 隐私模式等场景写入失败时，仅本次会话记住关闭状态 */
  }
  clearTimeout(expire_timer)
  // 到点自动解除关闭状态，避免页面常驻时“7 天后仍不出现”。
  expire_timer = setTimeout(() => {
    state.dismissed_until = 0
    try {
      localStorage.removeItem(DISMISS_KEY)
    } catch {
      /* ignore */
    }
  }, DISMISS_DURATION)
}

export function useInstallPrompt() {
  bind_listeners()
  return {
    visible,
    can_install: computed(() => state.can_install),
    is_ios: computed(() => state.is_ios),
    is_standalone: computed(() => state.is_standalone),
    installed: computed(() => state.installed),
    prompt_install,
    dismiss
  }
}

/* 仅供单元测试重置单例状态，业务代码不要调用。 */
export function __resetInstallPromptState() {
  state.deferred_event = null
  state.can_install = false
  state.is_ios = false
  state.is_standalone = false
  state.installed = false
  state.dismissed_until = 0
  try {
    localStorage.removeItem(DISMISS_KEY)
  } catch {
    /* ignore */
  }
}

/* 仅供单元测试构造平台状态，业务代码不要调用。 */
export function __setInstallPromptState(partial) {
  Object.assign(state, partial)
}
