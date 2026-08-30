<template>
  <div>
    <h2 style="display:flex;justify-content:space-between;align-items:center">
      <span>成绩分析</span>
      <span>
        <el-button type="warning" @click="openCompare" v-if="exams.length >= 2"><el-icon><DataAnalysis /></el-icon> 跨考试对比</el-button>
        <el-button v-if="isTeachMode" type="success" @click="openTeachCompare">
          <el-icon><TrendCharts /></el-icon> 与班主任班对比
        </el-button>
        <el-button v-if="!isTeachMode" @click="exportBackup"><el-icon><FolderOpened /></el-icon> 备份数据</el-button>
        <el-button type="primary" @click="openImport"><el-icon><Upload /></el-icon> 导入成绩</el-button>
      </span>
    </h2>

    <div v-if="classOptions.length" class="class-switch">
      <span class="cs-label">当前班级</span>
      <el-select v-model="activeClassId" style="width:300px" @change="onClassSwitch">
        <el-option v-for="opt in classOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
      </el-select>
      <span v-if="isTeachMode" class="cs-tip">
        任课班模式：只导入和分析你所教「{{ teachSubject || '未设科目' }}」这一科的成绩
      </span>
    </div>

    <el-alert v-if="!me.head_class && !me.teach_classes?.length" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级或任教班级。" />

    <template v-else>
      <el-card>
        <template #header>历次考试</template>
        <el-empty v-if="exams.length === 0" description="还没有导入过成绩，点右上角「导入成绩」" :image-size="80" />
        <div v-else class="exam-list">
          <div v-for="e in exams" :key="e.id" class="exam-item" @click="openExam(e)">
            <div class="ei-name">{{ e.name }}</div>
            <div class="ei-meta">
              <span>{{ e.exam_date || '—' }}</span>
              <span>{{ e.subjects.length }} 科</span>
              <span>{{ e.student_count }} 人</span>
            </div>
            <el-button v-if="!isTeachMode" size="small" text @click.stop="exportExam(e)">导出</el-button>
            <el-button size="small" text type="danger" style="margin-left:auto"
                       @click.stop="removeExam(e)">删除</el-button>
          </div>
        </div>
      </el-card>

      <!-- 当前考试的全班分析 -->
      <el-card v-if="examDetail" style="margin-top:16px">
        <template #header>
          <div style="display:flex;align-items:center;justify-content:space-between">
            <span>
              「{{ examDetail.name }}」全班分析
              <el-tag v-if="examDetail.mode === 'teach'" type="success" size="small" style="margin-left:8px">
                科目：{{ examDetail.teach_subject }}
              </el-tag>
            </span>
            <span>
              <el-button v-if="hasGradePool" size="small" type="primary" @click="openGradeCompare"><el-icon><DataAnalysis /></el-icon> 与年段对比</el-button>
              <el-button size="small" @click="examDetail = null">收起</el-button>
            </span>
          </div>
        </template>
        <el-row :gutter="16">
          <el-col :span="6"><div class="stat-card"><div class="num">{{ summary.avg_total }}</div>
            <div>平均分</div></div></el-col>
          <el-col :span="6"><div class="stat-card"><div class="num">{{ summary.max_total }}</div>
            <div>最高分</div></div></el-col>
          <el-col :span="6"><div class="stat-card"><div class="num">{{ summary.min_total }}</div>
            <div>最低分</div></div></el-col>
          <el-col :span="6"><div class="stat-card"><div class="num">{{ summary.pass_rate }}%</div>
            <div>及格率</div></div></el-col>
        </el-row>

        <el-alert v-if="!hasGradePool" type="info" :closable="false" show-icon style="margin-top:14px"
                  title="未检测到年段成绩：本次导入的只有本班数据，未显示年段均分对比。如需年段对比，请导入包含整个年段的成绩文件。" />
        <div v-if="hasGradePool" class="charts">
          <div ref="subjAvgEl" class="chart-box" style="height:280px"></div>
          <div ref="subjPassEl" class="chart-box" style="height:280px"></div>
        </div>

        <el-table :data="examDetail.detail" border size="small" style="margin-top:16px">
          <el-table-column prop="grade_rank" label="级排名" width="70" />
          <el-table-column prop="class_rank" label="班排名" width="70" />
          <el-table-column v-if="!isTeachMode" prop="seat_no" label="座号" width="60" />
          <el-table-column prop="name" label="姓名" width="100" fixed="left" />
          <el-table-column v-for="sub in examDetail.subjects" :key="sub" :prop="sub" :label="sub" min-width="70">
            <template #default="{ row }">{{ row.scores[sub] ?? '-' }}</template>
          </el-table-column>
          <el-table-column v-if="!isTeachMode" prop="total" label="总分" width="90" sortable />
          <el-table-column v-if="!isTeachMode" label="操作" width="90" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="goStudent(row)">分析</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </template>

    <!-- 导入向导 -->
    <el-dialog v-model="importVisible" title="导入成绩" width="820px" destroy-on-close>
      <div v-if="!impFile">
        <el-upload drag :auto-upload="false" :show-file-list="false" accept=".xlsx,.xls,.csv"
                   :on-change="onFile">
          <el-icon size="48"><UploadFilled /></el-icon>
          <div class="el-upload__text">把成绩文件拖到这里，或 <em>点击选择</em></div>
          <template #tip><div class="el-upload__tip">支持 xlsx / xls / csv，全年级或单班文件均可</div></template>
        </el-upload>
      </div>

      <div v-else v-loading="previewLoading">
        <div style="display:flex;gap:12px;align-items:center;margin-bottom:10px">
          <el-tag>{{ impFile.name }}</el-tag>
          <el-select v-if="impSheets.length > 1" v-model="impSheet" style="width:260px" @change="preview">
            <el-option v-for="(s,i) in impSheets" :key="i" :label="`${s}（第${i+1}表）`" :value="i" />
          </el-select>
          <el-button size="small" @click="resetPreview">重新选文件</el-button>
        </div>

        <el-form label-width="90px">
          <el-form-item label="考试名称" required>
            <el-input v-model="examName" placeholder="如：2026年1月期末" style="width:280px" />
          </el-form-item>
          <el-form-item label="考试日期">
            <el-date-picker v-model="examDate" type="date" value-format="YYYY-MM-DD" format="YYYY-MM-DD" />
          </el-form-item>
        </el-form>

        <el-alert type="info" :closable="false" style="margin-bottom:8px"
          title="「班级(筛选本班)」：仅当文件包含多个班（如全年级成绩）时选它，系统按班级列识别本班；若文件只含本班成绩，请保持默认（按姓名匹配）。" />
        <el-table :data="colRows" size="small" border max-height="240">
          <el-table-column label="文件列">
            <template #default="{ row }">{{ row.label || `(第${row.index+1}列)` }}</template>
          </el-table-column>
          <el-table-column label="对应字段">
            <template #default="{ row }">
              <el-select v-model="colMap[row.index]" filterable style="width:100%">
                <el-option label="(忽略)" value="" />
                <el-option label="姓名" value="name" />
                <el-option label="座号" value="seat_no" />
                <el-option label="总分" value="total" />
                <el-option label="班级(筛选本班)" value="class_" />
                <el-option label="排名(不导入,系统算)" value="sensor" />
                <el-option v-for="sub in knownSubjects" :key="'s'+sub" :label="`科目：${sub}`" :value="`subject:${sub}`" />
              </el-select>
            </template>
          </el-table-column>
        </el-table>

        <el-alert type="info" :closable="false" style="margin-top:10px"
          :title="`识别到 ${impRowCount} 行数据。全量导入用于算年级排名（含其他班学生的名次池），界面只显示本班。姓名/座号/科目列已智能识别。`" />
        <div style="margin-top:10px">
          <el-button type="primary" :loading="importing" @click="doImport">确认导入</el-button>
        </div>
      </div>
    </el-dialog>

    <!-- 跨考试对比 -->
    <el-dialog v-model="compareVisible" title="跨考试对比" width="900px" @opened="afterCompareOpen" destroy-on-close>
      <el-form inline>
        <el-form-item label="选择考试">
          <el-select v-model="compareExamIds" multiple style="width:420px" placeholder="勾选多场考试">
            <el-option v-for="e in exams" :key="e.id" :label="`${e.name}（${e.exam_date || '—'}）`" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="comparing" @click="loadCompare">对比</el-button>
        </el-form-item>
      </el-form>

      <div v-if="compareData">
        <el-alert type="info" :closable="false" style="margin-bottom:10px"
          :title="compareTitle" />

        <div ref="subjTrendEl" style="height:280px"></div>

        <el-row :gutter="12" style="margin-top:12px">
          <el-col :span="12"><el-card shadow="never"><div ref="classRankTrendEl" style="height:260px"></div></el-card></el-col>
          <el-col :span="12"><el-card shadow="never"><div ref="gradeRankTrendEl" style="height:260px"></div></el-card></el-col>
        </el-row>

        <el-row :gutter="12" style="margin-top:12px">
          <el-col :span="12">
            <el-card shadow="never">
              <template #header>班排升降·进步榜（名次上升最多）</template>
              <el-table :data="rankTops" size="small" border max-height="300">
                <el-table-column prop="name" label="姓名" width="80" />
                <el-table-column label="班排名变化" min-width="170">
                  <template #default="{ row }">{{ row.from }} → {{ row.to }} 名
                    <el-tag size="small" type="success" v-if="row.diff > 0">↑ {{ row.diff }} 名</el-tag>
                    <el-tag size="small" type="danger" v-else-if="row.diff < 0">↓ {{ -row.diff }} 名</el-tag>
                  </template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="12">
            <el-card shadow="never">
              <template #header>班排升降·退步榜（名次下降最多）</template>
              <el-table :data="rankBottoms" size="small" border max-height="300">
                <el-table-column prop="name" label="姓名" width="80" />
                <el-table-column label="班排名变化" min-width="170">
                  <template #default="{ row }">{{ row.from }} → {{ row.to }} 名
                    <el-tag size="small" type="danger" v-if="row.diff < 0">↓ {{ -row.diff }} 名</el-tag>
                  </template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
        </el-row>

        <el-table :data="compareData.rows" border size="small" style="margin-top:14px" max-height="420">
          <el-table-column prop="seat_no" label="座号" width="56" />
          <el-table-column prop="name" label="姓名" width="80" />
          <el-table-column v-for="ce in compareData.exams" :key="ce.id" :label="ce.name" min-width="150">
            <template #default="{ row }">
              <template v-if="row.exams.find(x => x.exam_id === ce.id).total != null">
                <div>{{ row.exams.find(x => x.exam_id === ce.id).total }} 分</div>
                <div class="cmp-sub">班{{ row.exams.find(x => x.exam_id === ce.id).class_rank ?? '-' }} / 级{{ row.exams.find(x => x.exam_id === ce.id).grade_rank ?? '-' }}</div>
              </template>
              <span v-else class="cmp-none">—</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>

    <!-- 本班 vs 年段 对比 -->
    <el-dialog v-model="gradeCmpVisible" :title="`「${examDetail?.name}」本班 vs 年段 对比分析`" width="820px">
      <div v-if="gradeCmpLoading" v-loading="true" style="height:180px"></div>
      <template v-else-if="gradeCmp">
        <div class="stat-card" style="margin-bottom:12px">{{ gradeCmp.conclusions.overall }}</div>

        <el-alert v-if="gradeCmp.grade.count" type="info" :closable="false" style="margin-bottom:10px"
                  :title="`参考人数：本班 ${gradeCmp.class.count} 人 · 年段 ${gradeCmp.grade.count} 人`" />

        <el-table :data="gradeCmp.rows" border size="small" max-height="360">
          <el-table-column prop="subject" label="科目" width="90" />
          <el-table-column label="班平均" width="90"><template #default="{ row }">{{ row.class_avg ?? '-' }}</template></el-table-column>
          <el-table-column label="年段平均" width="90"><template #default="{ row }">{{ row.grade_avg ?? '-' }}</template></el-table-column>
          <el-table-column label="差值" width="90">
            <template #default="{ row }">
              <el-tag v-if="row.diffAvg != null" size="small" :type="row.diffAvg > 0 ? 'success' : 'danger'">
                {{ row.diffAvg > 0 ? '+' : '' }}{{ row.diffAvg }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="班及格%" width="90"><template #default="{ row }">{{ row.class_pass ?? '-' }}</template></el-table-column>
          <el-table-column label="年段及格%" width="100"><template #default="{ row }">{{ row.grade_pass ?? '-' }}</template></el-table-column>
          <el-table-column label="结论" min-width="160">
            <template #default="{ row }"><span :style="{ color: row.verdict === '强' ? '#67c23a' : row.verdict === '弱' ? '#f56c6c' : '#909399' }">{{ row.verdict }}</span></template>
          </el-table-column>
        </el-table>

        <div v-for="c in gradeCmp.conclusions.list" :key="c" class="concl">• {{ c }}</div>
      </template>
      <template #footer>
        <el-button @click="gradeCmpVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 班主任班 vs 任课班 科目对比 -->
    <el-dialog v-model="teachCmpVisible" width="1060px" destroy-on-close
               @opened="renderTeachCmpCharts"
               :title="teachCmpData ? `「${teachCmpData.subject}」班主任班 vs 任课班 对比` : '与班主任班对比'">
      <div v-if="teachCmpLoading" v-loading="true" style="height:200px"></div>
      <template v-else-if="teachCmpData">
        <el-alert v-if="!teachCmpData.pairs.length" type="warning" :closable="false" show-icon
                  title="没有找到可配对的考试：请确认两个班导入时的考试名称一致（比如都叫「月考」），且班主任班的考试包含这一科。" />
        <template v-else>
          <div ref="teachCmpAvgEl" style="height:280px"></div>
          <div ref="teachCmpPassEl" style="height:240px;margin-top:10px"></div>
          <el-table :data="teachCmpRows" border size="small" style="margin-top:14px">
            <el-table-column prop="name" label="考试" width="150" />
            <el-table-column prop="exam_date" label="日期" width="110" />
            <el-table-column label="班主任班均分" width="110">
              <template #default="{ row }">{{ row.head?.avg ?? '-' }}</template>
            </el-table-column>
            <el-table-column label="任课班均分" width="110">
              <template #default="{ row }">{{ row.teach?.avg ?? '-' }}</template>
            </el-table-column>
            <el-table-column label="差值" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.diff != null" size="small" :type="row.diff >= 0 ? 'success' : 'danger'">
                  {{ row.diff > 0 ? '+' : '' }}{{ row.diff }}
                </el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="班主任班最高/最低" width="130">
              <template #default="{ row }">{{ row.head ? `${row.head.max} / ${row.head.min}` : '-' }}</template>
            </el-table-column>
            <el-table-column label="任课班最高/最低" width="130">
              <template #default="{ row }">{{ row.teach ? `${row.teach.max} / ${row.teach.min}` : '-' }}</template>
            </el-table-column>
            <el-table-column label="班主任班及格%" width="120">
              <template #default="{ row }">{{ row.head?.pass_rate ?? '-' }}</template>
            </el-table-column>
            <el-table-column label="任课班及格%" width="110">
              <template #default="{ row }">{{ row.teach?.pass_rate ?? '-' }}</template>
            </el-table-column>
          </el-table>
        </template>
      </template>
      <template #footer>
        <el-button @click="teachCmpVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, computed, ref, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as echarts from 'echarts'
import api, { download } from '../../api'

const route = useRoute()
const router = useRouter()

const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const exams = ref([])

// —— 班级切换：'head'=班主任班，数字=任课班 ——
const activeClassId = ref('head')
const classOptions = computed(() => {
  const opts = []
  if (me.value?.head_class) opts.push({ value: 'head', label: `班主任班：${me.value.head_class.name}` })
  for (const c of me.value?.teach_classes || []) {
    opts.push({ value: String(c.id), label: `任课：${c.name}${c.subject ? `（${c.subject}）` : ''}` })
  }
  return opts
})
const isTeachMode = computed(() => activeClassId.value !== 'head' && !!activeClassId.value)
const teachSubject = computed(() =>
  (me.value?.teach_classes || []).find(c => String(c.id) === activeClassId.value)?.subject || '')
const classParams = computed(() => isTeachMode.value ? { class_id: activeClassId.value } : {})

async function onClassSwitch() {
  examDetail.value = null
  compareData.value = null
  teachCmpData.value = null
  router.replace({ query: {} })
  await loadExams()
}

const examDetail = ref(null)
// 是否识别到年段成绩（导入的文件包含其他班的数据，年段均分才有意义）
const hasGradePool = computed(() => !!examDetail.value?.has_grade_pool)
const summary = computed(() => (examDetail.value?.summary) || { avg_total: 0, max_total: 0, min_total: 0, pass_rate: 0, subject_avg: {}, subject_pass: {} })
const compareTitle = computed(() => compareData.value ? '比较的考试：' + compareData.value.exams.map(e => e.name).join('、') : '')

const subjAvgEl = ref(null)
const subjPassEl = ref(null)
let charts = []

async function loadExams() {
  try { exams.value = (await api.get('/grades/exams', { params: classParams.value })).data } catch {}
}

function renderCharts() {
  charts.forEach(c => c?.dispose()); charts = []
  if (!examDetail.value) return
  nextTick(() => {
    const subs = examDetail.value.subjects
    const grade = examDetail.value.grade || {}
    const gsub = grade.subject_avg || {}
    const gpass = grade.subject_pass || {}
    const avg = subs.map(s => summary.value.subject_avg[s] ?? 0)
    const pass = subs.map(s => summary.value.subject_pass[s] ?? 0)
    const gAvg = subs.map(s => gsub[s] ?? 0)
    const gPass = subs.map(s => gpass[s] ?? 0)
    const seriesBar = (name, color) => ({ type: 'bar', name, barWidth: 20, itemStyle: { color } })
    if (subjAvgEl.value) {
      const c = echarts.init(subjAvgEl.value)
      c.setOption({
        title: { text: '各科平均分（班均 vs 年段均）', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { top: 24, data: ['班均', '年段均'] },
        grid: { left: 40, right: 20, top: 56, bottom: 30 },
        xAxis: { type: 'category', data: subs },
        yAxis: { type: 'value' },
        series: [
          { ...seriesBar('班均', '#409eff'), data: avg },
          { ...seriesBar('年段均', '#f56c6c'), data: gAvg, },
        ],
      })
      charts.push(c)
    }
    if (subjPassEl.value) {
      const c = echarts.init(subjPassEl.value)
      c.setOption({
        title: { text: '各科及格率% (班 vs 年段)', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => v + '%' },
        legend: { top: 24, data: ['班及格', '年段及格'] },
        grid: { left: 40, right: 20, top: 56, bottom: 30 },
        xAxis: { type: 'category', data: subs },
        yAxis: { type: 'value', max: 100 },
        series: [
          { ...seriesBar('班及格', '#67c23a'), data: pass },
          { ...seriesBar('年段及格', '#e6a23c'), data: gPass },
        ],
      })
      charts.push(c)
    }
  })
}
function onResize() {
  charts.forEach(c => c?.resize())
  teachCmpCharts.forEach(c => c?.resize())
}

async function openExam(e) {
  try {
    examDetail.value = (await api.get(`/grades/exam/${e.id}`, { params: classParams.value })).data
    renderCharts()
    // 把当前考试记在 URL 上：刷新/返回后仍回到该考试详情
    router.replace({ query: { ...route.query, exam: e.id } })
  } catch (err) { ElMessage.error(err.response?.data?.detail || '加载失败') }
}

async function loadExamFromQuery() {
  const eid = route.query.exam
  if (!eid || examDetail.value) return
  const e = exams.value.find(x => String(x.id) === String(eid))
  if (e) await openExam(e)
}
async function exportExam(e) {
  try {
    await download(`/export/exam/${e.id}`, `${e.name}.xlsx`)
    ElMessage.success('成绩已导出')
  } catch (err) {
    ElMessage.error(err.message || '导出失败')
  }
}
async function exportBackup() {
  try {
    await download('/export/backup', 'backup.json')
    ElMessage.success('数据备份已下载，请妥善保存')
  } catch (err) {
    ElMessage.error(err.message || '备份失败')
  }
}
async function removeExam(e) {
  try { await ElMessageBox.confirm(`删除考试「${e.name}」及其全部成绩？`, '删除', { type: 'warning' }) } catch { return }
  await api.post(`/grades/exams/${e.id}/delete`, null, { params: classParams.value })
  ElMessage.success('已删除')
  if (examDetail.value?.id === e.id) {
    examDetail.value = null
    router.replace({ query: {} })
  }
  loadExams()
}

// 导入
const importVisible = ref(false)
const impFile = ref(null)
const impSheets = ref([])
const impSheet = ref(0)
const impRowCount = ref(0)
const previewLoading = ref(false)
const colRows = ref([])
const colMap = ref({})
const knownSubjects = ref([])
const examName = ref('')
const examDate = ref('')
const importing = ref(false)

function openImport() {
  importVisible.value = true
  impFile.value = null
  api.get('/grades/subjects').then(r => knownSubjects.value = r.data).catch(() => {})
}
async function onFile(upload) {
  impFile.value = upload.raw
  impSheet.value = 0
  await preview()
}
function resetPreview() { impFile.value = null; colRows.value = []; }
async function preview() {
  previewLoading.value = true
  try {
    const fd = new FormData()
    fd.append('file', impFile.value)
    fd.append('sheet_index', String(impSheet.value))
    fd.append('class_id', isTeachMode.value ? activeClassId.value : '0')
    const { data } = await api.post('/grades/preview', fd)
    impSheets.value = data.sheets
    impRowCount.value = data.row_count
    colRows.value = data.columns
    colMap.value = {}
    // 智能默认：科目列（subject:语文）原样保留；其余用第一个候选；总分兜底
    data.columns.forEach(c => {
      if (c.fields[0] && c.fields[0].startsWith('subject:')) colMap.value[c.index] = c.fields[0]
      else if (c.fields[0]) colMap.value[c.index] = c.fields[0]
      else if (c.label && c.label === '总分') colMap.value[c.index] = 'total'
    })
    // 任课班模式：只导入所教科目的分数，总分和其他科目忽略
    if (isTeachMode.value && teachSubject.value) {
      const sub = teachSubject.value
      const m = {}
      data.columns.forEach(c => {
        const f0 = c.fields[0] || ''
        const label = c.label || ''
        if (f0 === 'name') m[c.index] = 'name'
        else if (f0 === 'class_') m[c.index] = 'class_'
        else if (f0 === `subject:${sub}` || label === sub ||
                 (f0.startsWith('subject:') && (label.includes(sub) || sub.includes(label)))) {
          m[c.index] = `subject:${sub}`
        }
      })
      if (!Object.values(m).includes(`subject:${sub}`)) {
        ElMessage.warning(`没有自动识别到「${sub}」列，请在下方下拉里手动选择「科目：${sub}」`)
      }
      colMap.value = m
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '解析失败')
    resetPreview()
  } finally { previewLoading.value = false }
}
async function doImport() {
  if (!examName.value.trim()) return ElMessage.warning('请填写考试名称')
  importing.value = true
  try {
    const fd = new FormData()
    fd.append('file', impFile.value)
    fd.append('sheet_index', String(impSheet.value))
    fd.append('mapping', JSON.stringify(colMap.value))
    fd.append('exam_name', examName.value.trim())
    fd.append('exam_date', examDate.value || '')
    fd.append('class_id', isTeachMode.value ? activeClassId.value : '0')
    const { data } = await api.post('/grades/import', fd)
    ElMessage.success(`导入完成：${data.imported} 名学生，${data.subjects.length} 科`)
    importVisible.value = false
    examName.value = ''
    impFile.value = null
    loadExams()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '导入失败')
  } finally { importing.value = false }
}

// 跨考试对比
const compareVisible = ref(false)
const compareExamIds = ref([])
const comparing = ref(false)
const compareData = ref(null)
const subjTrendEl = ref(null)
const classRankTrendEl = ref(null)
const gradeRankTrendEl = ref(null)
let trendChart = null
let rankCharts = []

const rankTops = computed(() => rankChange().filter(c => c.diff > 0).sort((a, b) => b.diff - a.diff))
const rankBottoms = computed(() => rankChange().filter(c => c.diff < 0).sort((a, b) => a.diff - b.diff))

function rankChange() {
  const rows = compareData.value?.rows || []
  const list = rows.map(r => {
    const cs = r.exams.map(x => x.class_rank).filter(v => v != null)
    if (!cs.length || cs.length < 2) return null
    const from = cs[0], to = cs[cs.length - 1]
    return { name: r.name, seat_no: r.seat_no, from, to, diff: to - from }
  }).filter(Boolean)
  return list
}

function renderRankTrend() {
  rankCharts.forEach(c => { try { c.dispose() } catch {} })
  rankCharts = []
  if (!compareData.value) return
  const exams = compareData.value.exams.map(e => e.name)
  const draw = (key, title, color) => {
    const el = key === 'class' ? classRankTrendEl.value : gradeRankTrendEl.value
    if (!el) return
    const c = echarts.init(el)
    // 每个学生一条线 → 班级平均排名更直观；missing 跳过
    const perStu = compareData.value.rows.map(row => row.exams.map(x => x[key + '_rank']))
    const avgSeries = exams.map((_, idx) => {
      const vals = perStu.map(row => row[idx]).filter(v => v != null)
      return vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0
    })
    const maxRank = Math.max( ...avgSeries.filter(v => v > 0), 1)
    c.setOption({
      title: { text: `${key === 'class' ? '班级平均' : '年级平均'}排名走势（数值越小名次越靠前）`, textStyle: { fontSize: 13 } },
      tooltip: { trigger: 'axis', valueFormatter: v => (v && v > 0 ? `第${v}名` : '-') },
      grid: { left: 45, right: 20, top: 34, bottom: 30 },
      xAxis: { type: 'category', data: exams },
      yAxis: { type: 'value', inverse: true, min: 1, max: maxRank + 1 },
      series: [{ type: 'line', smooth: true, data: avgSeries,
                 itemStyle: { color }, lineStyle: { width: 3, color } }],
    })
    rankCharts.push(c)
  }
  draw('class', '班级平均排名走势', '#409eff')
  draw('grade', '年级平均排名走势', '#9254de')
}

function openCompare() {
  compareVisible.value = true
  compareData.value = null
  compareExamIds.value = []
}
async function afterCompareOpen() {
  await nextTick()
  if (compareVisible.value && subjTrendEl.value) {
    try { trendChart = echarts.init(subjTrendEl.value) } catch {}
  }
}
async function loadCompare() {
  if (compareExamIds.value.length < 2) return ElMessage.warning('请勾选至少两场考试')
  comparing.value = true
  try {
    const { data } = await api.get('/grades/compare', { params: { eids: compareExamIds.value.join(','), ...classParams.value } })
    compareData.value = data
    await nextTick()
    await afterCompareOpen()
    renderTrend()
    renderRankTrend()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '对比失败')
  } finally {
    comparing.value = false
  }
}
function renderTrend() {
  if (!trendChart || !compareData.value) return
  const exams = compareData.value.exams.map(e => e.name)
  const subs = compareData.value.subjects
  const series = subs.map(s => ({
    name: s, type: 'line', smooth: true,
    data: compareData.value.subject_trend[s],
  }))
  trendChart.setOption({
    title: { text: '各科平均分走势', textStyle: { fontSize: 14 } },
    legend: { top: 24 },
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 56, bottom: 30 },
    xAxis: { type: 'category', data: exams },
    yAxis: { type: 'value' },
    series,
  }, true)
}

