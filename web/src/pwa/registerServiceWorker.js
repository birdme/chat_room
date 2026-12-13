import { registerSW } from 'virtual:pwa-register'
import { pwaState } from './pwaState'
import { purge_outdated_runtime_caches } from '@/composables/useRuntimeCache'

let update_sw = null
let reload_scheduled = false

function markPendingUpdate() {
  pwaState.need_refresh = true
  pwaState.update_postponed = false
}

function restorePendingUpdate(registration) {
  if (!registration?.waiting) return false
  markPendingUpdate()
  return true
}

function reloadOnce() {
  if (reload_scheduled) return
  reload_scheduled = true
  window.location.reload()
}

/**
 * 注册 Service Worker。
 *
 * - 仅在构建产物中注册：dev 环境返回 null，避免旧缓存干扰 HMR；
 * - 任何异常都只写入 pwaState，不向调用方抛出，保证应用挂载不受影响；
 * - 采用 prompt 模式：检测到新版本只置位 need_refresh，绝不自动刷新（聊天中会丢输入）。
 */
export function registerServiceWorker() {
  if (!import.meta.env.PROD) return null
  if (typeof window === 'undefined' || !('serviceWorker' in navigator)) return null

  try {
    update_sw = registerSW({
      immediate: true,
      onNeedRefresh() {
        markPendingUpdate()
      },
      onOfflineReady() {
        pwaState.offline_ready = true
      },
      onRegisteredSW(_sw_url, registration) {
        if (!registration) return
        pwaState.controlled = Boolean(navigator.serviceWorker.controller)
        // 页面重新打开时，新 SW 可能早已处于 waiting，此时不会再触发
        // onNeedRefresh；必须从 registration 恢复待更新状态。
        // 同时延迟复查一轮，避免注册 Promise 与 waiting 落定存在竞态。
        restorePendingUpdate(registration)
        setTimeout(() => {
          navigator.serviceWorker
            .getRegistration()
            .then(restorePendingUpdate)
            .catch(() => {})
        }, 2000)
        // 没有等待中的新 SW 时，页面与 SW 同版本，才清理旧前缀的运行时缓存
        // （如 chat-runtime-*-v0）；否则等用户确认更新后再清，避免旧 SW 还在用被删的缓存。
        if (!registration.waiting) {
          purge_outdated_runtime_caches().catch(() => {
            /* Cache Storage 不可用或清理失败都不影响主流程 */
          })
        }
        // 每小时检查一次更新；移动端 PWA 常驻后台，靠页面刷新触发更新太被动。
        setInterval(
          () => {
            registration.update().catch(() => {
              /* 离线/弱网下 update 失败属正常，不打扰用户 */
            })
          },
          60 * 60 * 1000
        )
      },
      onRegisterError(error) {
        pwaState.registration_error = error?.message || String(error)
        console.warn('[pwa] service worker 注册失败', error)
      }
    })
    return update_sw
  } catch (error) {
    pwaState.registration_error = error?.message || String(error)
    console.warn('[pwa] service worker 初始化异常', error)
    return null
  }
}

/**
 * 用户显式点击“更新”后调用：激活新 SW 并重载页面。
 * 只允许由 UI 事件触发，禁止在 onNeedRefresh 中自动调用。
 */
export async function applyServiceWorkerUpdate() {
  if (!update_sw) return false
  pwaState.need_refresh = false
  // 恢复出来的 waiting SW 没有经过 onNeedRefresh，Workbox 不会自动注册
  // controlling 监听；这里统一兜底，确保激活后一定加载新版本。
  navigator.serviceWorker?.addEventListener('controllerchange', reloadOnce, {
    once: true
  })
  // 新 SW 激活后旧运行时缓存不再被引用，先清掉再重载。
  await purge_outdated_runtime_caches().catch(() => {})
  await update_sw(true)
  // 极端情况下 controllerchange 没有到达，也不能永远停留在旧页面。
  setTimeout(reloadOnce, 3000)
  return true
}
