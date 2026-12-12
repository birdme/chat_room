import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

vi.mock('element-plus', async () => {
  const { ElConfigProviderStub } = await import('../helpers/elementStubs')
  return { ElConfigProvider: ElConfigProviderStub }
})
vi.mock('element-plus/es/locale/lang/zh-cn', () => ({ default: { name: 'zh-cn' } }))

import App from '@/App.vue'

describe('App', () => {
  it('wraps routed views in the Element Plus config provider', () => {
    const wrapper = mount(App, {
      global: {
        stubs: {
          'router-view': { template: '<div class="routed-view">view</div>' },
        },
      },
    })

    expect(wrapper.find('.el-config-provider-stub').exists()).toBe(true)
    expect(wrapper.find('.routed-view').text()).toBe('view')
    wrapper.unmount()
  })
})