// 本班 vs 年段 对比分析
const gradeCmpVisible = ref(false)
const gradeCmpLoading = ref(false)
const gradeCmp = computed(() => {
  const e = examDetail.value
  if (!e || !e.grade || !e.grade.count) return null
  const cls = e.summary
  const grd = e.grade
  const rows = e.subjects.map(sub => {
    const ca = cls.subject_avg?.[sub]
    const ga = grd.subject_avg?.[sub]
    const cp = cls.subject_pass?.[sub]
    const gp = grd.subject_pass?.[sub]
    const diffAvg = (ca != null && ga != null) ? Math.round((ca - ga) * 10) / 10 : null
    let verdict = '相当'
    if (diffAvg != null && ga != null) {
      if (diffAvg >= 3 && ga !== 0) verdict = '强'
      else if (diffAvg <= -3) verdict = '弱'
    }
    return { subject: sub, class_avg: ca, grade_avg: ga, diffAvg,
             class_pass: cp, grade_pass: gp, verdict }
  })
  // 结论列表
  const list = []
  const dTotal = cls.avg_total - grd.avg_total
  list.push(`总分平均：本班 ${cls.avg_total} 分 vs 年段 ${grd.avg_total} 分（${dTotal > 0 ? '高出' + Math.abs(dTotal) + '分' : dTotal < 0 ? '低' + Math.abs(dTotal) + '分' : '持平'}）。`)
  list.push(`及格率：本班 ${cls.pass_rate}% vs 年段 ${grd.pass_rate}%。`)
  const strong = rows.filter(r => r.verdict === '强')
  const weak = rows.filter(r => r.verdict === '弱')
  if (strong.length) list.push(`相对年段的优势科目：${strong.map(r => r.subject).join('、')}，平均分高出年段 3 分以上，可保持并作示范。`)
  if (weak.length) list.push(`需重点提升的科目：${weak.map(r => r.subject).join('、')}，平均分低于年段 3 分以上，建议加强训练。`)
  if (!strong.length && !weak.length) list.push('各科平均分与年段基本持平，总体稳定。')
  const overall = dTotal > 1 ? `本班整体略高于年段平均水平 ✓` : (dTotal < -1 ? `本班整体略低于年段平均水平，需关注` : `本班整体与年段水平相当`)
  return { class: { count: e.student_count }, grade: { count: grd.count },
           rows, conclusions: { list, overall } }
})
function openGradeCompare() {
  gradeCmpVisible.value = true
  gradeCmpLoading.value = true
  // 数据已在 examDetail 内，稍等 computed 刷新
  setTimeout(() => { gradeCmpLoading.value = false }, 100)
}

