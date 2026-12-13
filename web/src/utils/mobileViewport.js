/**
 * 移动端键盘适配：
 * iOS / Android 软键盘弹出时，布局视口（100dvh）不一定收缩，
 * 而是仅收缩 visualViewport。这里把真实可视高度写入 --app-height，
 * 布局高度使用 var(--app-height, 100dvh)，保证输入框不被键盘遮住。
 */
export function installMobileViewport() {
  if (typeof window === 'undefined') return () => {}

  const root = document.documentElement
  let raf = 0

  const update = () => {
    cancelAnimationFrame(raf)
    raf = requestAnimationFrame(() => {
      const vv = window.visualViewport
      const height = vv ? vv.height : window.innerHeight
      root.style.setProperty('--app-height', `${Math.round(height)}px`)
    })
  }

  update()
  window.addEventListener('resize', update)
  window.addEventListener('orientationchange', update)
  window.visualViewport?.addEventListener('resize', update)
  window.visualViewport?.addEventListener('scroll', update)

  return () => {
    cancelAnimationFrame(raf)
    window.removeEventListener('resize', update)
    window.removeEventListener('orientationchange', update)
    window.visualViewport?.removeEventListener('resize', update)
    window.visualViewport?.removeEventListener('scroll', update)
    root.style.removeProperty('--app-height')
  }
}
