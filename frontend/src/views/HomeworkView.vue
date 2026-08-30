<template>
  <div class="hwv">
    <div class="hwv-head">
      <h2>{{ clsName ? `${clsName} · 作业` : '作业一览' }}</h2>
      <div v-if="token" class="hwv-right">
        <span class="hwv-user">{{ userLabel }}</span>
        <el-button size="small" @click="logout">退出登录</el-button>
      </div>
    </div>

    <el-alert v-if="!token" type="warning" :closable="false" show-icon
              title="请先登录。学生在教室可共用一个共享班级账号查看作业。" />

    <el-empty v-else-if="loaded && list.length === 0" description="班级还没有布置作业" :image-size="90" />
    <div v-else-if="list.length" class="hwv-list">
      <div v-for="h in list" :key="h.id" class="hwv-card">
        <div class="hwv-row">
          <span class="hwv-title">{{ h.title }}</span>
          <el-tag v-if="h.subject" size="small" type="info" effect="plain">{{ h.subject }}</el-tag>
        </div>
        <div v-if="h.content" class="hwv-content">{{ h.content }}</div>
        <div v-if="h.files.length" class="hwv-files">
          <div v-for="(f, i) in h.files" :key="i" class="hwv-file">
            <el-image v-if="f.is_img" :src="fileUrl(f.path)" :preview-src-list="h.files.filter(x => x.is_img).map(x => fileUrl(x.path))"
                      fit="cover" class="hwv-img" preview-teleported />
            <a v-else class="hwv-link" :href="fileUrl(f.path)" target="_blank">
              <el-icon><Document /></el-icon> {{ f.name }}
            </a>
          </div>
        </div>
        <div class="hwv-meta">
          <span>布置：{{ h.assign_date }}</span>
          <span v-if="h.due_date">截止：<b class="due">{{ h.due_date }}</b></span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { clearToken, getToken } from '../auth'

const router = useRouter()

const token = ref(getToken())
const userLabel = ref('')
const clsName = ref('')
const loaded = ref(false)
const list = ref([])

const API = api.defaults.baseURL || ''  // '/api'
function fileUrl(p) {
  // <img>/<el-image> 加载不带 Authorization 头，用 ?token= 传鉴权；API 已含 /api 前缀
  const t = getToken()
  return `${API}/homework/file/${p}?token=${encodeURIComponent(t)}`
}

async function load() {
  const user = JSON.parse(localStorage.getItem('user') || 'null')
  if (user) userLabel.value = user.display_name || user.username
  try {
    const { data } = await api.get('/auth/me')
    userLabel.value = data.display_name || data.username
    clsName.value = data.head_class?.name || ''
    if (data.head_class) {
      const res = await api.get('/homework/student/view', { params: { class_id: data.head_class.id } })
      clsName.value = res.data.class?.name || ''
      list.value = res.data.items
    }
    loaded.value = true
  } catch {
    loaded.value = true
  }
}

async function logout() {
  api.post('/auth/logout').catch(() => {})
  clearToken()
  localStorage.removeItem('user')
  token.value = ''
  ElMessage.success('已退出登录')
  router.push('/login')
}

onMounted(load)
</script>

<style scoped>
.hwv { padding: 20px; max-width: 900px; margin: 0 auto; }
.hwv-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.hwv-right { display: flex; align-items: center; gap: 10px; }
.hwv-user { color: #909399; font-size: 13px; }
.hwv-list { display: flex; flex-direction: column; gap: 12px; }
.hwv-card { background: #fff; border: 1px solid #ebeef5; border-radius: 8px; padding: 14px; }
.hwv-row { display: flex; align-items: center; gap: 10px; }
.hwv-title { font-weight: 700; font-size: 15px; }
.hwv-content { color: #606266; margin: 8px 0; white-space: pre-wrap; }
.hwv-files { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }
.hwv-img { width: 150px; height: 150px; border-radius: 6px; border: 1px solid #ebeef5; }
.hwv-link { display: inline-flex; align-items: center; gap: 4px; color: #409eff; }
.hwv-meta { display: flex; gap: 14px; color: #909399; font-size: 13px; margin-top: 10px; }
.due { color: #e6a23c; }
</style>