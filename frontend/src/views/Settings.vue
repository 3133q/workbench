<template>
  <div class="settings-page">
    <div class="page-head">
      <h2>班级设置</h2>
      <p class="page-desc">设置你作为班主任管理的班级，以及任教班级；管理新学期归档、共享账号、备份与数据。</p>
    </div>

    <!-- 班级信息表单：通栏 -->
    <el-card class="form-card" shadow="never">
      <div class="card-title">
        <el-icon><School /></el-icon> 班级信息
      </div>
      <el-form label-width="110px" class="base-form">
        <el-form-item label="班主任班级">
          <el-input v-model="headName" placeholder="如：高一(1)班" style="max-width:320px" />
        </el-form-item>
        <el-form-item label="学年 / 学期">
          <el-input v-model="academicYear" placeholder="如：2025-2026" style="width:160px" />
          <el-select v-model="term" style="width:140px;margin-left:10px">
            <el-option label="第1学期" value="第1学期" />
            <el-option label="第2学期" value="第2学期" />
            <el-option label="暑假" value="暑假" />
          </el-select>
          <span style="color:#909399;font-size:13px;margin-left:10px">仅用于标识，不影响功能</span>
        </el-form-item>
        <el-form-item label="任教班级">
          <div style="width:100%;max-width:640px">
            <div v-for="(item, idx) in teachList" :key="idx" class="teach-row">
              <el-select v-model="item.name" filterable allow-create default-first-option
                         placeholder="选择班级或输入新班级名" style="flex:1;min-width:180px">
                <el-option v-for="c in allClasses" :key="c.id" :label="c.name" :value="c.name" />
              </el-select>
              <el-select v-model="item.subject" filterable allow-create default-first-option
                         placeholder="所教科目" style="width:150px">
                <el-option v-for="s in knownSubjects" :key="s" :label="s" :value="s" />
              </el-select>
              <el-button type="danger" text :icon="Delete" @click="teachList.splice(idx, 1)" />
            </div>
            <el-button size="small" :icon="Plus" @click="teachList.push({ name: '', subject: '' })">
              添加任教班级
            </el-button>
            <p class="teach-tip">填写所教科目后，可在「成绩分析」里切换到该班，导入并分析这一科的成绩。</p>
          </div>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="save">保存设置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 功能卡片：两列网格 -->
    <div class="card-grid">
      <el-card class="tool-card" shadow="never">
        <div class="card-title">
          <el-icon><RefreshRight /></el-icon> 开启新学期
        </div>
        <p class="card-desc">
          新学期开学时：把所有<b>在读</b>学生归档为「毕业」（历史记录、成绩全部保留，可在学生资料里按状态查看），
          并清空座位表。之后重新导入新学期名单即可。
        </p>
        <el-button type="warning" plain :loading="archiving" @click="startNewTerm">开启新学期（归档当前班级）</el-button>
      </el-card>

      <el-card class="tool-card" shadow="never">
        <div class="card-title">
          <el-icon><User /></el-icon> 学生共享账号
        </div>
        <p class="card-desc">
          学生在教室共用<b>一个账号</b>登录查看作业（不用每个学生单独注册）。
          老师在家布置作业，学生登录后点左侧「作业布置」→「学生查看」即可看到。
        </p>
        <div v-if="shareAcc" class="share-info">
          <p>账号：<b style="font-size:16px">{{ shareAcc.username }}</b></p>
          <p v-if="sharePwd">
            密码：<b style="font-size:16px;color:#e6a23c">{{ sharePwd }}</b>
            <el-tag size="small" type="warning" effect="plain" style="margin-left:8px">请立即告知学生，仅显示一次</el-tag>
          </p>
          <el-button size="small" @click="copyShare">复制账号信息</el-button>
        </div>
        <el-button type="primary" plain :loading="resetShareLoading" @click="resetShare">
          {{ shareAcc?.exists ? '重置密码' : '生成共享账号' }}
        </el-button>
      </el-card>

      <el-card class="tool-card" shadow="never">
        <div class="card-title">
          <el-icon><Download /></el-icon> 数据备份
        </div>
        <p class="card-desc">
          一键导出本班全部数据（学生/记录/考试/成绩）为 JSON 备份文件，可永久保存。
          班级日志、成绩分析页也有同样的备份入口。
        </p>
        <el-button @click="backup"><el-icon><Download /></el-icon> 下载本班数据备份</el-button>
      </el-card>

      <el-card class="tool-card" shadow="never">
        <div class="card-title">
          <el-icon><Upload /></el-icon> 恢复备份
        </div>
        <p class="card-desc">
          上传之前下载的 JSON 备份文件，自动识别文件里包含哪些模块（学生/记录/考试），
          可勾选只恢复部分模块，并选择<b>覆盖</b>（先清空本班再导入）或<b>合并</b>（追加进现有数据）。
        </p>
        <el-button type="primary" plain @click="openRestore"><el-icon><Upload /></el-icon> 恢复备份</el-button>
      </el-card>

      <el-card class="tool-card danger-card" shadow="never">
        <div class="card-title danger-title">
          <el-icon><WarningFilled /></el-icon> 清空本班数据（危险）
        </div>
        <p class="card-desc">
          清空本班<b>所有</b>业务数据：学生名单、班级日志与个人记录、考试成绩、座位表、值日、班费流水、作业与上传附件、事务提醒。
        </p>
        <p class="card-desc small">
          适合名单导入错误、或换班后需要从头开始。清空后<b>本班账号与班级记录保留</b>，可直接重新导入名单。<br>
          <b>本操作不可恢复</b>，如需留存请先下载上方的数据备份。
        </p>
        <el-button type="danger" plain :loading="clearing" @click="clearMyClassData">清空本班全部数据</el-button>
      </el-card>
    </div>

    <!-- 恢复备份 -->
    <el-dialog v-model="restoreVisible" title="恢复备份" width="560px" @closed="resetRestore">
      <template v-if="!restoreParsed">
        <p style="color:#606266;margin-bottom:12px">选择之前下载的 JSON 备份文件（backup_班级名.json）。</p>
        <el-upload drag :auto-upload="false" :show-file-list="false" accept=".json" :on-change="onRestoreFile">
          <el-icon size="48" color="#c0c4cc"><UploadFilled /></el-icon>
          <div class="el-upload__text">把备份文件拖到这里，或 <em>点击选择</em></div>
        </el-upload>
      </template>
      <template v-else>
        <el-alert type="info" :closable="false" show-icon style="margin-bottom:12px"
                  title="识别到备份文件"
                  :description="`来自「${restoreInfo.class || '未知班级'}」，导出时间：${restoreInfo.exported_at || '未知'}`" />
        <div style="margin-bottom:8px;font-weight:600">选择要恢复的模块：</div>
        <el-checkbox-group v-model="restoreModules">
          <el-checkbox value="students" :disabled="restoreInfo.students === 0">
            学生名单（{{ restoreInfo.students }} 人）
          </el-checkbox>
          <br />
          <el-checkbox value="records" :disabled="restoreInfo.records === 0">
            班级记录（{{ restoreInfo.records }} 条）
          </el-checkbox>
          <br />
          <el-checkbox value="exams" :disabled="restoreInfo.exams === 0">
            考试成绩（{{ restoreInfo.exams }} 场，{{ restoreInfo.scores }} 条成绩）
          </el-checkbox>
        </el-checkbox-group>
        <div style="margin:14px 0 8px;font-weight:600">恢复方式：</div>
        <el-radio-group v-model="restoreMode">
          <el-radio value="merge">合并（追加进现有数据，不删除任何东西）</el-radio>
          <br />
          <el-radio value="overwrite">覆盖（先清空本班对应模块，再导入备份）</el-radio>
        </el-radio-group>
        <el-alert v-if="restoreMode === 'overwrite'" type="warning" :closable="false" show-icon
                  style="margin-top:10px"
                  title="覆盖会先删除本班现有数据再导入备份，请确认备份是最新的。" />
      </template>
      <template #footer>
        <el-button @click="restoreVisible = false">取消</el-button>
        <el-button v-if="restoreParsed" type="primary" :loading="restoring" @click="doRestore">开始恢复</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Plus } from '@element-plus/icons-vue'
