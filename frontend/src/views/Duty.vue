<template>
  <div>
    <h2 style="display:flex;align-items:center;justify-content:space-between">
      <span>值日表{{ clsName ? `（${clsName}）` : '' }}</span>
      <span>
        <el-button type="primary" @click="openImport"><el-icon><Upload /></el-icon> 导入初始名单</el-button>
        <el-button @click="copyText"><el-icon><CopyDocument /></el-icon> 复制排班</el-button>
        <el-button @click="print"><el-icon><Printer /></el-icon> 打印</el-button>
      </span>
    </h2>

    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <el-card style="margin-bottom:12px">
        <template #header><b>值日设置</b> · 每天可分多种值日（打扫卫生区 / 打扫教室 / 班干部值日…），人数可各自调整</template>
        <el-form inline>
          <el-form-item label="每周几天">
            <el-input-number v-model="days" :min="1" :max="7" @change="regenerate" />
          </el-form-item>
          <el-form-item label="显示周数">
            <el-input-number v-model="weeks" :min="1" :max="12" @change="regenerate" />
          </el-form-item>
          <el-form-item label="参与学生">
            <el-select v-model="poolIds" multiple filterable style="width:320px" placeholder="不选则全班参与" @clear="regenerate" @remove-tag="regenerate" @change="regenerate">
              <el-option v-for="s in students" :key="s.id" :label="`${s.seat_no} ${s.name}`" :value="s.id" />
            </el-select>
            <el-button size="small" style="margin-left:8px" @click="clearPool">清空选择（全班）</el-button>
          </el-form-item>
        </el-form>

        <div class="type-list">
          <div v-for="(t, ti) in types" :key="t.id" class="type-item">
            <el-input v-model="t.name" size="small" style="width:160px" @change="save" placeholder="值日类型" />
            <span style="color:#909399;font-size:13px;margin-left:6px">人数</span>
            <el-input-number v-model="t.count" :min="1" :max="20" size="small" style="width:120px" @change="regenerate" />
            <el-button size="small" text type="danger" @click="removeType(ti)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
          <el-button size="small" @click="addType">
            <el-icon><Plus /></el-icon> 添加值日类型
          </el-button>
          <el-button type="primary" size="small" style="margin-left:8px" @click="regenerate">
            <el-icon><RefreshRight /></el-icon> 重新排班
          </el-button>
        </div>
        <el-alert type="info" :closable="false" style="margin-top:10px"
                  title="拖动两个气泡即可互换值日位置；鼠标悬停到某个位置可换人/删除（可临时加入班里任意学生）。" />
      </el-card>

      <div class="week-switch">
        <el-button-group>
          <el-button v-for="w in weeks" :key="w" :type="weekIdx + 1 === w ? 'primary' : ''" @click="weekIdx = w - 1">
            第{{ w }}周
          </el-button>
        </el-button-group>
      </div>

      <div class="duty-week">
        <el-row :gutter="12">
          <el-col v-for="(day, di) in currentWeek" :key="di" :span="Math.floor(24 / Math.max(days, 1))">
            <el-card class="duty-day">
              <template #header><span class="day-name">{{ WEEK_NAMES[di] }}</span></template>
              <div v-if="!types.length" style="color:#909399;font-size:13px">请先添加值日类型</div>
              <div v-for="(t, ti) in types" :key="t.id" class="duty-type">
                <div class="type-cap" :style="{ background: typeColor(ti, t) }">{{ t.name }}（{{ t.count }}人）</div>
                <div class="bubbles">
                  <div
                    v-for="(stu, si) in day[ti]"
                    :key="`${stu?.id || 'e'}-${si}`"
                    class="bubble-wrap"
                    :data-ti="ti"
                    :data-si="si"
                    @dragover.prevent
                    @drop.prevent="onDrop($event, di, ti, si)"
                  >
                    <div
                      class="stu-bubble"
                      :class="{ empty: !stu }"
                      :draggable="!!stu"
                      @dragstart="onDragStart($event, stu, di, ti, si)"
                    >
                      {{ stu ? stu.name : '空' }}
                    </div>
                    <div class="bubble-ops">
                      <el-button size="small" circle text type="primary" title="换人" @click="openEdit(di, ti, si)">
                        <el-icon><Edit /></el-icon>
                      </el-button>
                      <el-button v-if="stu" size="small" circle text type="danger" title="删除" @click="removeSlot(di, ti, si)">
                        <el-icon><Delete /></el-icon>
                      </el-button>
                    </div>
                  </div>
                </div>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>
      <el-empty v-if="students.length === 0" description="班级还没有学生，先去学生资料导入名单" />
    </template>

    <!-- 导入初始名单 -->
    <el-dialog v-model="importVisible" title="导入初始值日名单" width="520px" @open="initImport">
      <p style="color:#606266;margin-bottom:10px">可在此一次性选择参与值日的学生（全班或其中一部分），选好后点确定重新排班；也可在左侧下拉框单独增删，不选默认全班参与。</p>
      <el-select v-model="importIds" multiple filterable style="width:100%" placeholder="搜索并选择学生">
        <el-option v-for="s in students" :key="s.id" :label="`${s.seat_no} ${s.name}`" :value="s.id" />
      </el-select>
      <el-checkbox v-model="allActive" style="margin-top:10px" @change="toggleAll">全选全班</el-checkbox>
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button type="primary" @click="applyImport">确定并重新排班</el-button>
      </template>
    </el-dialog>

    <!-- 单格换人 -->
    <el-dialog v-model="editVisible" :title="editCell?.stu ? '更换此位置的人' : '在此位置放学生'" width="460px">
      <el-select v-model="editPick" filterable style="width:100%" placeholder="选择一位学生（可搜姓名/座号）">
        <el-option v-for="s in students" :key="s.id" :label="`${s.seat_no} ${s.name}`" :value="s.id" />
      </el-select>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="applyEdit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const WEEK_NAMES = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const TYPE_COLORS = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#9254de', '#13c2c2', '#eb2f96', '#fa8c16']
