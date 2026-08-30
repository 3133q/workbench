<template>
  <div>
    <h2 style="display:flex;justify-content:space-between;align-items:center">
      <span>班级日志</span>
      <span>
        <el-button type="primary" plain @click="$router.push('/report')"><el-icon><DataAnalysis /></el-icon> 统计报告</el-button>
        <el-button @click="exportRecords"><el-icon><Download /></el-icon> 导出记录</el-button>
        <el-button @click="exportBackup"><el-icon><FolderOpened /></el-icon> 备份数据</el-button>
      </span>
    </h2>
    <el-alert v-if="!hasClass" type="warning" :closable="false" show-icon style="max-width:760px"
              title="请先在「班级设置」里设置班主任班级。" />

    <el-card v-else style="margin-top:12px">
      <template #header>
        <div class="cal-head">
          <el-button @click="shift(-1)"><el-icon><ArrowLeft /></el-icon></el-button>
          <span class="cal-title">{{ year }}年{{ month }}月</span>
          <el-button @click="shift(1)"><el-icon><ArrowRight /></el-icon></el-button>
          <el-button size="small" @click="today">今天</el-button>
          <div style="margin-left:auto">
            <el-tag type="danger" effect="plain">● 有惩罚记录</el-tag>
            <el-tag type="success" effect="plain" style="margin-left:8px">● 有奖励记录</el-tag>
          </div>
        </div>
      </template>

      <div class="cal-grid">
        <div v-for="d in weekDays" :key="d" class="cal-cell weekday">{{ d }}</div>
      </div>
      <div class="cal-grid">
        <template v-for="slot in cells" :key="slot.key">
          <div
            class="cal-cell cal-day"
            :class="{ blank: !slot.inMonth, today: slot.today, selected: slot.selected }"
            @click="selectDay(slot.day)"
          >
            <div class="day-num">{{ slot.label }}</div>
            <div v-if="slot.inMonth" class="day-dots">
              <span class="dot-p" v-if="slot.info?.punish">罚 {{ slot.info.punish }}</span>
              <span class="dot-r" v-if="slot.info?.reward">奖 {{ slot.info.reward }}</span>
            </div>
          </div>
        </template>
      </div>
    </el-card>

    <el-card v-if="hasClass" style="margin-top:16px">
      <template #header>
        <div style="display:flex;align-items:center;justify-content:space-between">
          <span>{{ selectedDate }} 的记录（{{ records.length }} 条）</span>
          <el-button type="primary" @click="openAdd"><el-icon><Plus /></el-icon> 记一条</el-button>
        </div>
      </template>
      <el-empty v-if="records.length === 0" description="这一天还没有记录" :image-size="60" />
      <div v-else class="rec-list">
        <div v-for="r in records" :key="r.id" class="rec-item" :class="r.category_name === '请假' ? 'neutral' : r.kind">
          <span class="kind-tag" :class="r.category_name === '请假' ? 'neutral' : r.kind">{{ r.category_name === '请假' ? '中' : (r.kind === 'reward' ? '奖' : '罚') }}</span>
          <span class="stu">{{ r.student.seat_no }} {{ r.student.name }}</span>
          <el-tag size="small" effect="plain">{{ r.category_name }}</el-tag>
          <el-tag v-if="r.score" size="small" :type="r.score > 0 ? 'success' : 'danger'" effect="plain">
            {{ r.score > 0 ? '+' : '' }}{{ r.score }}分
          </el-tag>
          <span class="detail">{{ r.detail }}</span>
          <span class="action" v-if="r.action">→ {{ r.action }}</span>
          <el-tag size="small" :type="r.status === '已处理' ? 'success' : 'warning'">{{ r.status }}</el-tag>
          <span class="ops">
            <el-button size="small" text @click="notify(r)">复制通知</el-button>
            <el-button size="small" text @click="toggleStatus(r)">{{ r.status === '待处理' ? '标记已处理' : '标记待处理' }}</el-button>
            <el-button size="small" text @click="openEditPopup(r)">修改</el-button>
            <el-button size="small" text type="danger" @click="remove(r)">删除</el-button>
          </span>
        </div>
      </div>
    </el-card>

    <!-- 记一条 / 编辑 -->
    <el-dialog v-model="addVisible" :title="editId ? '修改记录' : '记录'"
               width="640px" @opened="focusName">
      <el-form label-width="90px">
        <el-form-item label="日期">
          <el-date-picker v-model="recDate" type="date" value-format="YYYY-MM-DD" format="YYYY-MM-DD" style="width:180px" />
        </el-form-item>
        <el-form-item :label="editId ? '学生' : '学生(可选多人)'">
          <el-select v-model="addStudents" :multiple="!editId" filterable style="width:100%" placeholder="搜索选学生">
            <el-option v-for="s in students" :key="s.id"
                       :label="`${s.seat_no} ${s.name}`" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="奖惩">
          <el-radio-group v-model="recKind" @change="recCategory = ''">
            <el-radio-button value="punish">惩罚</el-radio-button>
            <el-radio-button value="reward">奖励</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="类别">
          <el-select v-model="recCategory" filterable allow-create style="width:220px">
            <el-option-group v-for="g in groupedCats" :key="g.group" :label="g.group">
              <el-option v-for="c in g.items" :key="c.id" :label="c.name" :value="c.name" />
            </el-option-group>
          </el-select>
          <el-button size="small" style="margin-left:8px" @click="addCatVisible = true">自定义</el-button>
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="recDetail" type="textarea" :rows="2" placeholder="具体什么事" />
        </el-form-item>
        <el-form-item label="处理措施">
          <el-input v-model="recAction" placeholder="罚抄课文 / 叫家长 / 表扬…" />
          <div class="quick">
            <el-tag v-for="a in (recKind === 'punish' ? punishActions : rewardActions)" :key="a"
                    size="small" effect="plain" style="cursor:pointer;margin-right:6px"
                    @click="recAction = a">{{ a }}</el-tag>
          </div>
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="recStatus">
            <el-radio-button value="待处理">待处理</el-radio-button>
            <el-radio-button value="已处理">已处理</el-radio-button>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 自定义类别 -->
    <el-dialog v-model="addCatVisible" title="自定义类别" width="420px">
      <el-alert type="info" :closable="false" title="自定义类别只对你自己班生效，可随时删除。" style="margin-bottom:10px" />
      <el-form label-width="70px">
        <el-form-item label="分组"><el-select v-model="newCatGroup" style="width:100%">
          <el-option label="出勤" value="出勤" /><el-option label="行为" value="行为" />
          <el-option label="奖励" value="奖励" />
        </el-select></el-form-item>
        <el-form-item label="名称"><el-input v-model="newCatName" placeholder="如：未穿校服" /></el-form-item>
        <el-form-item label="操行分值">
          <el-input-number v-model="newCatScore" :min="-10" :max="10" />
          <span style="color:#909399;font-size:12px;margin-left:8px">惩罚填负数，奖励填正数</span>
        </el-form-item>
      </el-form>
      <div style="margin-bottom:10px">
        <div v-for="c in allCats" :key="c.id" style="display:flex;align-items:center;gap:6px;margin:3px 0">
          <el-tag size="small" :type="c.group === '奖励' ? 'success' : 'danger'" effect="plain">{{ c.group }}</el-tag>
          <span style="flex:1">{{ c.name }}</span>
          <el-input-number v-model="c.score" :min="-10" :max="10" size="small" style="width:110px" @change="saveCatScore(c)" />
        </div>
      </div>
      <template #footer>
        <el-button @click="addCatVisible = false">关闭</el-button>
        <el-button type="primary" @click="saveCat">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api, { download } from '../api'
