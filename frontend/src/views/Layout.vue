<template>
  <el-container class="layout">
    <el-aside width="210px" class="aside">
      <div class="logo">班主任工作台</div>
      <el-menu :default-active="route.path" background-color="#001529"
               text-color="#c0c4cc" active-text-color="#fff" @select="handleSelect">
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
        <el-menu-item index="/settings"><el-icon><Setting /></el-icon><span>班级设置</span></el-menu-item>
        <el-menu-item v-if="me?.role === 'admin'" index="/admin">
          <el-icon><Lock /></el-icon><span>管理后台</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div class="cur-class">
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
  </el-container>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { clearToken } from '../auth'

const route = useRoute()
const router = useRouter()
const me = ref(JSON.parse(localStorage.getItem('user') || 'null'))
const curClass = computed(() => me.value?.head_class ? `班主任：${me.value.head_class.name}` : '未设置班级')

async function refresh() {
  try {
    const { data } = await api.get('/auth/me')
    me.value = data
    localStorage.setItem('user', JSON.stringify(data))
  } catch { /* 已由拦截器处理 */ }
}
onMounted(refresh)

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
</style>
