import axios from 'axios'
import { clear_user_runtime_caches } from '@/composables/useRuntimeCache'

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  timeout: 10000
})

request.interceptors.request.use((config) => {
  // 离线时立即失败，避免 axios 发出必然失败的请求、也避免页面误以为“正在发送”。
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return Promise.reject(new Error('网络已断开，请检查连接'))
  }
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

request.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const offline = typeof navigator !== 'undefined' && navigator.onLine === false
    const msg = err.response?.data?.message
      || (err.response ? err.message : offline ? '网络已断开，请检查连接' : '无法连接服务器，请稍后重试')
      || '请求失败'
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('currentUser')
      localStorage.removeItem('unread')
      clear_user_runtime_caches()
      window.location.href = '/#/login'
    }
    return Promise.reject(new Error(msg))
  }
)

export default request
