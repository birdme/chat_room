import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/components/AppLayout.vue', () => ({
  default: { name: 'AppLayoutStub', template: '<div class="app-layout-stub">layout</div>' },
}))

import MainLayout from '@/layouts/MainLayout.vue'

describe('MainLayout', () => {
  it('renders the application shell', () => {
    const wrapper = mount(MainLayout)

    expect(wrapper.find('.app-layout-stub').exists()).toBe(true)
    expect(wrapper.text()).toBe('layout')
    wrapper.unmount()
  })
})
