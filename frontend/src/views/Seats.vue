<template>
  <div>
    <h2 style="display:flex;align-items:center;justify-content:space-between">
      <span>座位表{{ clsName ? `（${clsName}）` : '' }}</span>
      <span>
        <el-button @click="print"><el-icon><Printer /></el-icon> 打印座位表</el-button>
        <el-button type="success" :loading="saving" @click="save"><el-icon><Check /></el-icon> 保存</el-button>
      </span>
    </h2>

    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <el-card style="margin-bottom:12px">
        <el-form inline>
          <el-form-item label="行数">
            <el-input-number v-model="rows" :min="1" :max="12" />
          </el-form-item>
          <el-form-item label="列数">
            <el-input-number v-model="cols" :min="1" :max="12" />
          </el-form-item>
          <el-form-item>
            <el-button @click="resize">应用行列</el-button>
          </el-form-item>
          <el-form-item label="自动排座">
            <el-select v-model="autoRules" multiple style="width:320px" placeholder="选择规则（可多选）">
              <el-option label="身高：矮的坐前面" value="height" />
              <el-option label="视力：差的坐前面" value="vision" />
              <el-option label="纪律：违纪多的坐前面" value="discipline" />
            </el-select>
          </el-form-item>
          <el-form-item label="优先名单">
            <el-select v-model="priorityIds" multiple collapse-tags filterable style="width:320px"
                       placeholder="选中的学生优先坐前排（近视、需关注等）">
              <el-option v-for="s in students" :key="s.id"
                         :label="`${s.seat_no} ${s.name}`" :value="s.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="按字段排">
            <el-select v-model="sortField" clearable style="width:220px" placeholder="可选：按成绩等排">
              <el-option label="座号" value="seat_no" />
              <el-option label="姓名" value="name" />
              <el-option v-for="e in exams" :key="e.id" :label="`按「${e.name}」总分（高→低）`" :value="`exam:${e.id}`" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="autoLoading" @click="autoArrange">智能排座</el-button>
          </el-form-item>
          <el-form-item>
            <el-button @click="clearAll">清空</el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <div style="display:flex;gap:16px;align-items:flex-start">
        <el-card style="flex:1">
          <div class="podium">讲 台</div>
          <div class="seat-grid" :style="{ gridTemplateColumns: `repeat(${cols}, 1fr)` }">
            <div v-for="(sid, i) in flatGrid" :key="i"
                 class="cell"
                 :class="{ occupied: sid, selected: isSelected(rOf(i), cOf(i)), empty: !sid }"
                 draggable="true"
                 @dragstart="onDragStart(rOf(i), cOf(i))"
                 @dragover.prevent
                 @drop="onDrop(rOf(i), cOf(i))"
                 @click="onCellClick(rOf(i), cOf(i))">
              <template v-if="sid">
                <div class="cell-seat">{{ stuInfo(sid)?.seat_no }}</div>
                <div class="cell-name">{{ stuInfo(sid)?.name }}</div>
              </template>
              <div v-else class="cell-empty">空</div>
            </div>
          </div>
          <div style="margin-top:12px;color:#909399;font-size:13px">
            <el-tag size="small" type="info" effect="plain">已安排 {{ placedCount }} / {{ students.length }} 人</el-tag>
            <span style="margin-left:10px">操作：点击空格选中 → 右侧名单点学生入座；拖动有人的格子可交换位置</span>
          </div>
        </el-card>

        <el-card style="width:240px;flex-shrink:0">
          <template #header>
            <span>未安排学生（{{ freeList.length }}）</span>
          </template>
          <div class="free-list">
            <div v-for="s in freeList" :key="s.id"
                 class="free-item" :class="{ chosen: selectedCell && !cellHas(selectedCell) }"
                 @click="placeFree(s)">
              <span class="seat">{{ s.seat_no }}</span>
              <span class="name">{{ s.name }}</span>
              <span class="gender">{{ s.gender }}</span>
            </div>
            <el-empty v-if="freeList.length === 0" description="全部已安排" :image-size="50" />
          </div>
        </el-card>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const me = ref(null)
const clsName = ref('')
const rows = ref(6)
const cols = ref(8)
const grid = ref([])
const students = ref([])
const autoRules = ref(['height'])
const priorityIds = ref([])
const sortField = ref('')
const exams = ref([])
const autoLoading = ref(false)
const saving = ref(false)
const selectedCell = ref(null)

const studentsMap = computed(() => Object.fromEntries(students.value.map(s => [s.id, s])))
function stuInfo(id) { return studentsMap.value[id] }

const placedCount = computed(() => grid.value.flat().filter(Boolean).length)
const flatGrid = computed(() => grid.value.flat())
function rOf(i) { return Math.floor(i / cols.value) }
function cOf(i) { return i % cols.value }
const freeList = computed(() => {
  const assigned = new Set(grid.value.flat().filter(Boolean))
  return students.value.filter(s => !assigned.has(s.id))
})

