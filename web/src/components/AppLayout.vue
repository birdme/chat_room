<template>
  <el-container class="app-layout" :data-standalone="is_standalone ? 'true' : 'false'">
    <div v-if="!sidebarHidden && isMobile" class="sidebar-backdrop show" @click="toggleSidebar"></div>
    <el-aside :width="'240px'" class="app-sidebar" :class="{ hidden: sidebarHidden }">
      <el-button
        type="text"
        size="small"
        class="sidebar-toggle"
        @click="toggleSidebar"
        circle
      >
        ☰
      </el-button>
      <div class="sidebar-header">
        <div class="user-avatar" :style="{ background: avatarColor(userStore.current_user?.id || 0) }">
          {{ (userStore.current_user?.nickname || userStore.current_user?.username || '?')[0] }}
        </div>
        <div class="user-detail">
          <span class="user-name">{{ userStore.current_user?.nickname || userStore.current_user?.username || '未登录' }}</span>
          <span class="user-status online">● 在线</span>
        </div>
        <div class="user-actions">
          <el-button
            type="text"
            size="small"
            :icon="Setting"
            @click="router.push('/settings')"
            title="系统设置"
            class="header-btn"
          />
          <el-button
            type="text"
            size="small"
            @click="handleLogout"
            title="退出登录"
            class="header-btn"
            style="color: #f56c6c"
          >
            🚪
          </el-button>
        </div>
      </div>

      <!-- 侧边栏 Tab 切换：用户列表 / 聊天室 -->
      <div class="sidebar-tabs">
        <button
          class="sidebar-tab"
          :class="{ active: activePanel === 'users' }"
          @click="activePanel = 'users'"
        >
          用户列表
          <span
            v-if="activePanel === 'rooms' && hidden_private_unread"
            class="tab-corner-badge"
          >
            {{ hidden_private_unread }}
          </span>
        </button>
        <button
          class="sidebar-tab"
          :class="{ active: activePanel === 'rooms' }"
          @click="activePanel = 'rooms'"
        >
          聊天室
          <span
            v-if="activePanel === 'users' && hidden_room_unread"
            class="tab-corner-badge"
          >
            {{ hidden_room_unread }}
          </span>
        </button>
      </div>

      <!-- 用户列表面板 -->
      <div v-if="activePanel === 'users'" class="sidebar-panel">
        <div class="panel-header">
          <span>在线会话</span>
          <el-select v-model="user_display_mode" size="small" class="user-display-select">
            <el-option label="昵称" value="nickname" />
            <el-option label="邮箱" value="username" />
          </el-select>
          <span class="panel-count">
            {{ online_users.length }}
            <el-badge
              v-if="room_invites.length"
              :value="room_invites.length"
              class="invite-badge"
            >
              <el-button size="small" @click="showInviteDialog = true">邀请</el-button>
            </el-badge>
          </span>
        </div>
        <div class="user-list">
          <div
            v-for="item in online_users"
            :key="item.user_id"
            class="user-item"
            :class="{ active: route.path === `/private/${item.user_id}` }"
            @click="enterUserChat(item)"
          >
            <div class="user-avatar" :style="{ background: avatarColor(item.user_id) }">
              {{ (display_name(item) || '?')[0] }}
            </div>
            <div class="user-detail">
              <span class="user-status" :class="item.is_online ? 'online' : 'offline'">
                ●
              </span>
              <el-badge :value="unreadStore.get_unread('private_' + item.user_id)" :hidden="!unreadStore.get_unread('private_' + item.user_id)">
                <span class="user-name">{{ display_name(item) }}</span>
              </el-badge>
              <button
                class="user-terminal terminal-toggle"
                type="button"
                title="展开/折叠终端详情"
                @click.stop="toggleUserTerminals(item)"
              >
                {{ item.terminal_count }} 个终端
                <i
                  class="terminal-arrow"
                  :class="{ expanded: expanded_user_ids.has(item.user_id) }"
                >▾</i>
              </button>
            </div>
            <div v-if="expanded_user_ids.has(item.user_id)" class="terminal-list">
              <div v-if="user_terminals[item.user_id]?.loading" class="terminal-item">
                终端加载中...
              </div>
              <template v-else-if="user_terminals[item.user_id]?.items?.length">
                <div
                  v-for="terminal in user_terminals[item.user_id].items"
                  :key="terminal.session_id || `${terminal.terminal_type}-${terminal.ip}-${terminal.connected_at}`"
                  class="terminal-item"
                >
                  [{{ terminal.terminal_type }} {{ terminal.ip }}]
                </div>
              </template>
              <div v-else class="terminal-item">
                暂无活跃终端
              </div>
            </div>
          </div>
          <div v-if="!online_users.length" class="empty-hint">
            暂无在线用户
          </div>
        </div>
      </div>

      <!-- 聊天室列表面板 -->
      <div v-if="activePanel === 'rooms'" class="sidebar-panel">
        <div class="panel-header">
          <span>聊天室</span>
          <el-button
            type="primary"
            size="small"
            :icon="Plus"
            circle
            @click="showCreateRoom = true"
          />
        </div>
        <div class="room-list">
          <div
            v-for="room in channels"
            :key="room.id"
            class="room-item"
            :class="{ active: route.path === `/chat/${room.id}` }"
            @click="enterRoom(room)"
          >
            <el-badge :value="unreadStore.get_unread('room_' + room.id)" :hidden="!unreadStore.get_unread('room_' + room.id)">
              <span class="room-icon">💬</span>
            </el-badge>
            <div class="room-detail">
              <span class="room-name">{{ room.name }}</span>
              <span class="room-members">{{ room.member_count }}成员 / {{ room.online_count }}在线</span>
            </div>
            <el-button
              v-if="room.owner_id === userStore.current_user?.id"
              type="danger"
              size="small"
              circle
              class="room-delete-btn"
              @click.stop="handleDeleteRoom(room)"
            >
              🗑
            </el-button>
          </div>
          <div v-if="!channels.length" class="empty-hint">暂无聊天室</div>
        </div>
      </div>
    </el-aside>

    <el-container class="app-main">
      <button
        v-if="sidebarHidden && !(isMobile && is_chat_route)"
        class="sidebar-open-btn"
        @click="toggleSidebar"
        title="显示菜单"
      >
        ☰
      </button>
      <router-view />
    </el-container>

    <!-- 创建聊天室弹窗 -->
    <el-dialog v-model="showCreateRoom" title="创建聊天室" width="400px">
      <el-form :model="create_form" label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="create_form.name" placeholder="请输入聊天室名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="create_form.description" type="textarea" :rows="3" placeholder="选填" />
        </el-form-item>
        <el-form-item label="可见性">
          <el-radio-group v-model="create_form.type">
            <el-radio value="group">公开</el-radio>
            <el-radio value="private">不公开</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateRoom = false">取消</el-button>
        <el-button type="primary" @click="handleCreateRoom">确定</el-button>
      </template>
    </el-dialog>

    <!-- 聊天室邀请列表 -->
    <el-dialog v-model="showInviteDialog" title="聊天室邀请" width="400px">
      <div v-for="invite in room_invites" :key="invite.id" class="invite-item">
        <span>{{ invite.inviter_name }} 邀请你加入 {{ invite.room_name }}</span>
        <div class="invite-actions">
          <el-button size="small" type="primary" @click="handleAcceptInvite(invite)">同意</el-button>
          <el-button size="small" @click="handleRejectInvite(invite)">拒绝</el-button>
        </div>
      </div>
      <div v-if="!room_invites.length" class="empty-hint">暂无聊天室邀请</div>
    </el-dialog>
  </el-container>
