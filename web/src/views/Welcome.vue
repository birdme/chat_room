<template>
  <div class="welcome-page">
    <div class="welcome-content">
      <div class="welcome-icon">💬</div>
      <h2>欢迎使用内网聊天室</h2>
      <p>选择左侧的用户发起私聊，或加入聊天室开始群聊</p>
    </div>
  </div>
</template>

<script setup>
</script>

<style scoped>
.welcome-page {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  width: 100%;
  background-color: #f5f7fa;
}
.welcome-content {
  text-align: center;
  color: #909399;
}
.welcome-icon {
  font-size: 64px;
  margin-bottom: 20px;
}
.welcome-content h2 {
  font-size: 24px;
  color: #303133;
  margin-bottom: 12px;
}
.welcome-content p {
  font-size: 14px;
}
</style>