// 班主任班 vs 任课班 对比
const teachCmpVisible = ref(false)
const teachCmpLoading = ref(false)
const teachCmpData = ref(null)
const teachCmpAvgEl = ref(null)
const teachCmpPassEl = ref(null)
let teachCmpCharts = []

const teachCmpRows = computed(() => (teachCmpData.value?.pairs || []).map(p => ({
  ...p,
  diff: (p.head?.avg != null && p.teach?.avg != null)
    ? Math.round((p.head.avg - p.teach.avg) * 10) / 10 : null,
})))

async function openTeachCompare() {
  teachCmpVisible.value = true
  teachCmpLoading.value = true
  teachCmpData.value = null
  try {
    const { data } = await api.get('/grades/teach-compare', { params: { class_id: activeClassId.value } })
    teachCmpData.value = data
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '对比失败')
    teachCmpVisible.value = false
  } finally {
    // 必须先关 loading 让图表 DOM 挂载，再等一帧渲染，否则 ref 为空画不出来
    teachCmpLoading.value = false
    await nextTick()
    renderTeachCmpCharts()
  }
}

function renderTeachCmpCharts() {
  teachCmpCharts.forEach(c => { try { c.dispose() } catch {} })
  teachCmpCharts = []
  const d = teachCmpData.value
  if (!d || !d.pairs.length) return
  const names = d.pairs.map(p => p.name)
  const mkChart = (el, title, max, headData, teachData) => {
    if (!el) return
    const c = echarts.init(el)
    c.setOption({
      title: { text: title, textStyle: { fontSize: 13 } },
      tooltip: { trigger: 'axis' },
      legend: { top: 24, data: [d.head_class, d.teach_class] },
      grid: { left: 45, right: 20, top: 56, bottom: 30 },
      xAxis: { type: 'category', data: names },
      yAxis: { type: 'value', scale: true, ...(max ? { max } : {}) },
      series: [
        { name: d.head_class, type: 'line', smooth: true, data: headData,
          itemStyle: { color: '#409eff' }, lineStyle: { width: 3, color: '#409eff' } },
        { name: d.teach_class, type: 'line', smooth: true, data: teachData,
          itemStyle: { color: '#67c23a' }, lineStyle: { width: 3, color: '#67c23a' } },
      ],
    })
    teachCmpCharts.push(c)
  }
  mkChart(teachCmpAvgEl.value, `「${d.subject}」平均分走势`, 0,
    d.pairs.map(p => p.head?.avg ?? null), d.pairs.map(p => p.teach?.avg ?? null))
  mkChart(teachCmpPassEl.value, `「${d.subject}」及格率% 走势`, 100,
    d.pairs.map(p => p.head?.pass_rate ?? null), d.pairs.map(p => p.teach?.pass_rate ?? null))
}

