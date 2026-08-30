<template>
  <div>
    <h2 style="display:flex;align-items:center;justify-content:space-between">
      <span>事务提醒</span>
      <el-button type="primary" @click="openAdd">新增事务</el-button>
    </h2>
    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <el-row :gutter="12" style="margin:12px 0">
        <el-col :span="8">
          <el-card class="stat-card" shadow="hover">
            <div class="stat-num danger">{{ overdue.length }}</div>
            <div class="stat-label">已过期未完成</div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card class="stat-card" shadow="hover">
            <div class="stat-num warning">{{ upcoming.length }}</div>
            <div class="stat-label">7天内到期</div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card class="stat-card" shadow="hover">
            <div class="stat-num info">{{ doneCount }}</div>
            <div class="stat-label">已完成</div>
          </el-card>
        </el-col>
      </el-row>

      <el-card>
        <el-table :data="items" border stripe v-loading="loading">
          <el-table-column label="事项" min-width="200">
            <template #default="{ row }">
              <span :style="{ textDecoration: row.done ? 'line-through' : 'none', color: row.done ? '#c0c4cc' : '#303133' }">
                {{ row.title }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="90">
            <template #default="{ row }">
              <el-tag size="small" :type="TYPE_TAG[row.rtype] || 'info'">{{ row.rtype }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="截止日期" width="130">
            <template #default="{ row }">
              <span v-if="row.due_date" :style="{ color: dueColor(row), fontWeight: dueColor(row) ? 600 : 'normal' }">
                {{ row.due_date }}
              </span>
              <span v-else style="color:#c0c4cc">未设置</span>
            </template>
          </el-table-column>
          <el-table-column prop="note" label="备注" min-width="160" show-overflow-tooltip />
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag size="small" :type="row.done ? 'success' : 'warning'">{{ row.done ? '已完成' : '未完成' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <el-button size="small" :type="row.done ? 'info' : 'success'" @click="toggleDone(row)">
                {{ row.done ? '重开' : '完成' }}
              </el-button>
              <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!loading && items.length === 0" description="还没有事务，点右上角新增（如：下周缴费截止）" />
      </el-card>
    </template>

    <el-dialog v-model="addVisible" title="新增事务" width="480px">
      <el-form label-width="80px">
        <el-form-item label="事项" required>
          <el-input v-model="form.title" placeholder="如：下周一前收齐体检表" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.rtype" style="width:100%">
            <el-option v-for="t in TYPES" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
        <el-form-item label="截止日期">
          <el-date-picker v-model="form.due_date" type="date" value-format="YYYY-MM-DD"
                          style="width:100%" placeholder="选日期" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.note" type="textarea" :rows="2" placeholder="补充说明（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const TYPES = ['缴费', '材料', '体检', '其他']
const TYPE_TAG = { 缴费: 'danger', 材料: 'warning', 体检: 'success', 其他: 'info' }

const me = ref(null)
const items = ref([])
const loading = ref(false)
const addVisible = ref(false)
const saving = ref(false)
const form = reactive({ title: '', rtype: '其他', due_date: '', note: '' })

const today = () => new Date().toISOString().slice(0, 10)

function daysUntil(d) {
  const diff = new Date(d) - new Date(today())
  return Math.round(diff / 86400000)
}

const overdue = computed(() => items.value.filter(r => !r.done && r.due_date && daysUntil(r.due_date) < 0))
const upcoming = computed(() => items.value.filter(r => !r.done && r.due_date && daysUntil(r.due_date) >= 0 && daysUntil(r.due_date) <= 7))
const doneCount = computed(() => items.value.filter(r => r.done).length)

function dueColor(row) {
  if (row.done || !row.due_date) return ''
  const d = daysUntil(row.due_date)
  if (d < 0) return '#f56c6c'
  if (d <= 7) return '#e6a23c'
  return ''
}

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (!data.head_class) return
  loading.value = true
  try {
    const res = await api.get('/reminders')
    items.value = res.data
  } finally {
    loading.value = false
  }
}

function openAdd() {
  Object.assign(form, { title: '', rtype: '其他', due_date: '', note: '' })
  addVisible.value = true
}

async function save() {
  if (!form.title.trim()) return ElMessage.warning('事项不能为空')
  saving.value = true
  try {
    await api.post('/reminders', form)
    ElMessage.success('已添加')
    addVisible.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function toggleDone(row) {
  await api.put(`/reminders/${row.id}`, { done: !row.done })
  load()
}

async function remove(row) {
  try {
    await ElMessageBox.confirm(`删除事务「${row.title}」？`, '删除', { type: 'warning' })
  } catch { return }
  await api.delete(`/reminders/${row.id}`)
  ElMessage.success('已删除')
  load()
}

onMounted(load)
</script>

<style scoped>
.stat-card { text-align: center; }
.stat-num { font-size: 30px; font-weight: 700; }
.stat-num.danger { color: #f56c6c; }
.stat-num.warning { color: #e6a23c; }
.stat-num.info { color: #409eff; }
.stat-label { color: #909399; font-size: 13px; margin-top: 4px; }
</style>
