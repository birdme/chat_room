<template>
  <div class="channels-page">
    <div class="page-header">
      <h2>频道列表</h2>
      <el-button type="primary" :icon="Plus" @click="showCreate = true">创建频道</el-button>
    </div>

    <!-- 移动端用卡片列表，避免 el-table 在 320px 横向溢出 -->
    <div v-if="is_mobile" class="channel-cards" v-loading="loading">
      <div v-for="channel in channels" :key="channel.id" class="channel-card">
        <div class="channel-card-head">
          <span class="channel-card-name">{{ channel.name }}</span>
          <span class="channel-card-count">{{ channel.member_count ?? 0 }} 人</span>
        </div>
        <p class="channel-card-desc">{{ channel.description || '暂无描述' }}</p>
        <div class="channel-card-actions">
          <el-button size="small" type="primary" @click="enterChannel(channel)">进入</el-button>
          <el-button size="small" type="danger" @click="handleDelete(channel)">删除</el-button>
        </div>
      </div>
      <div v-if="!channels.length && !loading" class="channel-empty">暂无频道</div>
    </div>

    <el-table v-else :data="channels" style="width: 100%" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="频道名称" min-width="150" />
      <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
      <el-table-column prop="member_count" label="成员数" width="100" align="center" />
      <el-table-column label="操作" width="160" align="center">
        <template #default="{ row }">
          <el-button size="small" type="primary" @click="enterChannel(row)">进入</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showCreate" title="创建频道" width="400px">
      <el-form :model="createForm" label-width="80px">
        <el-form-item label="频道名称" required>
          <el-input v-model="createForm.name" placeholder="请输入频道名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="3"
            placeholder="选填"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="handleCreate">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { channelApi } from '@/api/channel'
import { useIsMobile } from '@/composables/useIsMobile'

const router = useRouter()
const is_mobile = useIsMobile()

const channels = ref([])
const loading = ref(false)
const showCreate = ref(false)
const creating = ref(false)
const createForm = ref({ name: '', description: '' })

const fetchChannels = async () => {
  loading.value = true
  try {
    const res = await channelApi.list()
    channels.value = res || []
  } catch (err) {
    ElMessage.error(err.message || '获取频道列表失败')
  } finally {
    loading.value = false
  }
}

const enterChannel = (channel) => {
  router.push(`/chat/${channel.id}`)
}

const handleCreate = async () => {
  if (!createForm.value.name.trim()) {
    ElMessage.warning('请输入频道名称')
    return
  }
  creating.value = true
  try {
    await channelApi.create(createForm.value)
    ElMessage.success('创建成功')
    showCreate.value = false
    createForm.value = { name: '', description: '' }
    await fetchChannels()
  } catch (err) {
    ElMessage.error(err.message || '创建失败')
  } finally {
    creating.value = false
  }
}

const handleDelete = async (channel) => {
  try {
    await ElMessageBox.confirm(`确定删除频道"${channel.name}"？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await channelApi.delete(channel.id)
    ElMessage.success('删除成功')
    await fetchChannels()
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error(err.message || '删除失败')
    }
  }
}

onMounted(fetchChannels)
</script>

<style scoped>
.channels-page {
  padding: 24px;
  height: 100%;
}
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}
.page-header h2 {
  font-size: 22px;
  color: #303133;
}

.channel-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 80px;
}
.channel-card {
  padding: 14px;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
}
.channel-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.channel-card-name {
  min-width: 0;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.channel-card-count {
  flex: none;
  font-size: 12px;
  color: #909399;
}
.channel-card-desc {
  margin: 8px 0 12px;
  font-size: 13px;
  line-height: 1.6;
  color: #606266;
  word-break: break-word;
}
.channel-card-actions {
  display: flex;
  justify-content: flex-end;
}
.channel-empty {
  padding: 32px 0;
  text-align: center;
  font-size: 14px;
  color: #909399;
}

@media (max-width: 768px) {
  .channels-page {
    padding: 16px 12px;
    overflow-y: auto;
  }
  .page-header {
    margin-bottom: 16px;
  }
  .page-header h2 {
    font-size: 20px;
  }
}
</style>