</template>

<script setup>
// 使用 Set 保证 Vue 3 响应式追踪 expanded_user_ids 的替换更新
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Setting } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { channelApi } from '@/api/channel'
import request from '@/api/request'
import { useUnreadStore } from '@/stores/unread'
import { useGlobalNotifications } from '@/composables/useGlobalNotifications'
import { useNetworkStatus } from '@/composables/useNetworkStatus'
import { useInstallPrompt } from '@/composables/useInstallPrompt'


const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const unreadStore = useUnreadStore()
const networkState = useNetworkStatus()
// PWA-07 可据此决定是否显示仅调试用的“返回浏览器”提示；
// 常规 standalone 渲染不额外占用可见空间。
const { is_standalone } = useInstallPrompt()

useGlobalNotifications()

const hidden_private_unread = computed(() =>
  Object.entries(unreadStore.unread)
    .filter(([key]) => key.startsWith('private_'))
    .reduce((total, [, count]) => total + count, 0)
)

const hidden_room_unread = computed(() =>
  Object.entries(unreadStore.unread)
    .filter(([key]) => key.startsWith('room_'))
    .reduce((total, [, count]) => total + count, 0)
)

const activePanel = ref('users')
const user_display_mode = ref(localStorage.getItem('user_display_mode') || 'nickname')
const sidebarHidden = ref(window.innerWidth <= 768)
const isMobile = ref(window.innerWidth <= 768)
const is_chat_route = computed(
  () => route.path.startsWith('/chat/') || route.path.startsWith('/private/')
)
const online_users = ref([])
const user_terminals = ref({})
const expanded_user_ids = ref(new Set())
const channels = ref([])
const showCreateRoom = ref(false)
const showInviteDialog = ref(false)
const room_invites = ref([])
const create_form = ref({ name: '', description: '', type: 'group' })

