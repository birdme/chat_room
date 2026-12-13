import { onMounted, onUnmounted, ref } from 'vue'

/**
 * 响应式移动端判定，断点与 AppLayout / 全局样式保持一致（768px）。
 */
export function useIsMobile(breakpoint = 768) {
  const is_mobile = ref(
    typeof window !== 'undefined' ? window.innerWidth <= breakpoint : false
  )

  const update = () => {
    is_mobile.value = window.innerWidth <= breakpoint
  }

  onMounted(() => window.addEventListener('resize', update))
  onUnmounted(() => window.removeEventListener('resize', update))

  return is_mobile
}
