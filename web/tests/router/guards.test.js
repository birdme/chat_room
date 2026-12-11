import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/layouts/MainLayout.vue', () => ({
  default: { name: 'MainLayoutStub', template: '<router-view />' },
}))
vi.mock('@/views/Login.vue', () => ({
  default: { name: 'LoginStub', template: '<div>login</div>' },
}))
vi.mock('@/views/Register.vue', () => ({
  default: { name: 'RegisterStub', template: '<div>register</div>' },
}))
vi.mock('@/views/Welcome.vue', () => ({
  default: { name: 'WelcomeStub', template: '<div>welcome</div>' },
}))
vi.mock('@/views/Channels.vue', () => ({
  default: { name: 'ChannelsStub', template: '<div>channels</div>' },
}))
vi.mock('@/views/ChatRoom.vue', () => ({
  default: { name: 'ChatRoomStub', template: '<div>chat</div>' },
}))
vi.mock('@/views/PrivateChat.vue', () => ({
  default: { name: 'PrivateChatStub', template: '<div>private</div>' },
}))
vi.mock('@/views/Settings.vue', () => ({
  default: { name: 'SettingsStub', template: '<div>settings</div>' },
}))

import router from '@/router'
import { useUserStore } from '@/stores/user'

describe('router guards', () => {
  beforeEach(async () => {
    setActivePinia(createPinia())
    localStorage.clear()
    await router.replace('/login')
  })

  it('redirects guests from protected pages to login with a redirect query', async () => {
    await router.push('/channels')

    expect(router.currentRoute.value.name).toBe('Login')
    expect(router.currentRoute.value.query.redirect).toBe('/channels')
  })

  it('allows logged-in users into protected pages', async () => {
    localStorage.setItem('token', 'jwt-token')
    setActivePinia(createPinia())
    const store = useUserStore()
    expect(store.is_logged_in).toBe(true)

    await router.push('/channels')

    expect(router.currentRoute.value.name).toBe('Channels')
  })

  it('redirects logged-in users away from guest pages', async () => {
    localStorage.setItem('token', 'jwt-token')
    setActivePinia(createPinia())
    useUserStore()

    await router.push('/register')

    expect(router.currentRoute.value.path).toBe('/')
    expect(router.currentRoute.value.name).toBe('Welcome')
  })

  it('redirects unknown paths to the channel list', async () => {
    localStorage.setItem('token', 'jwt-token')
    setActivePinia(createPinia())
    useUserStore()

    await router.push('/does-not-exist')

    expect(router.currentRoute.value.name).toBe('Channels')
  })
})