const avatar_colors = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399', '#9254de', '#36a3f7']

const avatarColor = (id) => {
  return avatar_colors[id % avatar_colors.length]
}

const display_name = (user) => {
  if (user_display_mode.value === 'username') return user.username
  return user.nickname || user.username
}

watch(user_display_mode, (mode) => {
  localStorage.setItem('user_display_mode', mode)
})

const fetchChannels = async () => {
  try {
    const res = await channelApi.list()
    channels.value = res || []
  } catch (err) {
    // ignore
  }
}

const fetchRoomInvites = async () => {
  try {
    const res = await channelApi.listInvites()
    room_invites.value = res || []
  } catch {
    room_invites.value = []
  }
}

const handleAcceptInvite = async (invite) => {
  try {
    await channelApi.acceptInvite(invite.id)
    ElMessage.success('已加入聊天室')
    await fetchRoomInvites()
    await fetchChannels()
  } catch (err) {
    ElMessage.error(err.message || '加入失败')
  }
}

const handleRejectInvite = async (invite) => {
  try {
    await channelApi.rejectInvite(invite.id)
    ElMessage.success('已拒绝邀请')
    await fetchRoomInvites()
  } catch (err) {
    ElMessage.error(err.message || '操作失败')
  }
}

const fetchOnlineUsers = async () => {
  try {
    const res = await request.get('/sessions/active')
    online_users.value = res || []
  } catch {
    online_users.value = []
  }
}

const enterUserChat = (user) => {
  router.push(`/private/${user.user_id}`)
  closeSidebarOnMobile()
}

const enterRoom = (room) => {
  router.push(`/chat/${room.id}`)
  closeSidebarOnMobile()
}

const toggleUserTerminals = async (user) => {
  if (!expanded_user_ids.value.has(user.user_id)) {
    const next_ids = new Set(expanded_user_ids.value)
    next_ids.add(user.user_id)
    expanded_user_ids.value = next_ids

    if (!user_terminals.value[user.user_id]) {
      user_terminals.value = {
        ...user_terminals.value,
        [user.user_id]: { loading: true, items: [] },
      }
      try {
        const res = await request.get(`/sessions/active/${user.user_id}/terminals`)
        user_terminals.value = {
          ...user_terminals.value,
          [user.user_id]: { loading: false, items: res || [] },
        }
      } catch {
        user_terminals.value = {
          ...user_terminals.value,
          [user.user_id]: { loading: false, items: [] },
        }
      }
    }
  } else {
    const next_ids = new Set(expanded_user_ids.value)
    next_ids.delete(user.user_id)
    expanded_user_ids.value = next_ids
  }
}

const handleCreateRoom = async () => {
  if (!create_form.value.name.trim()) {
    ElMessage.warning('请输入聊天室名称')
    return
  }
  try {
    const room = await channelApi.create(create_form.value)
    ElMessage.success('创建成功')
    showCreateRoom.value = false
    create_form.value = { name: '', description: '', type: 'group' }
    await fetchChannels()
    if (room?.id) router.push(`/chat/${room.id}`)
  } catch (err) {
    ElMessage.error(err.message || '创建失败')
  }
}

