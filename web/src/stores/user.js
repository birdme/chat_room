import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api/auth'
import { clear_user_runtime_caches } from '@/composables/useRuntimeCache'

export const useUserStore = defineStore('user', () => {
  const token = ref(localStorage.getItem('token') || '')
  const current_user = ref(JSON.parse(localStorage.getItem('currentUser') || 'null'))

  const is_logged_in = computed(() => !!token.value)

  async function login(email, password) {
    const res = await authApi.login({ email, password })
    const data = res
    token.value = data.access_token
    current_user.value = data.user
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('currentUser', JSON.stringify(data.user))
    return true
  }

  async function register(params) {
    const res = await authApi.register(params)
    const data = res
    token.value = data.access_token
    current_user.value = data.user
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('currentUser', JSON.stringify(data.user))
    return true
  }

  async function logout() {
    // 调用后端接口使会话失效
    try {
      await authApi.logout()
    } catch {
      // 即使接口失败也继续本地登出
    }
    token.value = ''
    current_user.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('currentUser')
    // 消息相关的运行时缓存随账号一起清掉，公共预缓存保留。
    await clear_user_runtime_caches()
  }

  return { token, current_user, is_logged_in, login, register, logout }
})
