<template>
  <div>
    <h2 style="display:flex;align-items:center;justify-content:space-between">
      <span>学生资料{{ classInfo ? `（${classInfo.name}）` : '' }}</span>
      <span>
        <el-button v-if="!isTrash" @click="exportList"><el-icon><Download /></el-icon> 导出名单</el-button>
        <el-button v-if="!isTrash" type="primary" @click="openImport">导入名单</el-button>
        <el-button v-if="!isTrash" type="success" @click="openAdd">新增学生</el-button>
      </span>
    </h2>

    <el-alert v-if="!classInfo" type="warning" :closable="false" show-icon style="max-width:720px;margin-top:12px">
      <template #title>
        你还没有设置班主任班级，先去
        <el-link type="primary" @click="$router.push('/settings')">班级设置</el-link>
        里填上班级名，再回来导入学生名单。
      </template>
    </el-alert>

    <template v-if="classInfo">
      <el-tabs v-model="tab" @tab-change="onTabChange" style="margin-top:12px">
        <el-tab-pane label="学生名单" name="list" />
        <el-tab-pane :label="`回收站${trashItems.length ? ` (${trashItems.length})` : ''}`" name="trash" />
      </el-tabs>

      <el-card v-show="tab === 'list'">
        <el-form inline>
          <el-form-item label="搜索">
            <el-input v-model="search" placeholder="姓名 / 座号" clearable style="width:180px" @keyup.enter="load" @clear="load" />
          </el-form-item>
          <el-form-item label="性别">
            <el-select v-model="gender" clearable placeholder="全部" style="width:100px" @change="load">
              <el-option label="男" value="男" /><el-option label="女" value="女" />
            </el-select>
          </el-form-item>
          <el-form-item label="内外宿">
            <el-select v-model="boarding" clearable placeholder="全部" style="width:110px" @change="load">
              <el-option label="内宿" value="内宿" /><el-option label="外宿" value="外宿" />
            </el-select>
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="status" clearable placeholder="全部" style="width:100px" @change="load">
              <el-option v-for="s in ['在读', '转出', '毕业']" :key="s" :label="s" :value="s" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="load">查询</el-button>
          </el-form-item>
        </el-form>

        <el-table :data="items" border stripe v-loading="loading">
          <el-table-column prop="seat_no" label="座号" width="70" />
          <el-table-column prop="name" label="姓名" width="100" />
          <el-table-column prop="gender" label="性别" width="60" />
          <el-table-column prop="boarding_status" label="内外宿" width="70" />
          <el-table-column label="操行分" width="90" sortable :sort-by="(row) => row.conduct ?? 0">
            <template #default="{ row }">
              <el-tag v-if="row.conduct !== null && row.conduct !== undefined" size="small"
                      :type="row.conduct > 100 ? 'success' : (row.conduct < 100 ? 'danger' : 'info')">
                {{ row.conduct }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="家长电话1" min-width="150">
            <template #default="{ row }">
              <span v-if="row.phone1">{{ row.phone1 }}
                <el-icon class="copy" @click="copy(row.phone1)"><CopyDocument /></el-icon>
              </span>
            </template>
          </el-table-column>
          <el-table-column label="家长电话2" min-width="150">
            <template #default="{ row }">
              <span v-if="row.phone2">{{ row.phone2 }}
                <el-icon class="copy" @click="copy(row.phone2)"><CopyDocument /></el-icon>
              </span>
            </template>
          </el-table-column>
          <el-table-column label="学生电话" min-width="150">
            <template #default="{ row }">
              <span v-if="row.phone3">{{ row.phone3 }}
                <el-icon class="copy" @click="copy(row.phone3)"><CopyDocument /></el-icon>
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="address" label="住址" min-width="160" show-overflow-tooltip />
          <el-table-column label="备注" min-width="150" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.note" style="color:#e6a23c">📝 {{ row.note }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="70">
            <template #default="{ row }">
              <el-tag :type="row.status === '在读' ? 'success' : 'info'" size="small">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="openEdit(row)">编辑</el-button>
              <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <el-pagination style="margin-top:12px;justify-content:flex-end"
          layout="total, prev, pager, next" :total="total" :page-size="size"
          v-model:current-page="page" @current-change="load" />
      </el-card>

      <el-card v-show="tab === 'trash'">
        <el-alert type="info" :closable="false" title="回收站里的学生已从名单中移除，可恢复或彻底删除。恢复后会回到原班级。" style="margin-bottom:12px" />
        <el-table :data="trashItems" border stripe v-loading="trashLoading">
          <el-table-column prop="seat_no" label="座号" width="80" />
          <el-table-column prop="name" label="姓名" width="120" />
          <el-table-column prop="gender" label="性别" width="70" />
          <el-table-column prop="status" label="原状态" width="90" />
          <el-table-column prop="address" label="住址" min-width="160" show-overflow-tooltip />
          <el-table-column label="操作" width="200">
            <template #default="{ row }">
              <el-button size="small" type="success" @click="restore(row)">恢复</el-button>
              <el-button size="small" type="danger" @click="purge(row)">彻底删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!trashLoading && trashItems.length === 0" description="回收站是空的" :image-size="60" />
      </el-card>
    </template>

    <!-- 新增/编辑 -->
    <el-dialog v-model="editVisible" :title="editForm.id ? '编辑学生' : '新增学生'" width="560px">
      <el-form label-width="110px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="座号" required>
              <el-input v-model="editForm.seat_no" placeholder="如：1" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="姓名" required>
              <el-input v-model="editForm.name" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="性别">
              <el-select v-model="editForm.gender" clearable style="width:100%">
                <el-option label="男" value="男" /><el-option label="女" value="女" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="内外宿">
              <el-select v-model="editForm.boarding_status" clearable style="width:100%">
                <el-option label="内宿" value="内宿" /><el-option label="外宿" value="外宿" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="是否寄读">
              <el-switch v-model="editForm.is_ji_du" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-select v-model="editForm.status" style="width:100%">
                <el-option v-for="s in ['在读', '转出', '毕业']" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="身高(cm)">
              <el-input v-model="editForm.height" placeholder="用于自动排座" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="视力">
              <el-input v-model="editForm.vision" placeholder="如 4.8" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="家长电话1"><el-input v-model="editForm.phone1" /></el-form-item>
            <el-form-item label="家长电话2"><el-input v-model="editForm.phone2" /></el-form-item>
            <el-form-item label="学生本人电话"><el-input v-model="editForm.phone3" /></el-form-item>
            <el-form-item label="住址"><el-input v-model="editForm.address" /></el-form-item>
            <el-form-item label="备注"><el-input v-model="editForm.note" type="textarea" :rows="2" placeholder="各方面都不好归类的特殊情况，直接写这里" /></el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <!-- 导入名单 -->
    <el-dialog v-model="importVisible" title="导入学生名单" width="860px" destroy-on-close>
      <div v-if="!impFile" class="drop-zone">
        <el-upload drag :auto-upload="false" :show-file-list="false" accept=".xlsx,.xls,.csv"
                   :on-change="onFileChange">
          <el-icon size="48"><UploadFilled /></el-icon>
          <div class="el-upload__text">把名单文件拖到这里，或 <em>点击选择</em></div>
          <template #tip>
            <div class="el-upload__tip">支持 xlsx / xls / csv，系统会自动识别表头和列对应关系</div>
          </template>
        </el-upload>
      </div>

      <div v-else v-loading="impLoading">
        <div style="display:flex;gap:12px;align-items:center;margin-bottom:10px">
          <el-tag>{{ impFile.name }}</el-tag>
          <el-select v-if="impSheets.length > 1" v-model="impSheet" style="width:280px" @change="preview">
            <el-option v-for="(s, i) in impSheets" :key="i" :label="`${s}（第${i + 1}个表）`" :value="i" />
          </el-select>
          <el-button size="small" @click="resetImport">重新选择文件</el-button>
          <el-button size="small" @click="preview">重新识别</el-button>
        </div>

        <el-alert v-for="(w, i) in impMeta.warnings || []" :key="i" :title="w" type="warning" :closable="false" style="margin-bottom:6px" />

        <div v-if="impMeta.rows_total !== undefined" style="color:#606266;margin-bottom:8px">
          共 {{ impMeta.rows_total }} 行数据，本班 {{ impMeta.rows_class }} 行，跳过 {{ impMeta.rows_skipped }} 行
        </div>

        <el-table :data="impColumns" size="small" border max-height="220">
          <el-table-column label="文件列" width="200">
            <template #default="{ row }">{{ row.label || `(第${row.index + 1}列)` }}</template>
          </el-table-column>
          <el-table-column label="对应字段">
            <template #default="{ row }">
              <el-select v-model="impMapping[row.index]" style="width:100%">
                <el-option v-for="o in FIELD_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
              </el-select>
            </template>
          </el-table-column>
        </el-table>

        <el-table :data="impPreview" size="small" border max-height="220" style="margin-top:10px">
          <el-table-column label="座号" prop="seat_no" width="60" />
          <el-table-column label="姓名" prop="name" width="90" />
          <el-table-column label="性别" prop="gender" width="60" />
          <el-table-column label="内外宿" prop="boarding" width="70" />
          <el-table-column label="寄读" prop="jidu" width="60" />
          <el-table-column label="家长电话1" prop="phone1" min-width="120" />
          <el-table-column label="家长电话2" prop="phone2" min-width="120" />
          <el-table-column label="学生电话" prop="phone3" min-width="120" />
          <el-table-column label="住址" prop="address" min-width="120" show-overflow-tooltip />
          <el-table-column label="备注" prop="note" min-width="100" show-overflow-tooltip />
        </el-table>

        <div style="margin-top:12px;display:flex;align-items:center;gap:16px">
          <el-checkbox v-model="updateExisting">已有学生则更新资料</el-checkbox>
          <el-button type="primary" :loading="impConfirming" @click="confirmImport">确认导入</el-button>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api, { download } from '../api'

const FIELD_OPTIONS = [
  { value: '', label: '不导入' },
  { value: 'seat_no', label: '座号' },
  { value: 'name', label: '姓名' },
  { value: 'gender', label: '性别' },
  { value: 'boarding', label: '内外宿' },
  { value: 'jidu', label: '是否寄读' },
  { value: 'phone1', label: '家长电话1' },
  { value: 'phone2', label: '家长电话2' },
  { value: 'phone3', label: '学生本人电话' },
  { value: 'address', label: '住址' },
  { value: 'note', label: '备注' },
  { value: 'class_', label: '班级(筛选本班)' },
]

const loading = ref(false)
const classInfo = ref(null)
const items = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const search = ref('')
const gender = ref('')
const boarding = ref('')
const status = ref('')

const tab = ref('list')
const isTrash = ref(false)
const trashItems = ref([])
const trashLoading = ref(false)

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/students', {
      params: { search: search.value, gender: gender.value, boarding: boarding.value, status: status.value, page: page.value, size },
    })
    classInfo.value = data.class
    items.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadTrash() {
  trashLoading.value = true
  try {
    const { data } = await api.get('/students/trash')
    trashItems.value = data.items
  } finally {
    trashLoading.value = false
  }
}