async function refreshMe() {
  try {
    const { data } = await api.get('/auth/me')
    me.value = data
    localStorage.setItem('user', JSON.stringify(data))
  } catch { /* 忽略 */ }
}
function goStudent(row) {
  // 带上当前考试 id，返回时能回到该考试详情
  router.push({ path: `/grades/student/${row.student_id}`, query: { exam: route.query.exam || '' } })
}
onMounted(async () => {
  await refreshMe()
  if (!me.value?.head_class && me.value?.teach_classes?.length) {
    activeClassId.value = String(me.value.teach_classes[0].id)
  }
  await loadExams()
  window.addEventListener('resize', onResize)
  loadExamFromQuery()
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  charts.forEach(c => c?.dispose())
  trendChart?.dispose()
  rankCharts.forEach(c => { try { c.dispose() } catch {} })
  teachCmpCharts.forEach(c => { try { c.dispose() } catch {} })
})
</script>

<style scoped>
.class-switch { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.cs-label { color: #606266; font-size: 14px; }
.cs-tip { color: #909399; font-size: 13px; }
.exam-list { display: flex; flex-direction: column; gap: 8px; }
.exam-item { display: flex; align-items: center; gap: 16px; padding: 10px 14px; border: 1px solid #ebeef5; border-radius: 6px; cursor: pointer; }
.exam-item:hover { border-color: #409eff; background: #f5faff; }
.ei-name { font-weight: 600; }
.ei-meta { color: #909399; display: flex; gap: 12px; }
.stat-card { text-align: center; padding: 12px 0; border: 1px solid #ebeef5; border-radius: 6px; }
.stat-card .num { font-size: 26px; font-weight: 700; color: #409eff; }
.charts { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 16px; }
.chart-box { flex: 1; min-width: 320px; }
.cmp-sub { color: #909399; font-size: 12px; }
.cmp-none { color: #c0c4cc; }
.concl { color: #606266; padding: 2px 0; }
</style>