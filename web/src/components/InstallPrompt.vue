<template>
  <transition name="install-tip">
    <div
      v-if="visible"
      class="install-prompt"
      :class="variant"
      role="note"
      aria-live="polite"
    >
      <template v-if="is_ios">
        <span class="install-text">
          添加到主屏幕：点击 Safari 底部“分享”，选择“添加到主屏幕”
        </span>
        <button class="install-close" title="关闭安装提示" @click="dismiss">×</button>
      </template>
      <template v-else>
        <span class="install-text">把聊天室安装到桌面，打开更快、更省流量</span>
        <button class="install-action" @click="handle_install">安装到桌面</button>
        <button class="install-close" title="关闭安装提示" @click="dismiss">×</button>
      </template>
    </div>
  </transition>
</template>

<script setup>
import { useInstallPrompt } from '@/composables/useInstallPrompt'

defineProps({
  // login：登录页底部文字按钮；card：设置页卡片内的一行提示
  variant: { type: String, default: 'inline' }
})

const { visible, is_ios, prompt_install, dismiss } = useInstallPrompt()

async function handle_install() {
  await prompt_install()
}
</script>

<style scoped>
.install-prompt {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
  line-height: 1.6;
  color: #606266;
}

.install-text {
  flex: 1 1 auto;
  min-width: 0;
}

.install-action {
  flex: none;
  min-height: 32px;
  padding: 0 12px;
  border: 1px solid #409eff;
  border-radius: 999px;
  background: #fff;
  color: #409eff;
  font-size: 13px;
  cursor: pointer;
}

.install-close {
  flex: none;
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

/* 登录页底部：不抢焦点、不遮挡表单 */
.install-prompt.login {
  justify-content: center;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px dashed #dcdfe6;
  color: #909399;
}

.install-prompt.login .install-action {
  border-color: #c6e2ff;
  color: #409eff;
  background: #ecf5ff;
}

/* 设置页卡片内的提示行 */
.install-prompt.card {
  padding: 4px 0;
}

.install-tip-enter-active,
.install-tip-leave-active {
  transition: opacity 0.2s ease;
}

.install-tip-enter-from,
.install-tip-leave-to {
  opacity: 0;
}

@media (max-width: 768px) {
  .install-close {
    min-width: 44px;
    min-height: 44px;
  }
}
</style>
