<template>
  <div>
    <h2>个人记录</h2>
    <el-alert v-if="!me.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <div style="display:flex;gap:16px;align-items:flex-start">
        <el-card style="width:360px;flex-shrink:0">
          <template #header>
            <el-input v-model="search" placeholder="搜索姓名 / 座号" clearable
                      @input="loadStudents">
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
          </template>
          <div class="stu-list">
            <div v-for="s in students" :key="s.id"
                 class="stu-item" :class="{ active: stu?.id === s.id }"
                 @click="selectStudent(s)">
              <span class="seat">{{ s.seat_no }}</span>
              <span class="name">{{ s.name }}</span>
              <span class="sub">{{ s.status === '在读' ? '' : s.status }}</span>
            </div>
            <el-empty v-if="students.length === 0" description="没有学生" :image-size="50" />
          </div>
        </el-card>

        <el-card style="flex:1">
          <template #header>
            <div style="display:flex;align-items:center;justify-content:space-between">
              <span>{{ stu ? `${stu.seat_no} ${stu.name} · 个人档案` : '选择左侧一名学生' }}</span>
              <div v-if="stu" style="display:flex;gap:10px;align-items:center">
                <el-tag size="small" :type="conduct > 100 ? 'success' : (conduct < 100 ? 'danger' : 'info')" effect="dark">
                  操行分 {{ conduct }}
                </el-tag>
                <el-checkbox-group v-model="filterKind">
                  <el-checkbox-button value="punish">惩罚</el-checkbox-button>
                  <el-checkbox-button value="reward">奖励</el-checkbox-button>
                </el-checkbox-group>
              </div>
            </div>
          </template>

          <template v-if="stu">
            <el-descriptions :column="4" border size="small" style="margin-bottom:14px">
              <el-descriptions-item label="座号">{{ stu.seat_no }}</el-descriptions-item>
              <el-descriptions-item label="性别">{{ stu.gender || '-' }}</el-descriptions-item>
              <el-descriptions-item label="内外宿">{{ stu.boarding_status || '-' }}</el-descriptions-item>
              <el-descriptions-item label="班级">{{ me.head_class?.name }}</el-descriptions-item>
              <el-descriptions-item label="家长电话1">{{ stu.phone1 || '-' }}</el-descriptions-item>
              <el-descriptions-item label="家长电话2">{{ stu.phone2 || '-' }}</el-descriptions-item>
              <el-descriptions-item label="学生电话">{{ stu.phone3 || '-' }}</el-descriptions-item>
              <el-descriptions-item label="寄读">{{ stu.is_ji_du ? '是' : '否' }}</el-descriptions-item>
            </el-descriptions>

            <el-alert type="info" :closable="false"
              :title="`本月统计：表扬 ${monthStats.reward} 次，违纪 ${monthStats.punish} 次${monthStats.absent ? `，请假 ${monthStats.absent} 次` : ''}`"
              style="margin-bottom:12px" />

            <el-empty v-if="records.length === 0" description="暂无记录" :image-size="60" />
            <el-timeline v-else>
              <el-timeline-item v-for="r in records" :key="r.id"
                :timestamp="r.record_date"
                :type="recKind(r) === 'reward' ? 'success' : (recKind(r) === 'neutral' ? 'info' : 'danger')"
                placement="top">
                <el-card :class="recKind(r)" shadow="never">
                  <div class="tl-head">
                    <el-tag size="small" :type="recKind(r) === 'reward' ? 'success' : (recKind(r) === 'neutral' ? 'info' : 'danger')">
                      {{ recKind(r) === 'reward' ? '奖励' : (recKind(r) === 'neutral' ? '中' : '惩罚') }}
                    </el-tag>
                    <el-tag size="small" effect="plain">{{ r.category_name }}</el-tag>
                    <el-tag v-if="r.score" size="small" :type="r.score > 0 ? 'success' : 'danger'" effect="plain">
                      {{ r.score > 0 ? '+' : '' }}{{ r.score }}分
                    </el-tag>
                    <el-tag size="small" :type="r.status === '已处理' ? 'info' : 'warning'">{{ r.status }}</el-tag>
                    <el-button size="small" text type="primary" style="margin-left:auto" @click="notify(r)">
                      复制家长通知
                    </el-button>
                  </div>
                  <div v-if="r.detail" class="tl-detail">{{ r.detail }}</div>
                  <div v-if="r.action" class="tl-action">处理：{{ r.action }}</div>
                </el-card>
              </el-timeline-item>
            </el-timeline>
          </template>
          <el-empty v-else description="选择左侧一名学生查看档案" :image-size="80" />
        </el-card>
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import api from '../api'