async function onTabChange(name) {
  isTrash.value = name === 'trash'
  if (isTrash.value) await loadTrash()
  else await load()
}

async function restore(row) {
  await api.post(`/students/restore/${row.id}`)
  ElMessage.success(`已恢复「${row.name}」`)
  loadTrash()
  load()
}

async function purge(row) {
  try {
    await ElMessageBox.confirm(`彻底删除「${row.name}」将无法恢复，确定吗？`, '彻底删除', { type: 'warning' })
  } catch { return }
  await api.delete(`/students/trash/${row.id}`)
  ElMessage.success('已彻底删除')
  loadTrash()
}

async function exportList() {
  try {
    await download('/export/students', '学生名单.xlsx')
    ElMessage.success('名单已导出')
  } catch (e) {
    ElMessage.error(e.message || '导出失败')
  }
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
}

// 新增/编辑
const editVisible = ref(false)
const saving = ref(false)
const editForm = reactive({ id: null, seat_no: '', name: '', gender: '', boarding_status: '', is_ji_du: false, phone1: '', phone2: '', phone3: '', address: '', status: '在读', height: '', vision: '', note: '' })

function resetForm() {
  Object.assign(editForm, { id: null, seat_no: '', name: '', gender: '', boarding_status: '', is_ji_du: false, phone1: '', phone2: '', phone3: '', address: '', status: '在读', height: '', vision: '', note: '' })
}
function openAdd() { resetForm(); editVisible.value = true }
function openEdit(row) {
  Object.assign(editForm, row)
  editVisible.value = true
}
async function save() {
  if (!editForm.seat_no || !editForm.name) return ElMessage.warning('座号和姓名不能为空')
  saving.value = true
  try {
    if (editForm.id) {
      await api.put(`/students/${editForm.id}`, editForm)
    } else {
      await api.post('/students', editForm)
    }
    ElMessage.success('已保存')
    editVisible.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}
async function remove(row) {
  try {
    await ElMessageBox.confirm(`确定删除学生「${row.name}」吗？将移入回收站。`, '删除确认', { type: 'warning' })
  } catch { return }
  try {
    await api.delete(`/students/${row.id}`)
    ElMessage.success('已移入回收站')
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '删除失败')
  }
}

