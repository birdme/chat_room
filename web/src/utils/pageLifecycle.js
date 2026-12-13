/**
 * 页面恢复监听：
 * - visibilitychange：移动端切后台/锁屏后回到前台；
 * - pageshow(persisted)：iOS/Chrome 从往返缓存（bfcache）恢复时可见性事件不一定触发。
 *
 * 返回清理函数，调用方必须在卸载时执行，避免监听器泄漏。
 */
export function bindPageLifecycle({ on_resume, on_hide } = {}) {
  if (typeof document === 'undefined' || typeof window === 'undefined') {
    return () => {}
  }

  let hidden_at = 0

  const handleVisibility = () => {
    if (document.visibilityState === 'visible') {
      const hidden_for_ms = hidden_at ? Date.now() - hidden_at : 0
      hidden_at = 0
      on_resume?.({ hidden_for_ms, source: 'visibilitychange' })
    } else {
      hidden_at = Date.now()
      on_hide?.()
    }
  }

  const handlePageShow = (event) => {
    if (!event.persisted) return
    hidden_at = 0
    on_resume?.({ hidden_for_ms: 0, source: 'pageshow' })
  }

  document.addEventListener('visibilitychange', handleVisibility)
  window.addEventListener('pageshow', handlePageShow)

  return () => {
    document.removeEventListener('visibilitychange', handleVisibility)
    window.removeEventListener('pageshow', handlePageShow)
  }
}