import { ElMessage } from 'element-plus'

const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const search = ref('')
const students = ref([])
const filterKind = ref([])
const monthStats = ref({ reward: 0, punish: 0, absent: 0 })
const allRecords = ref([])
const records = ref([])
const stu = ref(null)
const conduct = ref(100)

async function loadStudents() {
  const { data } = await api.get('/students', { params: { search: search.value, size: 200, status: '' } })
  students.value = data.items
}

async function selectStudent(s) {
  stu.value = s
  const { data } = await api.get(`/records/student/${s.id}`)
  stu.value = data.student
  conduct.value = data.conduct ?? 100
  allRecords.value = data.records
  const now = new Date()
  const prefix = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
  monthStats.value.punish = data.records.filter(r => r.kind === 'punish' && r.category_name !== '请假' && r.record_date.startsWith(prefix)).length
  monthStats.value.absent = data.records.filter(r => r.kind === 'punish' && r.category_name === '请假' && r.record_date.startsWith(prefix)).length
  monthStats.value.reward = data.records.filter(r => r.kind === 'reward' && r.record_date.startsWith(prefix)).length
  applyFilters()
}

function recKind(r) {
  return r.category_name === '请假' ? 'neutral' : r.kind
}

function applyFilters() {
  records.value = allRecords.value.filter(r =>
    filterKind.value.length === 0 || filterKind.value.includes(r.kind))
}

function notify(r) {
  const text = recKind(r) === 'reward'
    ? `【${me.value?.head_class?.name || '班级'}·表扬】${stu.value?.name}家长您好，${r.record_date} 您孩子${r.category_name}${r.detail ? `（${r.detail}）` : ''}，特此向您报喜，请继续鼓励！`
    : recKind(r) === 'neutral'
      ? `【${me.value?.head_class?.name || '班级'}·请假】${stu.value?.name}家长您好，${r.record_date} 您孩子请假${r.detail ? `（${r.detail}）` : ''}，请注意安全，返校后及时补课。`
      : `【${me.value?.head_class?.name || '班级'}·提醒】${stu.value?.name}家长您好，${r.record_date} 您孩子因${r.category_name}${r.detail ? `（${r.detail}）` : ''}被记录，${r.action ? `已按班规处理：${r.action}，` : ''}请您抽空与孩子沟通，共同教育，谢谢配合！`
  navigator.clipboard.writeText(text).then(() => ElMessage.success('家长通知已复制，可粘贴到微信发送'))
    .catch(() => ElMessage.warning('复制失败'))
}

watch(() => me.value?.head_class?.id, (id) => {
  if (id) loadStudents()
})

onMounted(async () => {
  try {
    const { data } = await api.get('/auth/me')
    me.value = data
    localStorage.setItem('user', JSON.stringify(data))
    if (data.head_class) loadStudents()
  } catch { /* 忽略 */ }
})
</script>

<style scoped>
.stu-list { max-height: 60vh; overflow: auto; display: flex; flex-direction: column; gap: 4px; }
.stu-item { display: flex; gap: 10px; padding: 8px 12px; border-radius: 6px; cursor: pointer; align-items: center; }
.stu-item:hover { background: #f5f7fa; }
.stu-item.active { background: #ecf5ff; }
.stu-item .seat { color: #909399; min-width: 34px; }
.stu-item .name { color: #303133; font-size: 14px; }
.stu-item .sub { color: #e6a23c; font-size: 12px; }
.tl-head { display: flex; gap: 8px; }
.tl-detail { margin-top: 8px; color: #303133; }
.tl-action { margin-top: 6px; color: #e6a23c; }
</style>