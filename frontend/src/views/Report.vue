<template>
  <div>
    <h2 style="display:flex;align-items:center;justify-content:space-between">
      <span>班级报告</span>
      <el-button type="primary" @click="copyReport"><el-icon><CopyDocument /></el-icon> 复制报告文案</el-button>
    </h2>
    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <el-card style="margin-bottom:12px">
        <el-form inline>
          <el-form-item label="报告类型">
            <el-radio-group v-model="ptype" @change="loadAll">
              <el-radio-button value="week">周报</el-radio-button>
              <el-radio-button value="month">月报</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="选择月份">
            <el-date-picker v-model="monthVal" type="month" value-format="YYYY-MM" :clearable="false"
                            @change="loadAll" />
          </el-form-item>
          <el-form-item v-if="ptype === 'week'" label="第几周">
            <el-select v-model="weekNo" style="width:100px" @change="loadAll">
              <el-option v-for="n in 6" :key="n" :label="`第${n}周`" :value="n" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button @click="loadAll">刷新</el-button>
          </el-form-item>
        </el-form>
        <el-alert type="info" :closable="false"
                  :title="`本报告涵盖时间：${summary.period?.start || '—'} ~ ${summary.period?.end || '—'}`" />
      </el-card>

      <el-row :gutter="12" style="margin-bottom:12px">
        <el-col :span="6"><el-card class="stat"><div class="num">{{ punishTotal }}</div><div class="lbl">违纪人次</div></el-card></el-col>
        <el-col :span="6"><el-card class="stat"><div class="num warn">{{ attendance.迟到 || 0 }}</div><div class="lbl">迟到</div></el-card></el-col>
        <el-col :span="6"><el-card class="stat"><div class="num warn">{{ attendance.早退 || 0 }}</div><div class="lbl">早退</div></el-card></el-col>
        <el-col :span="6"><el-card class="stat"><div class="num ok">{{ rewards }}</div><div class="lbl">表扬/奖励</div></el-card></el-col>
      </el-row>

      <el-row :gutter="12">
        <el-col :span="12">
          <el-card>
            <template #header>违纪类型分布（本报告期内）</template>
            <div ref="pieRef" style="height:280px" />
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card>
            <template #header>违纪每日趋势（本报告期内）</template>
            <div ref="lineRef" style="height:280px" />
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="12" style="margin-top:12px">
        <el-col :span="12">
          <el-card>
            <template #header>{{ ptype === 'week' ? '本周' : '本月' }}违纪最多的学生</template>
            <el-table :data="topStudents" size="small" border>
              <el-table-column type="index" label="#" width="50" />
              <el-table-column prop="name" label="姓名" />
              <el-table-column prop="count" label="违纪次数" width="100" />
            </el-table>
            <el-empty v-if="topStudents.length === 0" description="本周期无违纪" :image-size="50" />
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card>
            <template #header>最近两次考试排名上升（进步）</template>
            <el-table :data="improved" size="small" border>
              <el-table-column type="index" label="#" width="50" />
              <el-table-column prop="name" label="姓名" />
              <el-table-column prop="up" label="级排上升" width="100">
                <template #default="{ row }"><el-tag size="small" type="success">↑ {{ row.up }} 名</el-tag></template>
              </el-table-column>
            </el-table>
            <el-empty v-if="improved.length === 0" description="暂无进步名单（需至少两次考试成绩）" :image-size="50" />
          </el-card>
        </el-col>
      </el-row>

      <el-card style="margin-top:12px">
        <template #header>
          <div style="display:flex;align-items:center;justify-content:space-between">
            <span>行为明细（{{ summary.period?.start }} ~ {{ summary.period?.end }}）<span style="font-size:12px;color:#909399">· 点击某一类查看对应学生（含出勤、奖惩、自定义等全部记录）</span></span>
          </div>
        </template>
        <div v-if="behaviorList.length">
          <el-tag v-for="b in behaviorList" :key="b.name" size="large"
                  style="margin:0 8px 8px 0;cursor:pointer" effect="light"
                  :type="b.kind === 'reward' ? 'success' : (b.kind === 'neutral' ? 'info' : 'danger')"
                  @click="openCategory(b.name)">
            {{ b.name }} × {{ b.count }} <el-icon style="vertical-align:-2px"><View /></el-icon>
          </el-tag>
        </div>
        <span v-else style="color:#c0c4cc">本报告期无行为记录。</span>
      </el-card>

      <!-- 行为明细弹窗 -->
      <el-dialog v-model="detailVisible" :title="`${currentCategory || '行为'}明细（${summary.period?.start} ~ ${summary.period?.end}）`"
                 width="860px">
        <el-table :data="detailRows" size="small" border max-height="480">
        <el-table-column prop="record_date" label="日期" width="110" />
        <el-table-column label="奖/罚" width="70">
          <template #default="{ row }">
            <el-tag size="small" :type="row.category_name === '请假' ? 'info' : (row.kind === 'reward' ? 'success' : 'danger')">{{ row.category_name === '请假' ? '中' : (row.kind === 'reward' ? '奖' : '罚') }}</el-tag>
          </template>
        </el-table-column>
          <el-table-column label="学生" width="140">
            <template #default="{ row }">{{ row.student?.seat_no }} {{ row.student?.name }}</template>
          </el-table-column>
          <el-table-column prop="category_name" label="类别" width="120" />
          <el-table-column label="说明" prop="detail" min-width="140" show-overflow-tooltip />
          <el-table-column label="处理措施" prop="action" min-width="110" />
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === '已处理' ? 'success' : 'warning'">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
        <template #footer>
          <el-button @click="copyDetail">复制明细</el-button>
          <el-button type="primary" @click="detailVisible = false">关闭</el-button>
        </template>
      </el-dialog>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import api from '../api'

