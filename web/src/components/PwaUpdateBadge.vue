<template>
  <transition name="pwa-badge">
    <div
      v-if="pwaState.need_refresh && !pwaState.update_postponed"
      class="pwa-update-badge"
      role="status"
    >
      <span class="pwa-update-text">有新版本</span>
      <button class="pwa-update-btn" :disabled="updating" @click="handleUpdate">
        {{ updating ? '更新中…' : '立即更新' }}
      </button>
      <button class="pwa-update-close" title="稍后再说" @click="postponePwaUpdate">×</button>
    </div>
  </transition>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import { pwaState, postponePwaUpdate } from '@/pwa/pwaState'
import { chatDraftState } from '@/utils/chatDraft'
import { applyServiceWorkerUpdate } from '@/pwa/registerServiceWorker'

const updating = ref(false)

async function handleUpdate() {
  if (chatDraftState.has_draft) {
    try {
      await ElMessageBox.confirm(
        '更新会刷新页面，当前未发送的输入将丢失。是否继续？',
        '未发送的消息',
        {
          confirmButtonText: '仍然更新',
          cancelButtonText: '取消',
          type: 'warning',
        }
      )
    } catch {
      return
    }
  }
  updating.value = true
  try {
    await applyServiceWorkerUpdate()
  } finally {
    updating.value = false
  }
}
</script>

<style scoped>
.pwa-update-badge {
  position: fixed;
  left: 50%;
  bottom: calc(16px + env(safe-area-inset-bottom, 0px));
  transform: translateX(-50%);
  z-index: 3000;
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: calc(100vw - 24px);
  padding: 8px 10px 8px 14px;
  border-radius: 999px;
  background: rgba(48, 49, 51, 0.94);
  color: #fff;
  font-size: 13px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
}

.pwa-update-text {
  white-space: nowrap;
}

.pwa-update-btn {
  min-height: 32px;
  padding: 0 12px;
  border: 0;
  border-radius: 999px;
  background: #409eff;
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}

.pwa-update-close {
  width: 28px;
  height: 28px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: #c0c4cc;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
}

.pwa-badge-enter-active,
.pwa-badge-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.pwa-badge-enter-from,
.pwa-badge-leave-to {
  opacity: 0;
  transform: translate(-50%, 12px);
}
</style>
