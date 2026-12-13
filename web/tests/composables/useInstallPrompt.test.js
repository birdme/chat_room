import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  __resetInstallPromptState,
  __setInstallPromptState,
  is_ios_safari,
  useInstallPrompt,
} from '@/composables/useInstallPrompt'

function install_event(outcome = 'accepted') {
  return {
    preventDefault: vi.fn(),
    prompt: vi.fn(),
    userChoice: Promise.resolve({ outcome }),
  }
}

describe('is_ios_safari', () => {
  it('detects iPhone/iPad Safari', () => {
    expect(
      is_ios_safari(
        'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15',
        'iPhone',
        5
      )
    ).toBe(true)
    // iPadOS 13+ 默认伪装成 Macintosh
    expect(
      is_ios_safari(
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) AppleWebKit/605.1.15',
        'MacIntel',
        5
      )
    ).toBe(true)
  })

  it('rejects iOS third-party browsers and desktop browsers', () => {
    expect(
      is_ios_safari(
        'Mozilla/5.0 (iPhone) CriOS/120.0 Mobile',
        'iPhone',
        5
      )
    ).toBe(false)
    expect(
      is_ios_safari('Mozilla/5.0 (Windows NT 10.0)', 'Win32', 0)
    ).toBe(false)
  })
})

describe('useInstallPrompt', () => {
  beforeEach(() => {
    __resetInstallPromptState()
    vi.useRealTimers()
  })

  it('captures beforeinstallprompt, prevents default and exposes can_install', async () => {
    const { can_install, visible, prompt_install } = useInstallPrompt()
    const event = install_event()

    window.dispatchEvent(
      Object.assign(new Event('beforeinstallprompt'), event)
    )

    expect(event.preventDefault).toHaveBeenCalled()
    expect(can_install.value).toBe(true)
    expect(visible.value).toBe(true)

    await expect(prompt_install()).resolves.toBe(true)
    expect(event.prompt).toHaveBeenCalledTimes(1)
    expect(can_install.value).toBe(false)
  })

  it('hides the prompt for 7 days after dismiss', () => {
    vi.useFakeTimers()
    const { visible, dismiss, can_install } = useInstallPrompt()
    __setInstallPromptState({ can_install: true })

    expect(visible.value).toBe(true)
    dismiss()
    expect(visible.value).toBe(false)

    const stored = Number(localStorage.getItem('pwa_install_dismissed_until'))
    expect(stored).toBeGreaterThan(Date.now() + 6 * 24 * 60 * 60 * 1000)

    vi.advanceTimersByTime(7 * 24 * 60 * 60 * 1000 + 1000)
    expect(visible.value).toBe(true)
    expect(can_install.value).toBe(true)
    vi.useRealTimers()
  })

  it('dismisses for 7 days when the user rejects the system dialog', async () => {
    const { visible, prompt_install } = useInstallPrompt()
    window.dispatchEvent(
      Object.assign(new Event('beforeinstallprompt'), install_event('dismissed'))
    )

    await prompt_install()

    expect(visible.value).toBe(false)
    expect(localStorage.getItem('pwa_install_dismissed_until')).toBeTruthy()
  })

  it('never shows an install button in standalone mode', () => {
    const { visible } = useInstallPrompt()
    __setInstallPromptState({ can_install: true, is_standalone: true, installed: true })

    expect(visible.value).toBe(false)
  })

  it('hides the prompt after appinstalled', () => {
    const { visible } = useInstallPrompt()
    __setInstallPromptState({ can_install: true, installed: false, is_standalone: false })
    expect(visible.value).toBe(true)

    window.dispatchEvent(new Event('appinstalled'))

    expect(visible.value).toBe(false)
  })
})
