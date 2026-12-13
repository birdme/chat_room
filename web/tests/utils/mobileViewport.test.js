import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installMobileViewport } from '@/utils/mobileViewport'

const appHeight = () => document.documentElement.style.getPropertyValue('--app-height')
let originalRaf
let originalCancelRaf

describe('installMobileViewport', () => {
  beforeEach(() => {
    // 同步执行 rAF，避免断言前还要等一帧。
    originalRaf = window.requestAnimationFrame
    originalCancelRaf = window.cancelAnimationFrame
    window.requestAnimationFrame = (cb) => {
      cb()
      return 1
    }
    window.cancelAnimationFrame = vi.fn()
  })

  afterEach(() => {
    delete window.visualViewport
    window.requestAnimationFrame = originalRaf
    window.cancelAnimationFrame = originalCancelRaf
    vi.restoreAllMocks()
    document.documentElement.style.removeProperty('--app-height')
  })

  it('falls back to innerHeight and updates on resize/orientationchange', () => {
    Object.defineProperty(window, 'innerHeight', { value: 700, configurable: true, writable: true })
    const cleanup = installMobileViewport()

    expect(appHeight()).toBe('700px')

    window.innerHeight = 512.4
    window.dispatchEvent(new Event('resize'))
    expect(appHeight()).toBe('512px')

    window.innerHeight = 900
    window.dispatchEvent(new Event('orientationchange'))
    expect(appHeight()).toBe('900px')

    cleanup()
  })

  it('prefers visualViewport height when the soft keyboard shrinks it', () => {
    const vv = new EventTarget()
    vv.height = 360.6
    Object.defineProperty(window, 'visualViewport', { value: vv, configurable: true })

    const cleanup = installMobileViewport()
    expect(appHeight()).toBe('361px')

    // 地址栏收起：布局视口不变，仅 visualViewport 变高。
    vv.height = 844
    vv.dispatchEvent(new Event('resize'))
    expect(appHeight()).toBe('844px')

    // iOS 键盘滚动时也会触发 scroll，同样需要重算。
    vv.height = 420
    vv.dispatchEvent(new Event('scroll'))
    expect(appHeight()).toBe('420px')

    cleanup()
  })

  it('removes listeners and the CSS variable on cleanup', () => {
    const vv = new EventTarget()
    vv.height = 600
    Object.defineProperty(window, 'visualViewport', { value: vv, configurable: true })
    const removeWindow = vi.spyOn(window, 'removeEventListener')
    const removeViewport = vi.spyOn(vv, 'removeEventListener')

    const cleanup = installMobileViewport()
    cleanup()

    expect(window.document.documentElement.style.getPropertyValue('--app-height')).toBe('')
    expect(removeWindow).toHaveBeenCalledWith('resize', expect.any(Function))
    expect(removeWindow).toHaveBeenCalledWith('orientationchange', expect.any(Function))
    expect(removeViewport).toHaveBeenCalledWith('resize', expect.any(Function))
    expect(removeViewport).toHaveBeenCalledWith('scroll', expect.any(Function))

    // 清理后再触发事件，不应重新写回变量。
    vv.height = 300
    vv.dispatchEvent(new Event('resize'))
    window.dispatchEvent(new Event('resize'))
    expect(appHeight()).toBe('')
  })
})