const me = ref(null)
const clsName = ref('')
const clsId = ref(null)
const students = ref([])
const days = ref(5)
const weeks = ref(4)
const poolIds = ref([])
const types = ref([{ name: '打扫卫生区', count: 4 }, { name: '打扫教室', count: 3 }, { name: '班干部值日', count: 2 }])
const weeksData = ref([])
const weekIdx = ref(0)
let tIdSeed = 3

const importVisible = ref(false)
const importIds = ref([])
const allActive = ref(false)
const editVisible = ref(false)
const editCell = ref(null)   // { d, ti, si, stu }
const editPick = ref(null)

const currentWeek = computed(() => weeksData.value[weekIdx.value] || [])

function typeColor(ti, t) {
  return TYPE_COLORS[ti % TYPE_COLORS.length]
}

function storageKey() {
  return clsId.value ? `duty_${clsId.value}` : 'duty'
}

function poolStudents() {
  if (poolIds.value.length) return students.value.filter(s => poolIds.value.includes(s.id))
  return students.value
}

function addType() {
  types.value.push({ id: ++tIdSeed, name: `值日${types.value.length + 1}`, count: 2 })
  regenerate()
}
function removeType(ti) {
  const t = types.value[ti]
  ElMessageBox.confirm(`删除值日类型「${t.name}」？`, '删除').then(() => {
    types.value.splice(ti, 1)
    regenerate()
  }).catch(() => {})
}
function save() { persist() }
function clearPool() { poolIds.value = []; regenerate() }

// 排班：每个类型各自从名单顺序取人（优先级高的先取），每天轮换
function regenerate() {
  if (!students.value.length) { weeksData.value = []; persist(); return }
  const pool = poolStudents()
  const n = pool.length
  const data = []
  for (let w = 0; w < weeks.value; w++) {
    const week = []
    for (let d = 0; d < days.value; d++) {
      const day = []
      for (let ti = 0; ti < types.value.length; ti++) {
        const slots = types.value[ti].count
        let arr = []
        let j = 0
        let guard = 0
        const start = (w * days.value + d + ti) % n
        while (arr.length < slots && guard < n) {
          const stu = pool[(start + j) % n]
          if (stu) arr.push(stu)
          j++; guard++
        }
        day.push(arr)
      }
      week.push(day)
    }
    data.push(week)
  }
  weeksData.value = data
  persist()
}

let dragFrom = null
// 拖拽时直接记录被拖气泡的精确位置（第几周的第几天、第几个类型、第几格），
// 避免按学生 id 重查时因同一学生一周出现多次而拖错位置
function onDragStart(e, stu, d, ti, si) {
  dragFrom = { d, ti, si, stu }
  e.dataTransfer.effectAllowed = 'move'
}
function onDrop(e, di, ti, si) {
  if (!dragFrom) return
  e.preventDefault()
  const week = weeksData.value[weekIdx.value]
  const { d, ti: fti, si: fsi } = dragFrom
  // 拖到自己身上：什么都不做
  if (d === di && fti === ti && fsi === si) { dragFrom = null; return }
  const fromVal = week[d][fti][fsi]
  const tarVal = week[di][ti][si] || null
  week[d][fti][fsi] = tarVal
  week[di][ti][si] = fromVal
  dragFrom = null
  persist()
}

// —— 单格编辑 / 删除 ——
function openEdit(di, ti, si) {
  const cell = currentWeek.value[di][ti][si]
  editCell.value = { d: di, ti, si, stu: cell || null, caretaker: clsId.value }
  editPick.value = cell ? cell.id : null
  editVisible.value = true
}
function applyEdit() {
  if (!editPick.value) return ElMessage.warning('请选择学生')
  const stu = students.value.find(s => s.id === editPick.value)
  if (!stu) return ElMessage.warning('学生不存在')
  const c = editCell.value
  weeksData.value[weekIdx.value][c.d][c.ti][c.si] = stu
  editVisible.value = false
  persist()
  ElMessage.success('已更新')
}
function removeSlot(di, ti, si) {
  ElMessageBox.confirm('删除此位置的值日安排？', '删除').then(() => {
    const week = weeksData.value[weekIdx.value]
    week[di][ti][si] = null
    persist()
    ElMessage.success('已删除')
  }).catch(() => {})
}

