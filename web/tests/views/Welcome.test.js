import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import Welcome from '@/views/Welcome.vue'

describe('Welcome', () => {
  it('renders the onboarding copy', () => {
    const wrapper = mount(Welcome)

    expect(wrapper.text()).toContain('欢迎使用内网聊天室')
    expect(wrapper.text()).toContain('发起私聊')
    expect(wrapper.text()).toContain('加入聊天室开始群聊')
    wrapper.unmount()
  })
})
