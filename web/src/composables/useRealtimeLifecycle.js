import { onMounted, onUnmounted, watch } from 'vue'
import { useNetworkStatus } from '@/composables/useNetworkStatus'
import { bindPageLifecycle } from '@/utils/pageLifecycle'
import { realtimeConfig } from '@/utils/realtimeConfig'

/**
 * 统一处理“回到前台”和“网络恢复/断开”。
 * 页面只关心同步动作，不再各自散落 visibilitychange/online/offline 监听。
 */
export function useRealtimeLifecycle({ on_resume, on_online, on_offline, on_hide } = {}) {
  const networkState = useNetworkStatus()
  let cleanup = () => {}

  onMounted(() => {
    cleanup = bindPageLifecycle({
      on_resume: (event) => {
        // bfcache 恢复没有可信的隐藏时长，同样按“长时间后台”处理。
        const stale = event.source === 'pageshow'
          || event.hidden_for_ms > realtimeConfig.staleAfterHiddenMs
        on_resume?.({ ...event, stale })
      },
      on_hide,
    })
  })

  onUnmounted(() => {
    cleanup()
  })

  watch(
    () => networkState.online,
    (online) => {
      if (online) on_online?.()
      else on_offline?.()
    }
  )

  return networkState
}
