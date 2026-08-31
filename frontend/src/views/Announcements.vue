<template>
  <div class="ann-page">
    <div class="page-head">
      <div>
        <h2>公告栏</h2>
        <p class="page-desc">平台公告与更新通知；新公告会在你打开平台时弹窗提醒。</p>
      </div>
      <el-button v-if="isAdmin" type="primary" :icon="Plus" @click="openEditor()">发布公告</el-button>
    </div>

    <el-empty v-if="!loading && !items.length" description="暂无公告" />

    <div v-for="a in items" :key="a.id" class="ann-card" :class="{ unread: !a.is_read }">
      <div class="ann-head">
        <div class="ann-title">
          <span v-if="!a.is_read" class="dot" />
          {{ a.title }}
        </div>
        <div class="ann-ops">
          <span class="ann-time">{{ a.created_at }}</span>
          <template v-if="isAdmin">
            <el-button size="small" text type="primary" @click="openEditor(a)">编辑</el-button>
            <el-button size="small" text type="danger" @click="removeAnn(a)">删除</el-button>
          </template>
        </div>
      </div>
      <div v-if="a.content" class="ann-content">{{ a.content }}</div>
      <div v-if="a.files?.length" class="ann-files">
        <div v-for="f in a.files" :key="f.path" class="ann-file" @click="getFile(f)">
          <el-icon><Document /></el-icon>
          <span>{{ f.name }}</span>
          <span class="file-size">{{ fmtSize(f.size) }}</span>
        </div>
      </div>
    </div>

    <!-- 发布/编辑公告 -->
    <el-dialog v-model="editorVisible" :title="editing ? '编辑公告' : '发布公告'" width="560px">
      <el-form label-width="70px">
        <el-form-item label="标题" required>
          <el-input v-model="form.title" maxlength="100" show-word-limit placeholder="如：平台更新通知" />
        </el-form-item>
        <el-form-item label="内容">
          <el-input v-model="form.content" type="textarea" :rows="6"
                    placeholder="公告正文（支持换行）" />
        </el-form-item>
        <el-form-item label="附件">
          <el-upload :auto-upload="false" :file-list="fileList" :on-change="onFileChange"
                     :on-remove="onFileRemove" multiple>
            <el-button size="small" :icon="Upload">添加附件</el-button>
            <template #tip>
              <div style="color:#909399;font-size:12px">可传多个文件（通知文档、表格等），老师可在公告里下载</div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editorVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveAnn">{{ editing ? '保存' : '发布' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onActivated, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, Plus, Upload } from '@element-plus/icons-vue'
import api, { download } from '../api'

const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const isAdmin = computed(() => me.value?.role === 'admin')

const items = ref([])
const loading = ref(false)
const editorVisible = ref(false)
const editing = ref(null)
const form = ref({ title: '', content: '' })
const fileList = ref([])
const saving = ref(false)

function fmtSize(n) {
  if (!n && n !== 0) return ''
  if (n < 1024) return `${n}B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)}KB`
  return `${(n / 1024 / 1024).toFixed(1)}MB`
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/announcements')
    items.value = data.items
    // 进入页面即把列表标为已读（红点消失）
    const unreadIds = items.value.filter(a => !a.is_read).map(a => a.id)
    if (unreadIds.length) {
      await api.post('/announcements/mark-read', { ids: unreadIds })
      items.value = items.value.map(a => ({ ...a, is_read: true }))
      // 通知 Layout 刷新未读数
      window.dispatchEvent(new CustomEvent('announcements-read'))
    }
  } catch { /* 忽略 */ } finally {
    loading.value = false
  }
}

function openEditor(a) {
  editing.value = a || null
  form.value = a ? { title: a.title, content: a.content } : { title: '', content: '' }
  fileList.value = []
  editorVisible.value = true
}

function onFileChange(file) {
  fileList.value.push(file)
}
function onFileRemove(file) {
  fileList.value = fileList.value.filter(f => f.uid !== file.uid)
}

async function saveAnn() {
  if (!form.value.title.trim()) return ElMessage.warning('请填写公告标题')
  saving.value = true
  try {
    const fd = new FormData()
    fd.append('title', form.value.title)
    fd.append('content', form.value.content || '')
    for (const f of fileList.value) {
      if (f.raw) fd.append('files', f.raw)
    }
    if (editing.value) {
      await api.put(`/announcements/${editing.value.id}`, fd)
      ElMessage.success('已更新')
    } else {
      await api.post('/announcements', fd)
      ElMessage.success('已发布，所有老师登录后会看到提醒')
    }
    editorVisible.value = false
    await load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function getFile(f) {
  try {
    await download(`/announcements/file/${f.path}`, f.name)
  } catch (e) {
    ElMessage.error(e.message || '下载失败')
  }
}

async function removeAnn(a) {
  try {
    await ElMessageBox.confirm(`确定删除公告「${a.title}」吗？`, '删除公告',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  } catch { return }
  try {
    await api.delete(`/announcements/${a.id}`)
    ElMessage.success('已删除')
    await load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '删除失败')
  }
}

onMounted(load)
onActivated(load)
</script>

<style scoped>
.ann-page {
  max-width: 860px;
}

.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 18px;
}

.page-head h2 {
  margin: 0 0 6px;
}

.page-desc {
  margin: 0;
  color: #909399;
  font-size: 13px;
}

.ann-card {
  background: #fff;
  border: 1px solid #e6eaf0;
  border-radius: 10px;
  padding: 16px 18px;
  margin-bottom: 12px;
}

.ann-card.unread {
  border-color: #bdd7ec;
  background: #f5f9fd;
}

.ann-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.ann-title {
  font-size: 15px;
  font-weight: 700;
  color: #1f3858;
  display: flex;
  align-items: center;
  gap: 8px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f56c6c;
  flex-shrink: 0;
}

.ann-ops {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.ann-time {
  color: #909399;
  font-size: 12px;
  margin-right: 4px;
}

.ann-content {
  margin-top: 10px;
  color: #606266;
  line-height: 1.8;
  white-space: pre-wrap;
}

.ann-files {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ann-file {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border: 1px solid #d6e5f3;
  background: #eaf2f9;
  border-radius: 6px;
  color: #2b6cb0;
  font-size: 13px;
  cursor: pointer;
  width: fit-content;
}

.ann-file:hover {
  background: #d6e5f3;
}

.file-size {
  color: #909399;
  font-size: 12px;
}
</style>