// 导入
const importVisible = ref(false)
const impFile = ref(null)
const impSheets = ref([])
const impSheet = ref(0)
const impColumns = ref([])
const impMapping = ref({})
const impPreview = ref([])
const impMeta = ref({})
const impLoading = ref(false)
const impConfirming = ref(false)
const updateExisting = ref(true)

function openImport() { importVisible.value = true }
function resetImport() { impFile.value = null; impSheets.value = []; impMeta.value = {} }

async function onFileChange(uploadFile) {
  impFile.value = uploadFile.raw
  impSheet.value = 0
  await preview()
}

async function preview() {
  if (!impFile.value) return
  impLoading.value = true
  try {
    const fd = new FormData()
    fd.append('file', impFile.value)
    fd.append('sheet_index', String(impSheet.value))
    const { data } = await api.post('/students/import/preview', fd)
    impSheets.value = data.sheets
    impColumns.value = data.header.map((label, index) => ({ index, label }))
    impMapping.value = {}
    for (const [k, v] of Object.entries(data.mapping)) impMapping.value[Number(k)] = v
    impPreview.value = data.preview
    impMeta.value = data
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '文件解析失败')
    resetImport()
  } finally {
    impLoading.value = false
  }
}

async function confirmImport() {
  impConfirming.value = true
  try {
    const fd = new FormData()
    fd.append('file', impFile.value)
    fd.append('sheet_index', String(impSheet.value))
    fd.append('mapping', JSON.stringify(impMapping.value))
    fd.append('update_existing', String(updateExisting.value))
    const { data } = await api.post('/students/import/confirm', fd)
    ElMessage.success(`导入完成：新增 ${data.inserted} 人，更新 ${data.updated} 人，跳过 ${data.skipped} 行`)
    if (data.details?.length) {
      ElMessageBox.alert(data.details.join('\n'), '导入提示', { type: 'warning' })
    }
    importVisible.value = false
    resetImport()
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '导入失败')
  } finally {
    impConfirming.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.copy { cursor: pointer; color: #409eff; margin-left: 4px; vertical-align: -2px; }
.drop-zone { padding: 10px 0; }
</style>
