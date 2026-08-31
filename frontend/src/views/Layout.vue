<template>
  <el-container class="layout">
    <el-aside width="210px" class="aside">
      <div class="logo">班主任工作台</div>
      <el-menu :default-active="route.path" background-color="#001529"
               text-color="#c0c4cc" active-text-color="#fff" @select="handleSelect">
        <template v-if="!isAdmin">
          <el-menu-item index="/dashboard"><el-icon><HomeFilled /></el-icon><span>工作台</span></el-menu-item>
          <el-menu-item index="/students"><el-icon><Notebook /></el-icon><span>学生资料</span></el-menu-item>
          <el-menu-item index="/records"><el-icon><Calendar /></el-icon><span>班级日志</span></el-menu-item>
          <el-menu-item index="/personal"><el-icon><User /></el-icon><span>个人记录</span></el-menu-item>
          <el-menu-item index="/grades"><el-icon><TrendCharts /></el-icon><span>成绩分析</span></el-menu-item>
          <el-menu-item index="/homework"><el-icon><EditPen /></el-icon><span>作业布置</span></el-menu-item>
          <el-menu-item index="/fund"><el-icon><Wallet /></el-icon><span>班费管理</span></el-menu-item>
          <el-menu-item index="/seats"><el-icon><Grid /></el-icon><span>座位表</span></el-menu-item>
          <el-menu-item index="/rollcall"><el-icon><Aim /></el-icon><span>随机点名</span></el-menu-item>
          <el-menu-item index="/duty"><el-icon><AlarmClock /></el-icon><span>值日表</span></el-menu-item>
          <el-menu-item index="/report"><el-icon><DataAnalysis /></el-icon><span>班级报告</span></el-menu-item>
          <el-menu-item index="/reminders"><el-icon><Bell /></el-icon><span>事务提醒</span></el-menu-item>
        </template>
        <el-menu-item index="/announcements" class="ann-menu">
          <el-badge :value="unreadCount > 0 ? unreadCount : ''" :hidden="unreadCount === 0" :offset="[-6, -2]">
            <el-icon><Notification /></el-icon>
          </el-badge>
          <span>公告栏</span>
        </el-menu-item>
        <el-menu-item index="/feedback"><el-icon><ChatDotRound /></el-icon><span>反馈中心</span></el-menu-item>
        <el-menu-item v-if="!isAdmin" index="/settings"><el-icon><Setting /></el-icon><span>班级设置</span></el-menu-item>
        <el-menu-item v-if="me?.role === 'admin'" index="/admin">
          <el-icon><Lock /></el-icon><span>管理后台</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div class="cur-class" v-if="!isAdmin">
          <el-tag v-if="me?.head_class" type="primary" effect="light" round>
            <el-icon><School /></el-icon>&nbsp;班主任：{{ me.head_class.name }}
          </el-tag>
          <el-tag v-else type="warning" effect="light" round>未设置班级</el-tag>
          <template v-if="me?.teach_classes?.length">
            <el-tag type="info" effect="plain" round style="margin-left:8px">
              任教：{{ me.teach_classes.map(c => c.name).join('、') }}
            </el-tag>
          </template>
        </div>
        <el-dropdown @command="onCmd">
          <span class="user">
            <el-avatar :size="28" style="background:#2b6cb0;font-size:13px">
              {{ (me?.display_name || me?.username || '?')[0] }}
            </el-avatar>
            <span class="user-name">{{ me?.display_name || me?.username }}</span>
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="main">
        <router-view v-slot="{ Component }">
          <keep-alive>
            <component :is="Component" />
          </keep-alive>
        </router-view>
      </el-main>
    </el-container>

    <!-- 新公告弹窗：打开平台时有未读公告则提醒 -->
    <el-dialog v-model="annPopupVisible" title="📢 新公告" width="520px" :close-on-click-modal="false">
      <div v-for="a in unreadItems" :key="a.id" class="ann-popup-item">
        <div class="ann-popup-title">{{ a.title }}</div>
        <div v-if="a.content" class="ann-popup-content">{{ a.content }}</div>
        <div class="ann-popup-time">{{ a.created_at }}</div>
      </div>
      <template #footer>
        <el-button @click="annPopupVisible = false">稍后再看</el-button>
        <el-button type="primary" :loading="markingRead" @click="confirmUnread">知道了</el-button>
      </template>
    </el-dialog>
  </el-container>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { clearToken } from '../auth'

