<template>
  <div>
    <h2 style="display:flex;justify-content:space-between;align-items:center">
      <span>作业布置</span>
      <span>
        <el-button type="warning" @click="openShare"><el-icon><View /></el-icon> 学生查看</el-button>
        <el-button type="primary" @click="openAdd"><el-icon><Plus /></el-icon> 布置作业</el-button>
      </span>
    </h2>
    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <el-alert type="info" :closable="false" style="margin-bottom:12px"
                title="在家就能布置作业：填文字说明，或直接传图片/文件（试卷、练习题照片等），设定日期，学生在教室用一个共享账号就能查看。" />

      <el-empty v-if="list.length === 0" description="还没有作业，点右上角「布置作业」" :image-size="90" />
      <div v-else class="hw-list">
        <div v-for="h in list" :key="h.id" class="hw-card">
          <div class="hw-head">
            <span class="hw-title">{{ h.title }}</span>
            <el-tag v-if="h.subject" size="small" type="info" effect="plain">{{ h.subject }}</el-tag>
            <el-button size="small" text type="danger" style="margin-left:auto" @click="remove(h)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
          <div v-if="h.content" class="hw-content">{{ h.content }}</div>
          <div v-if="h.files.length" class="hw-files">
            <div v-for="(f, i) in h.files" :key="i" class="hw-file">
              <img v-if="f.is_img" :src="fileUrl(f.path)" class="hw-img" />
              <a v-else class="hw-link" :href="fileUrl(f.path)" target="_blank">
                <el-icon><Document /></el-icon> {{ f.name }}
              </a>
            </div>
          </div>
          <div class="hw-meta">
            <span>布置：{{ h.assign_date }}</span>
            <span v-if="h.due_date">截止：<b class="due">{{ h.due_date }}</b></span>
            <span style="margin-left:auto;color:#909399">{{ h.created_at }}</span>
          </div>
        </div>
      </div>
    </template>

    <!-- 布置作业 -->
    <el-dialog v-model="addVisible" title="布置作业" width="620px">
      <el-form label-width="70px">
        <el-form-item label="标题" required>
          <el-input v-model="form.title" placeholder="如：第5次语文练习、数学卷订正" />
        </el-form-item>
        <el-form-item label="科目">
          <el-input v-model="form.subject" placeholder="语文 / 数学 …（可留空）" style="width:220px" />
        </el-form-item>
        <el-form-item label="日期">
          <el-date-picker v-model="form.assign_date" type="date" value-format="YYYY-MM-DD" style="width:150px" placeholder="布置日期" />
          <span style="margin:0 6px;color:#909399">至</span>
          <el-date-picker v-model="form.due_date" type="date" value-format="YYYY-MM-DD" style="width:150px" placeholder="截止日期(可选)" />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.content" type="textarea" :rows="3" placeholder="作业要求，文字说明（可选）" />
        </el-form-item>
        <el-form-item label="附件">
          <el-upload :auto-upload="false" multiple :show-file-list="true" :limit="8" accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.txt"
                     v-model:file-list="uploadList">
            <el-button><el-icon><Upload /></el-icon> 上传图片/文件</el-button>
            <template #tip><div class="el-upload__tip">试卷、练习题照片或文档，支持多张</div></template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">发布</el-button>
      </template>
    </el-dialog>

    <!-- 学生查看说明 -->
    <el-dialog v-model="shareVisible" title="学生查看作业" width="520px">
      <el-alert type="warning" :closable="false"
                :title="`学生请用一个共享班级账号登录后，点左侧「作业」菜单即可看到本班作业，或直接记住本页链接。`" />
      <div style="margin-top:14px;text-align:center">
        <el-button type="primary" @click="$router.push('/hw')"><el-icon><View /></el-icon> 打开学生查看页</el-button>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import { getToken } from '../auth'

const me = ref(null)
const list = ref([])
const addVisible = ref(false)
const shareVisible = ref(false)
const saving = ref(false)
const uploadList = ref([])
const form = ref({ title: '', subject: '', assign_date: new Date().toISOString().slice(0, 10), due_date: '', content: '' })

const API = api.defaults.baseURL || ''  // '/api'
function fileUrl(p) {
  // <img> 加载不带 Authorization 头，用 ?token= 传鉴权；API 已含 /api 前缀
  const t = getToken()
  return `${API}/homework/file/${p}?token=${encodeURIComponent(t)}`
}

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (data.head_class) {
    try { list.value = (await api.get('/homework')).data } catch {}
  }
}

function openAdd() {
  uploadList.value = []
  form.value = { title: '', subject: '', assign_date: new Date().toISOString().slice(0, 10), due_date: '', content: '' }
  addVisible.value = true
}

async function save() {
  if (!form.value.title.trim()) return ElMessage.warning('请填写作业标题')
  saving.value = true
  try {
    const fd = new FormData()
    fd.append('title', form.value.title.trim())
    fd.append('subject', form.value.subject.trim())
    fd.append('assign_date', form.value.assign_date || '')
    fd.append('due_date', form.value.due_date || '')
    fd.append('content', form.value.content)
    uploadList.value.forEach(u => { if (u.raw) fd.append('files', u.raw) })
    await api.post('/homework', fd)
    ElMessage.success('作业已发布')
    addVisible.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '发布失败')
  } finally { saving.value = false }
}

async function remove(h) {
  try { await ElMessageBox.confirm(`删除作业「${h.title}」？`, '删除', { type: 'warning' }) } catch { return }
  await api.delete(`/homework/${h.id}`)
  ElMessage.success('已删除')
  load()
}

function openShare() { shareVisible.value = true }

onMounted(load)
</script>

<style scoped>
.hw-list { display: flex; flex-direction: column; gap: 12px; }
.hw-card { background: #fff; border: 1px solid #ebeef5; border-radius: 8px; padding: 14px; }
.hw-head { display: flex; align-items: center; gap: 10px; }
.hw-title { font-weight: 700; font-size: 15px; }
.hw-content { color: #606266; margin: 8px 0; white-space: pre-wrap; }
.hw-files { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }
.hw-img { width: 140px; height: 140px; object-fit: cover; border-radius: 6px; border: 1px solid #ebeef5; cursor: zoom-in; }
.hw-file a { display: inline-flex; align-items: center; gap: 4px; color: #409eff; }
.hw-meta { display: flex; gap: 14px; color: #909399; font-size: 13px; margin-top: 10px; }
.due { color: #e6a23c; }
</style>