const me = ref(null)
const ptype = ref('week')
const nowMonth = new Date().toISOString().slice(0, 7)
const monthVal = ref(nowMonth)
const weekNo = ref(1)
const summary = ref({})
const stats = ref({})
const pieRef = ref(null)
const lineRef = ref(null)
let pieChart = null
let lineChart = null

const detailVisible = ref(false)
const currentCategory = ref('')

const punishTotal = computed(() => summary.value.punish_total || 0)
const attendance = computed(() => summary.value.attendance || {})
const rewards = computed(() => summary.value.rewards || 0)
const topStudents = computed(() => summary.value.top_students || [])
const improved = computed(() => summary.value.improved || [])
const behaviorList = computed(() => Object.entries(summary.value.behavior || {})
  .map(([name, v]) => typeof v === 'object' ? { name, count: v.count, kind: v.kind } : { name, count: v, kind: 'punish' }))
const detailRows = computed(() => {
  const all = summary.value.detail || []
  if (!currentCategory.value) return all
  return all.filter(d => d.category_name === currentCategory.value)
})

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (data.head_class) loadAll()
}

function buildRefDate() {
  if (ptype.value === 'month') return monthVal.value + '-01'
  // 周报：取该月第 N 周的首日
  const [y, m] = monthVal.value.split('-').map(Number)
  const day = 1 + (weekNo.value - 1) * 7
  const d = new Date(y, m - 1, day)
  return `${y}-${String(m).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

async function loadAll() {    const params = { ptype: ptype.value, ref: buildRefDate() }
    const s = await api.get('/records/summary', { params })
    summary.value = s.data
    const period = summary.value.period || {}
    const st = await api.get('/records/stats', {
      params: { start: period.start, end: period.end },
    })
    stats.value = st.data
  await nextTick()
  renderCharts()
}

function renderCharts() {
  const byCategory = stats.value.by_category || []
  if (pieRef.value) {
    pieChart = pieChart || echarts.init(pieRef.value)
    pieChart.off('click')
    pieChart.on('click', p => {
      if (p && p.name !== undefined) openCategory(p.name)
    })
    pieChart.setOption({
      tooltip: { trigger: 'item' },
      legend: { bottom: 0, type: 'scroll' },
      series: [{
        type: 'pie', radius: ['35%', '65%'],
        data: byCategory.map(c => ({ name: c.name, value: c.count })),
        label: { formatter: '{b}: {c}' },
      }],
    })
  }
  const daily = stats.value.daily || []
  if (lineRef.value) {
    lineChart = lineChart || echarts.init(lineRef.value)
    lineChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 40, right: 20, top: 30, bottom: 40 },
      xAxis: { type: 'category', data: daily.map(d => d.date.slice(5)) },
      yAxis: { type: 'value', minInterval: 1 },
      series: [{
        type: 'line', smooth: true, areaStyle: { opacity: 0.15 },
        data: daily.map(d => d.count),
        itemStyle: { color: '#f56c6c' },
      }],
    })
  }
}

function openCategory(name) {
  currentCategory.value = name
  detailVisible.value = true
}

function buildText() {
  const typeName = ptype.value === 'week' ? `周报·第${weekNo.value}周` : '月报'
  const p = summary.value.period || {}
  let t = `【${me.value.head_class?.name || '班级'} ${typeName}】\n`
  t += `时间：${p.start} ~ ${p.end}\n`
  t += `\n【出勤】迟到 ${attendance.value.迟到 || 0} 人次，早退 ${attendance.value.早退 || 0} 人次，请假 ${attendance.value.请假 || 0} 人次\n`
  const beh = Object.entries(summary.value.behavior || {})
    .filter(([, v]) => (typeof v === 'object' ? v.kind : 'punish') !== 'reward')
    .map(([n, v]) => `${n} ${typeof v === 'object' ? v.count : v} 人次`).join('、')
  t += `【违纪】共 ${punishTotal.value} 人次${beh ? `（${beh}）` : ''}\n`
  const rwd = Object.entries(summary.value.behavior || {})
    .filter(([, v]) => (typeof v === 'object' ? v.kind : 'punish') === 'reward')
    .map(([n, v]) => `${n} ${typeof v === 'object' ? v.count : v} 人次`).join('、')
  t += `【表扬】${rewards.value} 人次${rwd ? `（${rwd}）` : ''}\n`
  if (topStudents.value.length) {
    t += `【需关注】${topStudents.value.map(s => `${s.name}(${s.count}次)`).join('、')}\n`
  }
  if (improved.value.length) {
    t += `【考试进步】${improved.value.slice(0, 5).map(s => `${s.name}(↑${s.up}名)`).join('、')}\n`
  }
  t += `\n请家长多与孩子沟通，谢谢配合！`
  return t
}

async function copyReport() {
  try {
    await navigator.clipboard.writeText(buildText())
    ElMessage.success('报告文案已复制，可直接粘贴到家长群')
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
}

async function copyDetail() {
  const rows = detailRows.value.map(d =>
    `${d.record_date}\t${d.student?.seat_no} ${d.student?.name}\t${d.category_name}\t${d.detail || ''}\t${d.action || ''}\t${d.status}`)
  const head = `${currentCategory.value || '违纪'}明细（${summary.value.period?.start} ~ ${summary.value.period?.end}）`
  try {
    await navigator.clipboard.writeText(`${head}\n` + rows.join('\n'))
    ElMessage.success('明细已复制，可粘贴到表格/微信')
  } catch {
    ElMessage.warning('复制失败，请手动选择复制')
  }
}

watch([ptype, monthVal, weekNo], () => loadAll())
watch([pieRef, lineRef], () => renderCharts())

onMounted(load)
</script>

<style scoped>
.stat { text-align: center; }
.stat .num { font-size: 26px; font-weight: 700; color: #f56c6c; }
.stat .num.warn { color: #e6a23c; }
.stat .num.ok { color: #67c23a; }
.stat .lbl { color: #909399; font-size: 13px; margin-top: 2px; }
</style>