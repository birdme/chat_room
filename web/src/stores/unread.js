import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useUnreadStore = defineStore('unread', () => {
  // key: 'room_123' 或 'private_456'
  const unread = ref(JSON.parse(localStorage.getItem('unread') || '{}'))

  const total_unread = computed(() =>
    Object.values(unread.value).reduce((a, b) => a + b, 0)
  )

  function get_unread(key) {
    return unread.value[key] || 0
  }

  function increment(key, count = 1) {
    unread.value = { ...unread.value, [key]: (unread.value[key] || 0) + count }
    persist()
  }

  function clear(key) {
    if (unread.value[key]) {
      unread.value = { ...unread.value, [key]: 0 }
      persist()
    }
  }

  function persist() {
    localStorage.setItem('unread', JSON.stringify(unread.value))
  }

  return { unread, total_unread, get_unread, increment, clear }
})
