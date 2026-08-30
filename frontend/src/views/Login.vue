<template>
  <div class="login-wrap">
    <div class="deco">
      <div class="deco-badge">班</div>
      <h1>班主任工作台</h1>
      <p>学生 · 记录 · 成绩 一站式班级管理</p>
    </div>
    <el-card class="login-card">
      <h2 class="title">欢迎使用</h2>
      <el-tabs v-model="tab">
        <el-tab-pane label="登录" name="login">
          <el-form @submit.prevent>
            <el-form-item>
              <el-input v-model="loginForm.username" placeholder="用户名" size="large" />
            </el-form-item>
            <el-form-item>
              <el-input v-model="loginForm.password" type="password" placeholder="密码" size="large" show-password @keyup.enter="doLogin" />
            </el-form-item>
            <el-form-item style="margin-bottom:10px">
              <el-checkbox v-model="remember">记住我（自动登录，仅限自己的电脑勾选）</el-checkbox>
            </el-form-item>
            <el-button type="primary" size="large" style="width:100%" :loading="loading" @click="doLogin">登 录</el-button>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="注册" name="register">
          <el-form @submit.prevent>
            <el-form-item>
              <el-input v-model="regForm.username" placeholder="用户名（登录用，至少2位）" size="large" />
            </el-form-item>
            <el-form-item>
              <el-input v-model="regForm.display_name" placeholder="姓名（显示用）" size="large" />
            </el-form-item>
            <el-form-item>
              <el-input v-model="regForm.password" type="password" placeholder="密码（至少6位）" size="large" show-password />
            </el-form-item>
            <el-button type="primary" size="large" style="width:100%" :loading="loading" @click="doRegister">注 册</el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>

    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { clearRemembered, getRemembered, setRemembered, setToken } from '../auth'

const router = useRouter()
const tab = ref('login')
const loading = ref(false)
const loginForm = ref({ username: '', password: '' })
const regForm = ref({ username: '', display_name: '', password: '' })
const remember = ref(false)

// 打开登录页时：若本机记住过账号，自动填充并勾选，但绝不自动登录
onMounted(() => {
  const r = getRemembered()
  if (r && r.username) {
    loginForm.value.username = r.username
    loginForm.value.password = r.password || ''
    remember.value = true
  }
})

async function doLogin() {
  if (!loginForm.value.username || !loginForm.value.password) {
    return ElMessage.warning('请输入用户名和密码')
  }
  loading.value = true
  try {
    const { data } = await api.post('/auth/login', loginForm.value)
    setToken(data.token) // token 仅会话级，关浏览器即失效
    if (remember.value) setRemembered(loginForm.value.username, loginForm.value.password)
    else clearRemembered()
    localStorage.setItem('user', JSON.stringify(data.user))
    ElMessage.success(`欢迎，${data.user.display_name}`)
    router.push(data.user.role === 'student' ? '/hw' : '/')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}

async function doRegister() {
  if (regForm.value.username.length < 2 || regForm.value.password.length < 6) {
    return ElMessage.warning('用户名至少2位，密码至少6位')
  }
  loading.value = true
  try {
    const { data } = await api.post('/auth/register', regForm.value)
    setToken(data.token)
    clearRemembered() // 注册不自动记住，避免公用电脑残留
    localStorage.setItem('user', JSON.stringify(data.user))
    ElMessage.success('注册成功，已自动登录')
    router.push(data.user.role === 'student' ? '/hw' : '/')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '注册失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 60px;
  padding: 24px;
  background: linear-gradient(135deg, #1b2c4a 0%, #2b6cb0 60%, #4a90d9 100%);
}
.deco { color: #fff; max-width: 380px; }
.deco-badge {
  width: 64px; height: 64px; border-radius: 16px;
  background: rgba(255,255,255,0.15);
  display: flex; align-items: center; justify-content: center;
  font-size: 34px; font-weight: 700; margin-bottom: 18px;
  border: 1px solid rgba(255,255,255,0.25);
}
.deco h1 { font-size: 28px; margin-bottom: 10px; }
.deco p { font-size: 14px; opacity: 0.85; }
.login-card {
  width: 400px;
  padding: 6px 14px 0;
  border-radius: 14px;
  box-shadow: 0 12px 40px rgba(0,0,0,0.25) !important;
}
.title { text-align: center; margin: 8px 0 20px; color: #1f3858; font-weight: 700; }
.hint { color: #999; font-size: 12px; text-align: center; margin: 16px 0 10px; }
@media (max-width: 800px) {
  .deco { display: none; }
}
</style>
