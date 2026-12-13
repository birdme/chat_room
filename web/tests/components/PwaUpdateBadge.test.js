import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const ElMessageBox = vi.hoisted(() => ({ confirm: vi.fn() }))
const applyServiceWorkerUpdate = vi.hoisted(() => vi.fn())

vi.mock('element-plus', () => ({ ElMessageBox }))
vi.mock('@/pwa/registerServiceWorker', () => ({ applyServiceWorkerUpdate }))

import PwaUpdateBadge from '@/components/PwaUpdateBadge.vue'
import { pwaState } from '@/pwa/pwaState'
import { chatDraftState, setChatDraft, clearChatDraft } from '@/utils/chatDraft'

describe('PwaUpdateBadge', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    pwaState.need_refresh = false
    pwaState.update_postponed = false
    clearChatDraft()
    applyServiceWorkerUpdate.mockResolvedValue(true)
    ElMessageBox.confirm.mockResolvedValue()
  })

  it('hides after choosing later but keeps the pending update state', async () => {
    pwaState.need_refresh = true
    const wrapper = mount(PwaUpdateBadge)

    await wrapper.find('.pwa-update-close').trigger('click')
    expect(wrapper.find('.pwa-update-badge').exists()).toBe(false)
    expect(pwaState.need_refresh).toBe(true)
    expect(pwaState.update_postponed).toBe(true)
    wrapper.unmount()
  })

  it('updates directly when there is no unsent draft', async () => {
    pwaState.need_refresh = true
    const wrapper = mount(PwaUpdateBadge)

    await wrapper.find('.pwa-update-btn').trigger('click')
    await flushPromises()

    expect(ElMessageBox.confirm).not.toHaveBeenCalled()
    expect(applyServiceWorkerUpdate).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('confirms before discarding an unsent draft', async () => {
    pwaState.need_refresh = true
    setChatDraft('还没发出去', 'room:1')
    const wrapper = mount(PwaUpdateBadge)

    await wrapper.find('.pwa-update-btn').trigger('click')
    await flushPromises()

    expect(ElMessageBox.confirm).toHaveBeenCalledWith(
      expect.stringContaining('未发送'),
      '未发送的消息',
      expect.any(Object)
    )
    expect(applyServiceWorkerUpdate).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('keeps the app open when the draft confirmation is cancelled', async () => {
    pwaState.need_refresh = true
    setChatDraft('还没发出去', 'room:1')
    ElMessageBox.confirm.mockRejectedValue('cancel')
    const wrapper = mount(PwaUpdateBadge)

    await wrapper.find('.pwa-update-btn').trigger('click')
    await flushPromises()

    expect(applyServiceWorkerUpdate).not.toHaveBeenCalled()
    expect(pwaState.need_refresh).toBe(true)
    expect(chatDraftState.has_draft).toBe(true)
    wrapper.unmount()
  })
})
