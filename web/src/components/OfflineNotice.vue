<template>
  <transition name="offline-notice">
    <div
      v-if="networkState.notice_visible"
      class="offline-notice"
      :class="{ recovered: networkState.online }"
      role="status"
      aria-live="polite"
    >
      <span class="offline-dot"></span>
      <span v-if="networkState.online">网络已恢复</span>
      <span v-else>当前处于离线状态，消息将无法发送</span>
    </div>
  </transition>
</template>

<script setup>
import { useNetworkStatus } from '@/composables/useNetworkStatus'

const networkState = useNetworkStatus()
</script>

<style scoped>
.offline-notice {
  position: fixed;
  top: calc(8px + env(safe-area-inset-top, 0px));
  left: 50%;
  transform: translateX(-50%);
  z-index: 3100;
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: calc(100vw - 24px);
  padding: 8px 14px;
  border-radius: 999px;
  background: rgba(48, 49, 51, 0.94);
  color: #fff;
  font-size: 13px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.2);
  pointer-events: none;
}

.offline-notice.recovered {
  background: rgba(103, 194, 58, 0.95);
}

.offline-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #e6a23c;
  flex: none;
}

.offline-notice.recovered .offline-dot {
  background: #fff;
}

.offline-notice-enter-active,
.offline-notice-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.offline-notice-enter-from,
.offline-notice-leave-to {
  opacity: 0;
  transform: translate(-50%, -8px);
}
</style>