import api, { download } from '../api'

const headName = ref('')
const academicYear = ref('')
const term = ref('')
const teachList = ref([])
const allClasses = ref([])
const knownSubjects = ref([])
const saving = ref(false)
const archiving = ref(false)
const shareAcc = ref(null)
const sharePwd = ref('')
const resetShareLoading = ref(false)

onMounted(async () => {
  try {
    const { data } = await api.get('/auth/me')
    headName.value = data.head_class?.name || ''
    academicYear.value = data.head_class?.academic_year || ''
    term.value = data.head_class?.term || ''
    teachList.value = (data.teach_classes || []).map(c => ({ name: c.name, subject: c.subject || '' }))
    if (data.head_class) loadShare()
  } catch { /* 忽略 */ }
  try {
    const { data } = await api.get('/classes')
    allClasses.value = data
  } catch { /* 忽略 */ }
  try {
    const { data } = await api.get('/grades/subjects')
    knownSubjects.value = data
  } catch { /* 忽略 */ }
})

async function loadShare() {
  try {
    const { data } = await api.get('/me/student-share-account')
    shareAcc.value = data
  } catch { /* 忽略 */ }
}

async function resetShare() {
  resetShareLoading.value = true
  try {
    const { data } = await api.post('/me/student-share-account/reset')
    shareAcc.value = { username: data.username, exists: true, has_password: true }
    sharePwd.value = data.password
    ElMessage.success('共享账号已生成/重置，请立即告知学生')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  } finally {
    resetShareLoading.value = false
  }
}