import { getToken } from '../auth'

const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const hasClass = computed(() => !!me.value?.head_class?.id)

// 日历
const weekDays = ['日', '一', '二', '三', '四', '五', '六']
const cur = reactive({ y: 0, m: 0 })
const year = computed(() => cur.y)
const month = computed(() => cur.m)
const calInfo = ref({})
const selectedDate = ref('')

function nowYrMo() { const n = new Date(); cur.y = n.getFullYear(); cur.m = n.getMonth() + 1 }
function shift(d) {
  const total = cur.y * 12 + (cur.m - 1) + d
  cur.y = Math.floor(total / 12); cur.m = (total % 12) + 1
  loadCalendar()
}
function today() { nowYrMo(); selectedDate.value = dateStr(new Date()); loadCalendar(); loadRecords() }

function dateStr(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const cells = computed(() => {
  const first = new Date(cur.y, cur.m - 1, 1)
  const startWeekday = first.getDay()
  const daysInMonth = new Date(cur.y, cur.m, 0).getDate()
  const t = new Date()
  const todayStr = dateStr(t)
  const arr = []
  const before = startWeekday
  for (let i = before - 1; i >= 0; i--) {
    const d = new Date(cur.y, cur.m - 1, -i)
    arr.push({ key: 'b' + i, day: d, inMonth: false, label: d.getDate(), blank: true })
  }
  for (let d = 1; d <= daysInMonth; d++) {
    const dObj = new Date(cur.y, cur.m - 1, d)
    arr.push({ key: 'd' + d, day: dObj, inMonth: true, label: d,
      today: dateStr(dObj) === todayStr, selected: dateStr(dObj) === selectedDate.value,
      info: calInfo.value[dateStr(dObj)] })
  }
  return arr
})

async function loadCalendar() {
  try {
    const { data } = await api.get('/records/calendar', { params: { year: cur.y, month: cur.m } })
    calInfo.value = data
  } catch { /* 忽略 */ }
}
function selectDay(d) { selectedDate.value = dateStr(d); loadRecords() }
function loadRecords() {
  api.get('/records', { params: { record_date: selectedDate.value } })
    .then(r => records.value = r.data).catch(() => {})
}

// 记录列表
const records = ref([])
async function exportRecords() {
  try {
    await download('/export/records', '班级记录.xlsx')
    ElMessage.success('记录已导出')
  } catch (e) {
    ElMessage.error(e.message || '导出失败')
  }
}
async function exportBackup() {
  try {
    await download('/export/backup', 'backup.json')
    ElMessage.success('数据备份已下载，请妥善保存')
  } catch (e) {
    ElMessage.error(e.message || '备份失败')
  }
}

async function toggleStatus(r) {
  await api.put(`/records/${r.id}`, { status: r.status === '待处理' ? '已处理' : '待处理' })
  r.status = r.status === '待处理' ? '已处理' : '待处理'
}
async function remove(r) {
  try { await ElMessageBox.confirm('确定删除这条记录吗？将移入回收站。', '删除', { type: 'warning' }) } catch { return }
  await api.delete(`/records/${r.id}`)
  ElMessage.success('已移入回收站'); loadCalendar(); loadRecords()
}

function notify(r) {
  const text = r.category_name === '请假'
    ? `【${me.value?.head_class?.name || '班级'}·请假】${r.student.name}家长您好，${r.record_date} 您孩子请假${r.detail ? `（${r.detail}）` : ''}，请注意安全，返校后及时补课。`
    : r.kind === 'reward'
      ? `【${me.value?.head_class?.name || '班级'}·表扬】${r.student.name}家长您好，${r.record_date} 您孩子${r.category_name}${r.detail ? `（${r.detail}）` : ''}，特此向您报喜，请继续鼓励！`
      : `【${me.value?.head_class?.name || '班级'}·提醒】${r.student.name}家长您好，${r.record_date} 您孩子因${r.category_name}${r.detail ? `（${r.detail}）` : ''}被记录，${r.action ? `已按班规处理：${r.action}，` : ''}请您抽空与孩子沟通，共同教育，谢谢配合！`
  navigator.clipboard.writeText(text).then(() => ElMessage.success('家长通知已复制，可粘贴到微信发送'))
    .catch(() => ElMessage.warning('复制失败'))
}

// 记一条
const addVisible = ref(false)
const editId = ref(null)
const addStudents = ref([])
const recDate = ref('')
const recKind = ref('punish')
const recCategory = ref('')
const recDetail = ref('')
const recAction = ref('')
const recStatus = ref('待处理')
const students = ref([])
const allCats = ref([])
const punishActions = ref([])
const rewardActions = ref([])
const addCatVisible = ref(false)
const newCatGroup = ref('行为')
const newCatName = ref('')
const newCatScore = ref(0)
const saving = ref(false)

// 按奖惩过滤类别：惩罚 → 出勤/行为；奖励 → 奖励
const PUNISH_GROUPS = ['出勤', '行为']
const groupedCats = computed(() => {
  const want = recKind.value === 'reward' ? ['奖励'] : PUNISH_GROUPS
  const map = {}
  for (const c of allCats.value) {
    if (!want.includes(c.group)) continue
    (map[c.group] = map[c.group] || []).push(c)
  }
  return Object.entries(map).map(([group, items]) => ({ group, items }))
})
const customCats = computed(() => allCats.value.filter(c => c.custom))

async function loadStudents() {
  const { data } = await api.get('/students', { params: { size: 500, status: '在读' } })
  students.value = data.items
}
async function loadCatsAndActions() {
  try { allCats.value = (await api.get('/categories')).data } catch {}
  try {
    const d = (await api.get('/records/defaults')).data
    punishActions.value = d.punish_actions
    rewardActions.value = d.reward_actions
  } catch {}
}

function openAdd() {
  editId.value = null
  addStudents.value = []
  recDate.value = selectedDate.value || dateStr(new Date())
  recKind.value = 'punish'
  recCategory.value = ''
  recDetail.value = ''
  recAction.value = ''
  recStatus.value = '待处理'
  addVisible.value = true
}
function focusName() {}
function openEditPopup(r) {
  editId.value = r.id
  addStudents.value = [r.student.id]
  recDate.value = r.record_date
  recKind.value = r.kind
  recCategory.value = r.category_name
  recDetail.value = r.detail
  recAction.value = r.action
  recStatus.value = r.status
  addVisible.value = true
}
async function save() {
  if (!addStudents.value.length) return ElMessage.warning('请选择学生')
  if (!recCategory.value) return ElMessage.warning('请选择类别')
  saving.value = true
  try {
    if (editId.value) {
      await api.put(`/records/${editId.value}`, {
        record_date: recDate.value, kind: recKind.value, category_name: recCategory.value,
        detail: recDetail.value, action: recAction.value, status: recStatus.value,
      })
    } else {
      await api.post('/records', {
        student_ids: addStudents.value, record_date: recDate.value, kind: recKind.value,
        category_name: recCategory.value, detail: recDetail.value,
        action: recAction.value, status: recStatus.value,
      })
    }
    ElMessage.success('已保存')
    addVisible.value = false
    loadCalendar(); loadRecords()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally { saving.value = false }
}

async function saveCat() {
  if (!newCatName.value.trim()) return ElMessage.warning('请输入类别名')
  try {
    await api.post('/categories', { group: newCatGroup.value, name: newCatName.value.trim(), score: newCatScore.value })
    newCatName.value = ''
    newCatScore.value = 0
    await loadCatsAndActions()
    ElMessage.success('已添加')
  } catch (e) { ElMessage.error(e.response?.data?.detail || '添加失败') }
}

async function saveCatScore(c) {
  try {
    await api.put(`/categories/${c.id}`, { group: c.group, name: c.name, score: c.score })
    ElMessage.success(`「${c.name}」分值已更新为 ${c.score > 0 ? '+' : ''}${c.score}`)
  } catch (e) { ElMessage.error(e.response?.data?.detail || '更新失败') }
}
async function deleteCat(id) {
  try { await ElMessageBox.confirm('删除该自定义类别？', '删除', { type: 'warning' }) } catch { return }
  await api.delete(`/categories/${id}`)
  await loadCatsAndActions()
}

onMounted(async () => {
  nowYrMo()
  selectedDate.value = dateStr(new Date())
  // 实时拉取用户信息，避免旧缓存导致“未设置班级”误报
  const token = getToken()
  if (token) {
    try {
      const { data } = await api.get('/auth/me')
      me.value = data
      localStorage.setItem('user', JSON.stringify(data))
    } catch { /* 忽略 */ }
  }
  if (hasClass.value) {
    loadCalendar()
    loadRecords()
    loadStudents()
    loadCatsAndActions()
  }
})
</script>

<style scoped>
.cal-head { display: flex; align-items: center; gap: 10px; }
.cal-title { font-size: 18px; font-weight: 600; min-width: 110px; text-align: center; }
.cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; }
.cal-cell { border-radius: 6px; padding: 4px; }
.weekday { text-align: center; color: #909399; font-weight: 600; }
.cal-day { min-height: 54px; cursor: pointer; border: 1px solid #ebeef5; background: #fff; transition: all .15s; }
.cal-day:hover { border-color: #409eff; }
.cal-day.blank { background: #fafafa; cursor: default; border-color: transparent; }
.cal-day.today { border-color: #409eff; }
.cal-day.selected { background: #ecf5ff; }
.day-num { font-size: 14px; color: #606266; }
.today .day-num { color: #409eff; font-weight: 700; }
.day-dots { font-size: 11px; margin-top: 2px; display: flex; gap: 4px; flex-wrap: wrap; }
.dot-p { color: #f56c6c; }
.dot-r { color: #67c23a; }
.rec-list { display: flex; flex-direction: column; gap: 8px; }
.rec-item { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border-left: 4px solid #f56c6c; background: #fff; border-radius: 4px; }
.rec-item.reward { border-left-color: #67c23a; }
.rec-item.neutral { border-left-color: #909399; }
.kind-tag { width: 24px; height: 24px; border-radius: 50%; color: #fff; display: flex; align-items: center; justify-content: center; font-size: 13px; }
.rec-item.punish .kind-tag { background: #f56c6c; }
.rec-item.reward .kind-tag { background: #67c23a; }
.rec-item.neutral .kind-tag { background: #909399; }
.stu { font-weight: 600; min-width: 90px; }
.detail { color: #606266; flex: 1; }
.action { color: #e6a23c; }
.ops { margin-left: auto; white-space: nowrap; }
.quick { margin-top: 6px; }
</style>