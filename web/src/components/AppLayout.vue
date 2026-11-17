<template>
  <el-container class="app-layout">
    <el-aside :width="collapsed ? '64px' : '240px'" class="app-sidebar">
      <div class="sidebar-header">
        <h2 v-if="!collapsed" class="logo-text">聊天室</h2>
        <span v-else class="logo-mini">聊</span>
        <el-button
          :icon="collapsed ? Expand : Fold"
          size="small"
          class="toggle-btn"
          @click="collapsed = !collapsed"
        />
      </div>
      <el-menu
        :collapse="collapsed"
        :router="true"
        :default-active="route.path"
        class="sidebar-menu"
      >
        <el-menu-item index="/channels">
          <el-icon><ChatDotSquare /></el-icon>
          <template #title>频道列表</template>
        </el-menu-item>
        <el-menu-item index="/friends">
          <el-icon><User /></el-icon>
          <template #title>好友列表</template>
        </el-menu-item>
        <el-menu-item index="/settings">
          <el-icon><Setting /></el-icon>
          <template #title>系统设置</template>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container class="app-main">
      <router-view />
    </el-container>
  </el-container>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { Expand, Fold, ChatDotSquare, User, Setting } from '@element-plus/icons-vue'

const route = useRoute()
const collapsed = ref(false)
</script>

<style scoped>
.app-layout {
  height: 100vh;
}
.app-sidebar {
  background-color: #304156;
  transition: width 0.3s;
  overflow: hidden;
}
.sidebar-header {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 0 12px;
  border-bottom: 1px solid rgba(255,255,255,0.1);
}
.logo-text {
  color: #fff;
  font-size: 18px;
  white-space: nowrap;
}
.logo-mini {
  color: #fff;
  font-size: 20px;
  font-weight: bold;
}
.toggle-btn {
  background: transparent;
  border: none;
  color: #fff;
  font-size: 16px;
}
.sidebar-menu {
  border-right: none;
}
.app-main {
  background-color: #f5f5f5;
  overflow: auto;
}
</style>
