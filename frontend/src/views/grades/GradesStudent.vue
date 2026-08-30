<template>
  <div>
    <h2 style="display:flex;align-items:center;gap:12px">
      <el-button size="small" @click="goBack"><el-icon><ArrowLeft /></el-icon> 返回</el-button>
      <span>{{ stu?.name }} · 历次成绩分析</span>
      <el-button style="margin-left:auto" @click="downloadCard"><el-icon><Download /></el-icon> 导出成绩单(Excel)</el-button>
    </h2>

    <el-empty v-if="!data" description="加载中…" />
    <template v-else>
      <el-row :gutter="16" style="margin-top:14px">
        <el-col :span="8">
          <el-card><div ref="rankEl" style="height:260px"></div></el-card>
        </el-col>
        <el-col :span="8">
          <el-card><div ref="gradeRankEl" style="height:260px"></div></el-card>
        </el-col>
        <el-col :span="8">
          <el-card><div ref="totalEl" style="height:260px"></div></el-card>
        </el-col>
      </el-row>

      <el-card style="margin-top:16px">
        <template #header>
          <span>各科表现<span style="font-size:12px;color:#909399"> · 按各科班内名次与总分名次对比判断</span></span>
        </template>
        <div v-if="data.strengths.length || data.weaknesses.length" style="margin-bottom:12px">
          <el-tag type="success" style="margin-right:8px" v-for="s in data.strengths" :key="s">优势：{{ s }}</el-tag>
          <el-tag type="danger" style="margin-right:8px" v-for="w in data.weaknesses" :key="w">劣势：{{ w }}</el-tag>
          <div v-if="!data.strengths.length && !data.weaknesses.length" class="hint">各科排位较均衡，无明显优势/劣势科目</div>
        </div>
        <div ref="radarEl" style="height:300px"></div>
      </el-card>

      <el-card style="margin-top:16px">
        <template #header>历次考试明细</template>
        <el-table :data="data.series" border size="small">
          <el-table-column prop="exam_name" label="考试" min-width="130" />
          <el-table-column prop="total" label="总分" width="70" />
          <el-table-column label="班排名" width="70">
            <template #default="{ row }">{{ row.class_rank ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="级排名" width="70">
            <template #default="{ row }">{{ row.grade_rank ?? '-' }}</template>
          </el-table-column>
          <el-table-column v-for="sub in allSubjects" :key="sub" :label="sub" min-width="80">
            <template #default="{ row }">{{ row.scores?.[sub] ?? '-' }}<span class="subr" v-if="row.sub_ranks?.[sub]">({{ row.sub_ranks[sub] }})</span></template>
          </el-table-column>
        </el-table>
      </el-card>
    </template>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import api, { download } from '../../api'

const route = useRoute()
const router = useRouter()
const stuId = route.params.stuId

function goBack() {
  // 回到刚才那次考试的详情页（带 exam 参数）；没有则回成绩分析列表
  if (route.query.exam) {
    router.push({ path: '/grades', query: { exam: route.query.exam } })
  } else {
    router.push('/grades')
  }
}
const data = ref(null)
const stu = ref(null)
const allSubjects = ref([])
const rankEl = ref(null)
const gradeRankEl = ref(null)
const totalEl = ref(null)
const radarEl = ref(null)
let charts = []

function init(name) {
  const el = { rank: rankEl, gradeRank: gradeRankEl, total: totalEl, radar: radarEl }[name]
  if (!el?.value) return null
  const c = echarts.init(el.value)
  charts.push(c)
  return c
}

function rankOption(title, ranks, color, names) {
  const valid = ranks.filter(r => r != null)
  const maxR = Math.max(...valid, 1)
  return {
    title: { text: `${title}（第1名在最上＝进步）`, textStyle: { fontSize: 13 } },
    tooltip: { trigger: 'axis', valueFormatter: v => (v == null ? '-' : `第${v}名`) },
    grid: { left: 45, right: 20, top: 34, bottom: 30 },
    xAxis: { type: 'category', data: names },
    yAxis: { type: 'value', inverse: true, min: 1, max: maxR + 1 },
    series: [{ type: 'line', data: ranks, smooth: true, connectNulls: true,
               itemStyle: { color }, lineStyle: { width: 3, color } }],
  }
}

function render() {
  charts.forEach(c => c?.dispose()); charts = []
  if (!data.value) return
  nextTick(() => {
    const series = data.value.series
    const names = series.map(s => s.exam_name)
    // 班级排名折线：倒序，第1名在最上=进步
    const rankC = init('rank')
    if (rankC) {
      rankC.setOption(rankOption('班级排名变化', series.map(s => s.class_rank ?? null), '#f56c6c', names))
    }
    // 年级排名折线
    const gradeC = init('gradeRank')
    if (gradeC) {
      gradeC.setOption(rankOption('年级排名变化', series.map(s => s.grade_rank ?? null), '#9254de', names))
    }
    // 总分折线
    const totalC = init('total')
    if (totalC) {
      const totals = series.map(s => s.total ?? null)
      totalC.setOption({
        title: { text: '总分变化', textStyle: { fontSize: 13 } },
        tooltip: { trigger: 'axis' },
        grid: { left: 50, right: 20, top: 34, bottom: 30 },
        xAxis: { type: 'category', data: names },
        yAxis: { type: 'value' },
        series: [{ type: 'line', data: totals, smooth: true,
                   itemStyle: { color: '#409eff' }, lineStyle: { width: 3, color: '#409eff' },
                   areaStyle: { color: 'rgba(64,158,255,0.12)' } }],
      })
    }
    // 雷达：最近一次的各科分数
    const radarC = init('radar')
    if (radarC && series.length) {
      const last = series[series.length - 1].scores || {}
      const subs = Object.keys(last)
      allSubjects.value = subs
      radarC.setOption({
        title: { text: `${series[series.length-1].exam_name} 各科分数雷达`, textStyle: { fontSize: 13 } },
        tooltip: {},
        radar: { indicator: subs.map(s => ({ name: s, max: 150 })), radius: '65%' },
        series: [{ type: 'radar', data: [{ value: subs.map(s => last[s]), name: '分数' }],
                   areaStyle: { color: 'rgba(64,158,255,0.25)' } }],
      })
    }
  })
}
function onResize() { charts.forEach(c => c?.resize()) }

async function downloadCard() {
  try {
    await download(`/export/report-card/${stuId}`, '成绩单.xlsx')
    ElMessage.success('成绩单已导出，可打印发给家长')
  } catch (e) {
    ElMessage.error(e.message || '导出失败')
  }
}

onMounted(async () => {
  try {
    data.value = (await api.get(`/grades/student/${stuId}`)).data
    stu.value = data.value.student
    render()
  } catch (e) { /* axios 拦截 */ }
  window.addEventListener('resize', onResize)
})
onBeforeUnmount(() => { window.removeEventListener('resize', onResize); charts.forEach(c => c?.dispose()) })
</script>

<style scoped>
.hint { color: #909399; font-size: 13px; }
.subr { color: #909399; font-size: 11px; margin-left: 2px; }
</style>