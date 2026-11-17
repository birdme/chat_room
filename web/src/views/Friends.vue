<template>
  <div class="friends-page">
    <h2>好友管理</h2>

    <el-tabs v-model="activeTab">
      <el-tab-pane label="我的好友" name="friends">
        <el-table :data="friends" v-loading="loading" stripe empty-text="暂无好友">
          <el-table-column prop="username" label="用户名" min-width="120" />
          <el-table-column prop="nickname" label="昵称" min-width="120" />
          <el-table-column label="操作" width="160" align="center">
            <template #default="{ row }">
              <el-button size="small" type="danger" @click="removeFriend(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="好友请求" name="requests">
        <el-table :data="requests" v-loading="loadingRequests" stripe empty-text="暂无请求">
          <el-table-column prop="username" label="用户名" min-width="120" />
          <el-table-column prop="nickname" label="昵称" min-width="120" />
          <el-table-column prop="status" label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.status === 'pending'" type="warning">待处理</el-tag>
              <el-tag v-else-if="row.status === 'accepted'" type="success">已通过</el-tag>
              <el-tag v-else type="info">已拒绝</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" align="center">
            <template #default="{ row }">
              <el-button
                v-if="row.status === 'pending'"
                size="small"
                type="success"
                @click="acceptRequest(row)"
              >接受</el-button>
              <el-button
                v-if="row.status === 'pending'"
                size="small"
                type="danger"
                @click="rejectRequest(row)"
              >拒绝</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="添加好友" name="add">
        <div class="add-friend">
          <el-input v-model="searchUsername" placeholder="输入用户名搜索" style="width: 240px" />
          <el-button type="primary" :icon="Search" @click="searchUser">搜索</el-button>
        </div>
        <div v-if="searchResult" class="search-result">
          <el-card v-if="searchResult.found">
            <p>用户名：{{ searchResult.username }}</p>
            <p>昵称：{{ searchResult.nickname || '-' }}</p>
            <el-button type="primary" @click="sendRequest">发送好友请求</el-button>
          </el-card>
          <el-empty v-else description="未找到该用户" />
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { friendApi } from '@/api/friend'

const activeTab = ref('friends')

const friends = ref([])
const loading = ref(false)

const requests = ref([])
const loadingRequests = ref(false)

const searchUsername = ref('')
const searchResult = ref(null)

const fetchFriends = async () => {
  loading.value = true
  try {
    const res = await friendApi.list()
    friends.value = res.data || []
  } catch (err) {
    ElMessage.error(err.message || '获取好友列表失败')
  } finally {
    loading.value = false
  }
}

const fetchRequests = async () => {
  loadingRequests.value = true
  try {
    const res = await friendApi.listRequests()
    requests.value = res.data || []
  } catch (err) {
    ElMessage.error(err.message || '获取请求列表失败')
  } finally {
    loadingRequests.value = false
  }
}

const removeFriend = async (friend) => {
  try {
    await ElMessageBox.confirm(`确定删除好友"${friend.username}"?`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await friendApi.remove(friend.id)
    ElMessage.success('已删除')
    await fetchFriends()
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error(err.message || '删除失败')
    }
  }
}

const acceptRequest = async (req) => {
  try {
    await friendApi.accept(req.id)
    ElMessage.success('已接受')
    await fetchRequests()
    await fetchFriends()
  } catch (err) {
    ElMessage.error(err.message || '操作失败')
  }
}

const rejectRequest = async (req) => {
  try {
    await friendApi.reject(req.id)
    ElMessage.success('已拒绝')
    await fetchRequests()
  } catch (err) {
    ElMessage.error(err.message || '操作失败')
  }
}

const searchUser = async () => {
  const name = searchUsername.value.trim()
  if (!name) {
    ElMessage.warning('请输入用户名')
    return
  }
  try {
    const res = await friendApi.search(name)
    searchResult.value = { found: true, ...res.data }
  } catch {
    searchResult.value = { found: false }
  }
}

const sendRequest = async () => {
  if (!searchResult.value?.username) return
  try {
    await friendApi.sendRequest(searchResult.value.username)
    ElMessage.success('好友请求已发送')
    searchResult.value = null
    searchUsername.value = ''
  } catch (err) {
    ElMessage.error(err.message || '发送失败')
  }
}

onMounted(() => {
  fetchFriends()
  fetchRequests()
})
</script>

<style scoped>
.friends-page {
  padding: 24px;
}
.friends-page h2 {
  margin-bottom: 20px;
  font-size: 22px;
  color: #303133;
}
.add-friend {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}
.search-result {
  margin-top: 16px;
}
.search-result p {
  margin: 6px 0;
}
</style>