const route = useRoute()
const router = useRouter()
const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const isAdmin = computed(() => me.value?.role === 'admin')
const curClass = computed(() => me.value?.head_class ? `班主任：${me.value.head_class.name}` : '未设置班级')

async function refresh() {
  try {
    const { data } = await api.get('/auth/me')
    me.value = data
    localStorage.setItem('user', JSON.stringify(data))
  } catch { /* 已由拦截器处理 */ }
}
onMounted(refresh)

// —— 公告未读：红点 + 打开平台时弹窗 ——
const unreadCount = ref(0)
const unreadItems = ref([])
const annPopupVisible = ref(false)
const markingRead = ref(false)
let annTimer = null

async function loadUnread(showPopup) {
  try {
    const { data } = await api.get('/announcements/unread')
    unreadCount.value = data.count
    unreadItems.value = data.items
    if (showPopup && data.count > 0) annPopupVisible.value = true
  } catch { /* 忽略 */ }
}

async function confirmUnread() {
  const ids = unreadItems.value.map(a => a.id)
  if (!ids.length) { annPopupVisible.value = false; return }
  markingRead.value = true
  try {
    await api.post('/announcements/mark-read', { ids })
    unreadCount.value = 0
    unreadItems.value = []
    annPopupVisible.value = false
  } catch { /* 忽略 */ } finally {
    markingRead.value = false
  }
}

function onAnnouncementsRead() {
  loadUnread(false)
}

onMounted(() => {
  loadUnread(true)
  annTimer = setInterval(() => loadUnread(false), 60000)
  window.addEventListener('announcements-read', onAnnouncementsRead)
})
onBeforeUnmount(() => {
  if (annTimer) clearInterval(annTimer)
  window.removeEventListener('announcements-read', onAnnouncementsRead)
})

function handleSelect(index) {
  // 编程式导航，确保每次点击必跳转，不依赖 el-menu 内部 router 机制
  if (route.path !== index) router.push(index)
}

function onCmd(cmd) {
  if (cmd === 'logout') {
    api.post('/auth/logout').catch(() => {})
    clearToken()
    localStorage.removeItem('user')
    router.push('/login')
    ElMessage.success('已退出登录')
  }
}
</script>

<style scoped>
.layout { height: 100vh; }
.aside {
  background: linear-gradient(180deg, #1b2c4a 0%, #12203a 100%);
}
.logo {
  height: 58px; line-height: 58px; text-align: center;
  color: #fff; font-size: 17px; font-weight: 700;
  letter-spacing: 1px;
  border-bottom: 1px solid rgba(255,255,255,0.08);
}
.aside :deep(.el-menu) {
  border-right: none;
  background: transparent;
}
.aside :deep(.el-menu-item) {
  border-radius: 8px;
  margin: 4px 8px;
  height: 46px;
  line-height: 46px;
}
.aside :deep(.el-menu-item:hover) {
  background: rgba(255,255,255,0.08);
}
.aside :deep(.el-menu-item.is-active) {
  background: #2b6cb0;
  color: #fff !important;
}
.header {
  display: flex; align-items: center; justify-content: space-between;
  background: #fff;
  box-shadow: 0 1px 6px rgba(31, 56, 88, 0.08);
  z-index: 5;
}
.cur-class { display: flex; align-items: center; }
.user {
  cursor: pointer; display: flex; align-items: center; gap: 8px; color: #303133;
  padding: 4px 8px; border-radius: 20px;
  transition: background .15s;
}
.user:hover { background: #f2f5f9; }
.user-name { font-size: 14px; }
.main { overflow: auto; background: #eef1f5; }
.ann-menu :deep(.el-badge .el-icon) { vertical-align: middle; }
.ann-menu > span:last-child { margin-left: 6px; }
.ann-popup-item { padding: 10px 0; border-bottom: 1px dashed #e6eaf0; }
.ann-popup-item:last-child { border-bottom: none; }
.ann-popup-title { font-weight: 700; color: #1f3858; margin-bottom: 6px; }
.ann-popup-content { color: #606266; line-height: 1.7; white-space: pre-wrap; }
.ann-popup-time { color: #909399; font-size: 12px; margin-top: 6px; }
</style>
