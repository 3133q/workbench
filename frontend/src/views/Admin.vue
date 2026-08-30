<template>
  <div>
    <h2>管理后台</h2>
    <el-table :data="users" border style="max-width:960px;margin-top:16px">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" width="140" />
      <el-table-column prop="display_name" label="姓名" width="130" />
      <el-table-column label="角色" width="90">
        <template #default="{ row }">{{ row.role === 'admin' ? '管理员' : '老师' }}</template>
      </el-table-column>
      <el-table-column label="班主任班级" width="150">
        <template #default="{ row }">{{ row.head_class?.name || '-' }}</template>
      </el-table-column>
      <el-table-column label="任教班级">
        <template #default="{ row }">{{ row.teach_classes?.map(c => c.name).join('、') || '-' }}</template>
      </el-table-column>
      <el-table-column label="任课科目">
        <template #default="{ row }">{{ (row.teach_classes || []).map(c => c.subject).filter(Boolean).join('、') || '-' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'danger'">{{ row.is_active ? '正常' : '停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="editVisible" title="编辑用户" width="440px">
      <el-form label-width="100px">
        <el-form-item label="账号">{{ editForm.username }}</el-form-item>
        <el-form-item label="启用"><el-switch v-model="editForm.is_active" /></el-form-item>
        <el-form-item label="角色">
          <el-select v-model="editForm.role">
            <el-option label="老师" value="teacher" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="班主任班级">
          <el-select v-model="editForm.head_class_id" clearable placeholder="不设置" style="width:100%">
            <el-option v-for="c in classes" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="重置密码">
          <el-input v-model="editForm.password" placeholder="留空则不修改" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-divider content-position="left" style="max-width:960px;margin-top:32px">反馈管理</el-divider>
    <el-card style="max-width:960px">
      <el-table :data="feedbacks" border size="small">
        <el-table-column label="用户" width="120">
          <template #default="{ row }">{{ row.display_name || row.username }}</template>
        </el-table-column>
        <el-table-column prop="ftype" label="类型" width="70" />
        <el-table-column prop="content" label="内容" min-width="220" show-overflow-tooltip />
        <el-table-column prop="contact" label="联系方式" width="120">
          <template #default="{ row }">{{ row.contact || '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'handled' ? 'success' : 'warning'">
              {{ row.status === 'handled' ? '已处理' : '待处理' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="130" />
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-button size="small" @click="openReply(row)">{{ row.reply ? '修改回复' : '回复' }}</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!feedbacks.length" description="暂无反馈" :image-size="70" />
    </el-card>

    <el-dialog v-model="replyVisible" title="回复反馈" width="520px">
      <div style="background:#f5f8fc;border-radius:8px;padding:10px 14px;margin-bottom:12px;color:#606266;line-height:1.7">
        {{ replyForm.content }}
      </div>
      <el-input v-model="replyForm.reply" type="textarea" :rows="4" placeholder="填写回复内容（用户在反馈中心可见）" />
      <el-checkbox v-model="replyForm.handled" style="margin-top:10px">标记为已处理</el-checkbox>
      <template #footer>
        <el-button @click="replyVisible = false">取消</el-button>
        <el-button type="primary" :loading="replying" @click="saveReply">保存回复</el-button>
      </template>
    </el-dialog>

    <el-divider content-position="left" style="max-width:960px;margin-top:32px">整库备份与恢复</el-divider>
    <el-card style="max-width:960px">
      <p style="color:#606266;line-height:1.8;margin-bottom:4px">
        整库备份：下载整个数据库文件（含所有班级、所有账号、所有数据）。
      </p>
      <el-button style="margin-bottom:14px" @click="backupDb"><el-icon><Download /></el-icon> 下载整库备份（.db）</el-button>
      <p style="color:#606266;line-height:1.8;margin-bottom:4px">
        整库恢复：上传之前下载的 .db 文件，替换当前整个数据库。<b style="color:#e6a23c">恢复前会自动把当前库备份到 data 目录</b>，
        但<b style="color:#f56c6c">恢复会覆盖现有全部数据</b>（含所有班级与账号），请谨慎操作。
      </p>
      <el-upload :auto-upload="false" :show-file-list="false" accept=".db" :on-change="onDbFile">
        <el-button type="danger" plain :loading="restoringDb"><el-icon><Upload /></el-icon> 恢复整库（上传 .db）</el-button>
      </el-upload>
    </el-card>

    <el-divider content-position="left" style="max-width:960px;margin-top:32px">清空全平台数据（危险）</el-divider>
    <el-card style="max-width:960px;border-color:#f56c6c">
      <p style="color:#f56c6c;line-height:1.8;margin-bottom:4px">
        ⚠️ 清空全平台<b>所有</b>数据：所有班级的学生名单、记录、成绩、座位表、值日、班费、作业、提醒。
      </p>
      <p style="color:#909399;line-height:1.6;margin-bottom:14px">
        适合整个平台重来（比如全部重新注册、重新建班）。可二选一：
      </p>
      <el-space>
        <el-button type="danger" plain :loading="clearing" @click="clearAll(false)">彻底清空（连所有账号一并删除，仅保留管理员）</el-button>
        <el-button type="warning" plain :loading="clearing" @click="clearAll(true)">仅清空数据（保留所有已注册账号）</el-button>
      </el-space>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import { getToken } from '../auth'

const users = ref([])
const classes = ref([])
const feedbacks = ref([])
const editVisible = ref(false)
const editForm = ref({})

async function load() {
  const { data } = await api.get('/admin/users')
  users.value = data
  try {
    const { data: c } = await api.get('/classes')
    classes.value = c
  } catch { /* 忽略 */ }
  try {
    const { data: fb } = await api.get('/feedback/list')
    feedbacks.value = fb
  } catch { /* 忽略 */ }
}

// —— 反馈回复 ——
const replyVisible = ref(false)
const replying = ref(false)
const replyForm = ref({ id: null, content: '', reply: '', handled: false })

function openReply(row) {
  replyForm.value = {
    id: row.id,
    content: row.content,
    reply: row.reply || '',
    handled: row.status === 'handled',
  }
  replyVisible.value = true
}

async function saveReply() {
  replying.value = true
  try {
    await api.put(`/feedback/${replyForm.value.id}`, {
      reply: replyForm.value.reply,
      status: replyForm.value.handled ? 'handled' : 'new',
    })
    ElMessage.success('已保存')
    replyVisible.value = false
    const { data: fb } = await api.get('/feedback/list')
    feedbacks.value = fb
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    replying.value = false
  }
}

function openEdit(row) {
  editForm.value = {
    id: row.id,
    username: row.username,
    is_active: row.is_active,
    role: row.role,
    head_class_id: row.head_class?.id ?? null,
    password: '',
  }
  editVisible.value = true
}

async function saveEdit() {
  const body = {
    is_active: editForm.value.is_active,
    role: editForm.value.role,
    head_class_id: editForm.value.head_class_id ?? null,
  }
  if (editForm.value.password) body.password = editForm.value.password
  try {
    await api.put(`/admin/users/${editForm.value.id}`, body)
    ElMessage.success('已保存')
    editVisible.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  }
}

// —— 整库备份与恢复 ——
const restoringDb = ref(false)
async function backupDb() {
  try {
    const token = getToken()
    const resp = await fetch('/api/export/backup-all', { headers: { Authorization: `Bearer ${token}` } })
    if (!resp.ok) {
      let msg = '备份失败'
      try { msg = (await resp.json()).detail || msg } catch {}
      return ElMessage.error(msg)
    }
    const blob = await resp.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'workbench_backup.db'
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('整库备份已下载')
  } catch (e) {
    ElMessage.error(e.message || '备份失败')
  }
}
async function onDbFile(file) {
  try {
    await ElMessageBox.confirm(
      '恢复整库会替换当前整个数据库（含所有班级与账号），当前登录会话可能失效。\n\n恢复前会自动备份当前库到 data 目录。确定继续吗？',
      '恢复整库（危险）', { type: 'error', confirmButtonText: '确定恢复', cancelButtonText: '取消' })
  } catch { return }
  const fd = new FormData()
  fd.append('file', file.raw)
  restoringDb.value = true
  try {
    const { data } = await api.post('/admin/restore-db', fd)
    ElMessage.success(`整库恢复已提交（${data.auto_backup} 已自动备份旧库），几秒后生效。若登录失效请重新登录。`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '恢复失败')
  } finally {
    restoringDb.value = false
  }
}

const clearing = ref(false)
async function clearAll(keepUsers) {
  const head = keepUsers ? '仅清空所有业务数据（保留所有已注册账号）' : '彻底清空（删除所有账号，仅保留管理员）'
  try {
    await ElMessageBox.confirm(
      `${head}\n\n将删除：所有班级的学生名单、班级日志、个人记录、考试成绩、座位表、值日、班费流水、作业及附件、事务提醒。\n\n本操作不可恢复，请确认已经备份。`,
      '清空全平台数据', { type: 'error', confirmButtonText: '我确定，清空', cancelButtonText: '取消' })
  } catch { return }
  try {
    await ElMessageBox.confirm(
      `再次确认：真的要清空全平台数据吗？${keepUsers ? '' : '所有其它账号都会删除，所有老师都需要重新注册。'}\n\n如不确定，请点「取消」。`,
      '最后确认', { type: 'error', confirmButtonText: '是的，立即清空', cancelButtonText: '取消' })
  } catch { return }
  clearing.value = true
  try {
    const { data } = await api.post('/admin/clear-all', { keep_users: keepUsers })
    if (keepUsers) ElMessage.success('已清空全平台业务数据（账号已保留）')
    else {
      ElMessage.success('平台已重置（仅保留管理员账号）')
      load()
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '清空失败')
  } finally {
    clearing.value = false
  }
}

onMounted(load)
</script>