const handleDeleteRoom = async (room) => {
  try {
    await ElMessageBox.confirm(`确定删除聊天室"${room.name}"？`, '提示', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await channelApi.delete(room.id)
    ElMessage.success('删除成功')
    if (route.path === `/chat/${room.id}`) router.push('/')
    await fetchChannels()
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error(err.message || '删除失败')
    }
  }
}

const handleLogout = async () => {
  try {
    await ElMessageBox.confirm('确定退出登录？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await userStore.logout()
    unreadStore.reset()
    ElMessage.success('已退出')
    router.push('/login')
  } catch {
    // cancelled
  }
}

const toggleSidebar = () => {
  sidebarHidden.value = !sidebarHidden.value
}

const closeSidebarOnMobile = () => {
  if (isMobile.value) sidebarHidden.value = true
}

let timer = null
onMounted(() => {
  // update browser title with unread count
  watch(() => unreadStore.total_unread, (v) => {
    document.title = v ? `(${v}) Chat Room` : 'Chat Room'
  }, { immediate: true })
  fetchChannels()
  fetchOnlineUsers()
  fetchRoomInvites()
  // 每 15 秒刷新在线用户
  timer = setInterval(fetchOnlineUsers, 15000)
  // 初始根据路由状态选择 Tab
  if (route.path.startsWith('/chat')) {
    activePanel.value = 'rooms'
  }
})

const handleResize = () => {
  const mobile = window.innerWidth <= 768
  isMobile.value = mobile
  if (mobile) {
    sidebarHidden.value = true
  } else {
    sidebarHidden.value = false
  }
}

// 恢复网络后自动刷新侧边栏数据，不要求用户手动刷新页面。
watch(
  () => networkState.online,
  (online) => {
    if (!online) return
    fetchChannels()
    fetchOnlineUsers()
    fetchRoomInvites()
  }
)

// 监听窗口尺寸变化检测移动端
window.addEventListener('resize', handleResize)

onUnmounted(() => {
  if (timer) clearInterval(timer)
  window.removeEventListener('resize', handleResize)
})

// 监听路由变化，自动切换 Tab
watch(
  () => route.path,
  (path) => {
    if (path.startsWith('/chat/')) {
      activePanel.value = 'rooms'
    } else if (path.startsWith('/private/')) {
      activePanel.value = 'users'
    }
    closeSidebarOnMobile()
  }
)
</script>

<style scoped>
.app-layout {
  height: 100vh;
  height: var(--app-height, 100dvh);
}
.app-sidebar {
  background-color: #f5f5f5;
  border-right: 1px solid #e4e7ed;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  position: relative;
  transition: transform 0.3s ease;
}
.app-sidebar.hidden {
  transform: translateX(-100%);
  position: fixed;
  left: 0;
  top: 0;
  height: 100vh;
  height: var(--app-height, 100dvh);
  z-index: 1000;
  box-shadow: 2px 0 8px rgba(0,0,0,0.2);
}
.sidebar-toggle {
  position: absolute;
  top: 10px;
  right: -12px;
  z-index: 2;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 50%;
  cursor: pointer;
  padding: 4px 6px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}
.sidebar-backdrop {
  display: none;
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0,0,0,0.3);
  z-index: 999;
}
.sidebar-open-btn {
  display: none;
  position: fixed;
  top: 16px;
  left: 16px;
  z-index: 1001;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #409eff;
  color: white;
  border: none;
  font-size: 20px;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0,0,0,0.3);
}
.sidebar-open-btn {
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 移动端适配 */
@media (max-width: 768px) {
  .app-sidebar {
    position: fixed;
    left: 0;
    top: 0;
    width: min(82vw, 320px) !important;
    height: 100vh;
    height: var(--app-height, 100dvh);
    z-index: 1000;
    transform: translateX(0);
    padding-top: env(safe-area-inset-top);
    padding-bottom: env(safe-area-inset-bottom);
  }
  .app-sidebar.hidden {
    transform: translateX(-100%);
  }
  .sidebar-backdrop.show {
    display: block;
  }
  .sidebar-open-btn {
    display: flex !important;
  }
  .app-main {
    margin-left: 0 !important;
  }
  .app-layout .app-main {
    flex: 1;
  }
  .app-sidebar .sidebar-header {
    height: 64px;
  }
  .sidebar-tab {
    min-height: 44px;
  }
  .user-item,
  .room-item {
    min-height: 52px;
  }
  .header-btn.el-button {
    min-width: 44px;
    min-height: 44px;
  }
}
.sidebar-header {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 8px;
  padding: 0 10px;
  border-bottom: 1px solid #e4e7ed;
  background: #fff;
}
.sidebar-header .user-avatar {
  width: 32px;
  height: 32px;
  font-size: 14px;
  flex-shrink: 0;
}
.sidebar-header .user-detail {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.sidebar-header .user-name {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sidebar-header .user-status {
  font-size: 11px;
  color: #67c23a;
}
.user-actions {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}
.header-btn.el-button {
  padding: 2px 4px;
}
.sidebar-tabs {
  display: flex;
  height: 44px;
  border-bottom: 1px solid #e4e7ed;
  background: #fff;
}
.sidebar-tab {
  flex: 1;
  border: none;
  background: transparent;
  font-size: 14px;
  color: #606266;
  cursor: pointer;
  transition: all 0.2s;
}
.sidebar-tab {
  position: relative;
}
.tab-corner-badge {
  position: absolute;
  top: 4px;
  right: 8px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 8px;
  background: #f56c6c;
  color: #fff;
  font-size: 10px;
  line-height: 16px;
  text-align: center;
  pointer-events: none;
}
.sidebar-tab:hover {
  color: #409eff;
}
.sidebar-tab.active {
  color: #409eff;
  font-weight: 600;
  border-bottom: 2px solid #409eff;
}
.sidebar-panel {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 16px;
  font-size: 14px;
  color: #606266;
}
.user-display-select {
  width: 86px;
  margin-left: 8px;
}
.panel-count {
  color: #909399;
  font-size: 13px;
}
.user-list, .room-list {
  list-style: none;
}
.user-item, .room-item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  padding: 8px 16px;
  cursor: pointer;
  transition: background 0.2s;
}
.user-item:hover, .room-item:hover {
  background-color: #e4e7ed;
}
.user-item.active, .room-item.active {
  background-color: #d9ecff;
}
.user-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  margin-right: 10px;
  flex-shrink: 0;
}
.user-detail {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}
.user-name {
  font-size: 14px;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-status {
  font-size: 10px;
  margin-top: 2px;
}
.user-status.online {
  color: #67c23a;
}
.user-status.offline {
  color: #c0c4cc;
}
.user-terminal {
  font-size: 12px;
  color: #909399;
  background: none;
  border: none;
  cursor: pointer;
  font-family: inherit;
  line-height: inherit;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.terminal-list {
  flex: 1 1 100%;
  min-width: 0;
  margin-left: 46px;
  margin-right: 16px;
  padding-left: 0;
  margin-top: 2px;
}
.terminal-item {
  font-size: 12px;
  color: #606266;
  line-height: 20px;
  padding: 2px 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.terminal-arrow {
  display: inline-block;
  font-size: 10px;
  margin-left: 2px;
  transition: transform 0.2s ease;
}
.terminal-arrow.expanded {
  transform: rotate(180deg);
}
.room-item {
  display: flex;
  align-items: center;
}
.room-delete-btn {
  margin-left: 8px;
  flex-shrink: 0;
}
.room-icon {
  font-size: 16px;
  margin-right: 10px;
}
.room-detail {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}
.room-name {
  font-size: 14px;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.room-members {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}
.invite-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0;
  border-bottom: 1px solid #ebeef5;
}
.invite-actions {
  display: flex;
  gap: 8px;
}
.empty-hint {
  text-align: center;
  color: #909399;
  font-size: 13px;
  padding: 20px;
}
.app-main {
  background-color: #f5f5f5;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  flex: 1;
}
.app-main :deep(.chat-room) {
  flex: 1;
  width: 100%;
  display: flex;
  flex-direction: column;
}
</style>