async function copyShare() {
  const text = `作业查看账号\n账号：${shareAcc.value.username}\n密码：${sharePwd.value || '（点击「重置密码」查看）'}`
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('账号信息已复制')
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
}

async function save() {
  saving.value = true
  try {
    const { data } = await api.put('/me/classes', {
      head_class_name: headName.value,
      teach_classes: teachList.value.filter(t => t.name && t.name.trim()),
      academic_year: academicYear.value,
      term: term.value,
    })
    localStorage.setItem('user', JSON.stringify(data))
    ElMessage.success('已保存')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function startNewTerm() {
  try {
    await ElMessageBox.confirm(
      '确定开启新学期吗？当前所有在读学生会归档为「毕业」，座位表会被清空。\n历史记录与成绩不会删除。',
      '开启新学期', { type: 'warning', confirmButtonText: '确定归档' })
  } catch { return }
  archiving.value = true
  try {
    const { data } = await api.post('/students/start-new-term')
    ElMessage.success(`已归档 ${data.archived} 名学生，现在可以导入新学期名单了`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  } finally {
    archiving.value = false
  }
}

async function backup() {
  try {
    await download('/export/backup', 'backup.json')
    ElMessage.success('备份已下载')
  } catch (e) {
    ElMessage.error(e.message || '备份失败')
  }
}

// —— 恢复备份 ——
const restoreVisible = ref(false)
const restoreParsed = ref(false)
const restoreInfo = ref({ class: '', exported_at: '', students: 0, records: 0, exams: 0, scores: 0 })
const restoreModules = ref([])
const restoreMode = ref('merge')
const restoring = ref(false)
let restoreFile = null

function openRestore() {
  restoreVisible.value = true
}
function resetRestore() {
  restoreParsed.value = false
  restoreInfo.value = { class: '', exported_at: '', students: 0, records: 0, exams: 0, scores: 0 }
  restoreModules.value = []
  restoreMode.value = 'merge'
  restoreFile = null
}
function onRestoreFile(file) {
  const reader = new FileReader()
  reader.onload = () => {
    try {
      const data = JSON.parse(reader.result)
      restoreInfo.value = {
        class: data.class || '',
        exported_at: data.exported_at || '',
        students: (data.students || []).length,
        records: (data.records || []).length,
        exams: (data.exams || []).length,
        scores: (data.scores || []).length,
      }
      restoreModules.value = []
      if (restoreInfo.value.students) restoreModules.value.push('students')
      if (restoreInfo.value.records) restoreModules.value.push('records')
      if (restoreInfo.value.exams) restoreModules.value.push('exams')
      restoreFile = file.raw
      restoreParsed.value = true
    } catch {
      ElMessage.error('不是有效的备份文件，请选择本平台导出的 JSON 备份')
    }
  }
  reader.readAsText(file.raw)
}
async function doRestore() {
  if (!restoreModules.value.length) return ElMessage.warning('请至少勾选一个模块')
  if (restoreMode.value === 'overwrite') {
    try {
      await ElMessageBox.confirm(
        '覆盖模式会先清空本班已勾选模块的现有数据，再导入备份。\n\n确定要继续吗？建议先下载一份当前数据备份。',
        '覆盖恢复确认', { type: 'warning', confirmButtonText: '确定覆盖', cancelButtonText: '取消' })
    } catch { return }
  }
  const fd = new FormData()
  fd.append('file', restoreFile)
  fd.append('mode', restoreMode.value)
  fd.append('modules', JSON.stringify(restoreModules.value))
  restoring.value = true
  try {
    const { data } = await api.post('/export/restore', fd)
    const r = data.restored
    ElMessage.success(`恢复完成：学生 ${r.students} 人、记录 ${r.records} 条、考试 ${r.exams} 场（${r.scores} 条成绩）`)
    restoreVisible.value = false
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '恢复失败')
  } finally {
    restoring.value = false
  }
}

const clearing = ref(false)
async function clearMyClassData() {
  try {
    await ElMessageBox.confirm(
      '确定清空本班全部数据吗？\n\n将删除：学生名单、班级日志、个人记录、考试成绩、座位表、值日、班费流水、作业及附件、事务提醒。\n\n本操作不可恢复，请确认已经备份。',
      '清空本班数据', { type: 'warning', confirmButtonText: '我确定，清空', cancelButtonText: '取消' })
  } catch { return }
  try {
    await ElMessageBox.confirm(
      '再次确认：真的要清空本班全部业务数据吗？清空后需要重新导入学生名单。\n\n如不确定，请点「取消」。',
      '最后确认', { type: 'error', confirmButtonText: '是的，立即清空', cancelButtonText: '取消' })
  } catch { return }
  clearing.value = true
  try {
    const { data } = await api.post('/me/clear-class')
    ElMessage.success(`已清空本班数据（删除 ${data.deleted.students || 0} 名学生等）`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '清空失败')
  } finally {
    clearing.value = false
  }
}
</script>

<style scoped>
.settings-page {
  max-width: 1080px;
}

.page-head {
  margin-bottom: 18px;
}

.page-head h2 {
  margin: 0 0 6px;
}

.page-desc {
  margin: 0;
  color: #909399;
  font-size: 13px;
}

.form-card {
  border-radius: 10px;
  margin-bottom: 18px;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 14px;
}

.card-title .el-icon {
  color: #409eff;
  font-size: 18px;
}

.danger-title {
  color: #f56c6c;
}

.danger-title .el-icon {
  color: #f56c6c;
}

.base-form {
  max-width: 640px;
}

.teach-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.teach-tip {
  margin: 8px 0 0;
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(420px, 1fr));
  gap: 18px;
}

.tool-card {
  border-radius: 10px;
  display: flex;
  flex-direction: column;
}

.tool-card .card-desc {
  color: #606266;
  line-height: 1.8;
  font-size: 14px;
  margin: 0 0 14px;
  flex: 1;
}

.tool-card .card-desc.small {
  color: #909399;
  font-size: 13px;
  margin-top: -6px;
}

.danger-card {
  border-color: #fbc4c4;
  background: #fef0f0;
}

.share-info {
  margin: 4px 0 12px;
}

.share-info p {
  margin: 4px 0;
}
</style>