// —— 导入初始名单 ——
function initImport() {
  importIds.value = [...poolIds.value]
  allActive.value = poolIds.value.length === students.value.length
}
function toggleAll() {
  if (allActive.value) importIds.value = students.value.map(s => s.id)
  else importIds.value = []
}
function openImport() { importVisible.value = true }
function applyImport() {
  poolIds.value = [...importIds.value]
  importVisible.value = false
  ElMessage.success('名单已导入，已重新排班')
  regenerate()
}

function persist() {
  if (!weeksData.value.length) return
  const data = { weekIdx: weekIdx.value, weeksData: weeksData.value, types: types.value, poolIds: poolIds.value }
  localStorage.setItem(storageKey(), JSON.stringify(data))
}

function coerceLoaded(data) {
  if (!data || !Array.isArray(data.weeksData) || !data.weeksData.length) return null
  const wd = data.weeksData.map(week => week.map(day => {
    const arr = [...(Array.isArray(day) ? day : [])]
    while (arr.length < types.value.length) arr.push([])
    return arr
  }))
  if (data.weekIdx != null && data.weekIdx < wd.length) weekIdx.value = data.weekIdx
  return wd
}

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (data.head_class) {
    clsName.value = data.head_class.name
    clsId.value = data.head_class.id
    const saved = JSON.parse(localStorage.getItem(storageKey()) || 'null')
    if (saved && saved.types && Array.isArray(saved.types)) {
      types.value = saved.types
      tIdSeed = Math.max(...saved.types.map(t => t.id || 0), 0) || 0
    }
    if (saved && saved.poolIds) poolIds.value = saved.poolIds
    const res = await api.get('/students', { params: { status: '在读', size: 300 } })
    students.value = res.data.items
    const restored = coerceLoaded(saved)
    if (restored) {
      weeksData.value = restored
    } else {
      regenerate()
    }
    persist()
  }
}

function copyText() {
  let text = `【${clsName.value} 值日表】\n`
  const week = weeksData.value[weekIdx.value]
  if (!week) { ElMessage.warning('暂无排班'); return }
  week.forEach((day, di) => {
    text += `\n${WEEK_NAMES[di]}\n`
    day.forEach((arr, ti) => {
      const t = types.value[ti]
      text += `${t.name}：${arr.map(s => s ? s.name : '空').join('、')}\n`
    })
  })
  navigator.clipboard.writeText(text).then(() => ElMessage.success('已复制排班文本')).catch(() => {
    ElMessage.warning('复制失败，请手动选择复制')
  })
}

function print() { window.print() }

onMounted(load)
</script>

<style scoped>
.type-list { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.type-item { display: flex; align-items: center; background: #f5f7fa; border-radius: 6px; padding: 4px 6px; }
.week-switch { margin: 12px 0; }
.duty-week { margin-bottom: 8px; }
.duty-day { margin-bottom: 12px; }
.day-name { font-weight: 600; color: #303133; }
.duty-type { margin-bottom: 8px; }
.type-cap { color: #fff; font-size: 13px; font-weight: 600; padding: 4px 10px; border-radius: 6px; margin-bottom: 6px; }
.bubbles { display: flex; flex-wrap: wrap; gap: 6px; min-height: 30px; }
.bubble-wrap { position: relative; }
.stu-bubble {
  padding: 5px 12px; border-radius: 16px; font-size: 13px; cursor: grab;
  background: #ecf5ff; color: #409eff; border: 1px solid #b3d8ff; user-select: none;
  transition: transform .15s;
}
.stu-bubble.empty {
  background: #fafafa; color: #c0c4cc; border: 1px dashed #dcdfe6; cursor: pointer;
}
.stu-bubble:active { cursor: grabbing; }
.stu-bubble:hover { transform: scale(1.05); }
/* 悬停操作按钮 */
.bubble-ops {
  position: absolute; top: -9px; right: -6px; display: none; gap: 2px;
  background: #fff; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.15);
  padding: 1px 2px; z-index: 5;
}
.bubble-wrap:hover .bubble-ops { display: flex; }
.bubble-ops .el-button { margin: 0; width: 20px; height: 20px; }
.stu-bubble.empty:hover + .bubble-ops,
.bubble-wrap:has(> .stu-bubble.empty):hover .bubble-ops { display: flex; }
@media print {
  .el-card { box-shadow: none !important; }
  .el-form, .type-list, .week-switch { display: none !important; }
  .bubble-ops { display: none !important; }
}
</style>