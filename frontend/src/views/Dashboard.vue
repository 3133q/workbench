<template>
  <div>
    <h2>工作台</h2>
    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              style="max-width:720px;margin-top:12px">
      <template #title>
        你还没有设置班主任班级，先去
        <el-link type="primary" @click="$router.push('/settings')">班级设置</el-link>
        里填上班级名，才能导入学生名单。
      </template>
    </el-alert>
    <el-row :gutter="16" style="margin-top:16px">
      <el-col :span="6">
        <el-card shadow="hover" @click="$router.push('/students')" style="cursor:pointer">
          <div class="stat"><div class="num" style="color:#2b6cb0">{{ stats.student }}</div><div class="label">班级学生</div></div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" @click="$router.push('/records')" style="cursor:pointer">
          <div class="stat"><div class="num" style="color:#e6a23c">{{ stats.monthRecord }}</div><div class="label">本月纪录数</div></div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" @click="$router.push('/records')" style="cursor:pointer">
          <div class="stat"><div class="num num-p">{{ stats.pending }}</div><div class="label">待处理事项</div></div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" @click="$router.push('/grades')" style="cursor:pointer">
          <div class="stat"><div class="num" style="color:#67c23a">{{ stats.exam }}</div><div class="label">历次考试</div></div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-top:16px">
      <el-col :span="6">
        <el-card>
          <template #header>快速入口</template>
          <el-space direction="vertical" wrap style="width:100%">
            <el-button type="primary" style="width:100%" @click="$router.push('/students')">学生资料</el-button>
            <el-button type="success" style="width:100%" @click="$router.push('/records')">记一条</el-button>
            <el-button type="warning" style="width:100%" @click="$router.push('/grades')">成绩分析</el-button>
            <el-button style="width:100%" @click="$router.push('/seats')">座位表</el-button>
          </el-space>
        </el-card>
      </el-col>
      <el-col :span="9">
        <el-card>
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span>本月记录（最近 8 条）</span>
              <el-link type="primary" @click="$router.push('/records')">全部 ›</el-link>
            </div>
          </template>
          <el-empty v-if="recent.length === 0" description="本月还没有记录" :image-size="50" />
          <div v-else class="recent-list">
            <div v-for="r in recent" :key="r.id" class="recent-item">
              <span class="rtag" :class="r.category_name === '请假' ? 'neutral' : r.kind">{{ r.category_name === '请假' ? '中' : (r.kind === 'reward' ? '奖' : '罚') }}</span>
              <span class="rdate">{{ r.record_date }}</span>
              <span class="rname">{{ r.student.seat_no }} {{ r.student.name }}</span>
              <span class="rcat">{{ r.category_name }}</span>
              <span class="rstatus" :class="{ done: r.status === '已处理' }">{{ r.status }}</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="9">
        <el-card>
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span>待办事务</span>
              <el-link type="primary" @click="$router.push('/reminders')">管理 ›</el-link>
            </div>
          </template>
          <el-empty v-if="reminders.length === 0" description="暂无待办事务" :image-size="50" />
          <div v-else class="recent-list">
            <div v-for="r in reminders" :key="r.id" class="recent-item">
              <el-tag size="small" :type="TYPE_TAG[r.rtype] || 'info'" effect="plain">{{ r.rtype }}</el-tag>
              <span class="rdate" :style="{ color: dueColor(r) }">{{ r.due_date || '未定' }}</span>
              <span class="rcat" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.title }}</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api'

const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const stats = ref({ student: 0, monthRecord: 0, pending: 0, exam: 0 })
const recent = ref([])
const reminders = ref([])
const TYPE_TAG = { 缴费: 'danger', 材料: 'warning', 体检: 'success', 其他: 'info' }

function dueColor(r) {
  if (!r.due_date) return '#909399'
  const diff = Math.round((new Date(r.due_date) - new Date()) / 86400000)
  if (diff < 0) return '#f56c6c'
  if (diff <= 7) return '#e6a23c'
  return ''
}

onMounted(async () => {
  // 实时拉取用户信息，避免旧缓存导致误报
  try {
    const { data } = await api.get('/auth/me')
    me.value = data
    localStorage.setItem('user', JSON.stringify(data))
  } catch { /* 忽略 */ }
  if (!me.value?.head_class?.id) return
  try {
    const now = new Date()
    const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
    const [s, r, e, rm] = await Promise.all([
      api.get('/students', { params: { size: 1 } }),
      api.get('/records', { params: { month: ym, size: 200 } }),
      api.get('/grades/exams'),
      api.get('/reminders/upcoming').catch(() => ({ data: [] })),
    ])
    const records = r.data
    stats.value.student = s.data.total
    stats.value.monthRecord = records.length
    stats.value.pending = records.filter(x => x.status === '待处理').length
    stats.value.exam = e.data.length
    recent.value = records.slice(0, 8)
    reminders.value = rm.data
  } catch { /* 忽略 */ }
})
</script>

<style scoped>
.stat { text-align: center; padding: 8px 0; }
.num { font-size: 30px; font-weight: 700; color: #409eff; }
.num-p { color: #f56c6c; }
.label { color: #909399; margin-top: 6px; }
.recent-list { display: flex; flex-direction: column; gap: 5px; }
.recent-item { display: flex; align-items: center; gap: 8px; font-size: 13px; padding: 3px 0; }
.rtag { width: 20px; height: 20px; border-radius: 50%; color: #fff; display: flex; align-items: center; justify-content: center; font-size: 12px; flex-shrink: 0; }
.recent-item .rtag.punish { background: #f56c6c; }
.recent-item .rtag.reward { background: #67c23a; }
.recent-item .rtag.neutral { background: #909399; }
.rdate { color: #909399; }
.rname { font-weight: 600; min-width: 88px; }
.rcat { color: #606266; }
.rstatus { margin-left: auto; color: #e6a23c; }
.rstatus.done { color: #67c23a; }
</style>