function isSelected(r, c) {
  return selectedCell.value && selectedCell.value.r === r && selectedCell.value.c === c
}
function cellHas(cell) { return grid.value[cell.r][cell.c] }

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (!data.head_class) return
  clsName.value = data.head_class.name
  const res = await api.get('/seats')
  rows.value = res.data.rows
  cols.value = res.data.cols
  grid.value = res.data.grid.length ? res.data.grid : emptyGrid(res.data.rows, res.data.cols)
  students.value = res.data.students
  try {
    exams.value = (await api.get('/grades/exams')).data
  } catch { /* 忽略 */ }
}

function emptyGrid(r, c) {
  return Array.from({ length: r }, () => Array(c).fill(null))
}

function resize() {
  const g = emptyGrid(rows.value, cols.value)
  for (let r = 0; r < Math.min(rows.value, grid.value.length); r++) {
    for (let c = 0; c < Math.min(cols.value, grid.value[r].length); c++) {
      g[r][c] = grid.value[r][c]
    }
  }
  grid.value = g
}

// 调整行数/列数时立即重新排布（保留已安排的座位），无需再点「应用行列」
watch([rows, cols], resize)

function onCellClick(r, c) {
  const sid = grid.value[r][c]
  if (sid) {
    // 已有人：确认后移出
    ElMessageBox.confirm(`把「${stuInfo(sid)?.name}」移出座位（回到未安排名单）？`, '移出座位', { type: 'warning' })
      .then(() => { grid.value[r][c] = null })
      .catch(() => {})
  } else {
    selectedCell.value = { r, c }
  }
}

function placeFree(s) {
  if (!selectedCell.value) return ElMessage.warning('请先点击一个空格选中位置')
  const { r, c } = selectedCell.value
  const old = grid.value[r][c]
  if (old) return ElMessage.warning('该格已有人，请先移出')
  grid.value[r][c] = s.id
  selectedCell.value = null
}

// 拖拽交换
let dragFrom = null
function onDragStart(r, c) {
  if (!grid.value[r][c]) return
  dragFrom = { r, c }
}
function onDrop(r, c) {
  if (!dragFrom) return
  const from = dragFrom
  dragFrom = null
  const a = grid.value[from.r][from.c]
  const b = grid.value[r][c]
  grid.value[from.r][from.c] = b
  grid.value[r][c] = a
}

async function autoArrange() {
  if (!autoRules.value.length && !sortField.value) return ElMessage.warning('请至少选择一个排座规则或字段')
  autoLoading.value = true
  try {
    const { data } = await api.post('/seats/auto', {
      rows: rows.value, cols: cols.value, rules: autoRules.value,
      priority_ids: priorityIds.value, field: sortField.value,
    })
    rows.value = data.rows
    cols.value = data.cols
    grid.value = data.grid
    ElMessage.success(`已排好 ${data.placed}/${data.total} 人，记得点「保存」`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '排座失败')
  } finally {
    autoLoading.value = false
  }
}

async function save() {
  saving.value = true
  try {
    await api.post('/seats', { rows: rows.value, cols: cols.value, grid: grid.value })
    ElMessage.success('座位表已保存')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

function clearAll() {
  ElMessageBox.confirm('清空所有座位？', '清空', { type: 'warning' })
    .then(() => { grid.value = emptyGrid(rows.value, cols.value) })
    .catch(() => {})
}

function print() {
  window.print()
}

onMounted(load)
</script>

<style scoped>
.podium {
  text-align: center;
  background: linear-gradient(135deg, #409eff, #337ecc);
  color: #fff;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 20px;
  padding: 10px 0;
  border-radius: 8px;
  margin-bottom: 16px;
}
.seat-grid {
  display: grid;
  gap: 8px;
  justify-content: center;
  max-width: 100%;
}
.cell {
  min-width: 0;
  width: 100%;
  height: 60px;
  border-radius: 6px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all .15s;
}
/* 行数多时格子稍矮，列数多时格子稍窄，保证整体不溢出 */
.seat-grid { grid-auto-rows: minmax(44px, 1fr); }
.cell.occupied {
  background: #ecf5ff;
  border: 1.5px solid #a0cfff;
}
.cell.occupied:hover { border-color: #409eff; background: #d9ecff; }
.cell.empty {
  background: #f5f7fa;
  border: 1.5px dashed #dcdfe6;
}
.cell.empty:hover, .cell.selected { border-color: #67c23a; background: #f0f9eb; }
.cell-seat { font-size: 11px; color: #909399; line-height: 1.2; }
.cell-name { font-size: 13px; font-weight: 600; color: #303133; }
.cell-empty { font-size: 12px; color: #c0c4cc; }
.free-list { max-height: 480px; overflow: auto; display: flex; flex-direction: column; gap: 4px; }
.free-item { display: flex; gap: 8px; padding: 7px 10px; border-radius: 6px; cursor: pointer; align-items: center; }
.free-item:hover { background: #ecf5ff; }
.free-item .seat { color: #909399; min-width: 30px; }
.free-item .name { flex: 1; color: #303133; }
.free-item .gender { color: #c0c4cc; font-size: 12px; }

@media print {
  .el-card { box-shadow: none !important; border: none !important; }
  .el-form, .free-list, .podium ~ div > .el-card:last-child { display: none !important; }
  .podium { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
</style>
