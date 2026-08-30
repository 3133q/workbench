<template>
  <div class="fb-page">
    <div class="page-head">
      <h2>反馈中心</h2>
      <p class="page-desc">使用中遇到问题、有新功能想法，都可以在这里提交，管理员会收到通知。</p>
    </div>

    <el-card shadow="never" class="fb-form-card">
      <div class="card-title"><el-icon><ChatDotRound /></el-icon> 提交反馈</div>
      <el-form label-width="90px" style="max-width:640px">
        <el-form-item label="反馈类型">
          <el-select v-model="form.ftype" style="width:200px">
            <el-option label="功能建议" value="建议" />
            <el-option label="问题报告" value="问题" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="反馈内容" required>
          <el-input v-model="form.content" type="textarea" :rows="5"
                    placeholder="描述你遇到的问题或建议，越具体越好" maxlength="1000" show-word-limit />
        </el-form-item>
        <el-form-item label="联系方式">
          <el-input v-model="form.contact" placeholder="选填：手机号 / QQ，方便管理员联系你"
                    style="max-width:320px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="submit">提交反馈</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card shadow="never" class="fb-list-card">
      <div class="card-title"><el-icon><List /></el-icon> 我的反馈</div>
      <el-empty v-if="!mine.length" description="还没有提交过反馈" :image-size="80" />
      <div v-for="fb in mine" :key="fb.id" class="fb-item">
        <div class="fb-item-head">
          <el-tag size="small" :type="fb.ftype === '问题' ? 'danger' : 'primary'" effect="plain">
            {{ fb.ftype }}
          </el-tag>
          <el-tag size="small" :type="fb.status === 'handled' ? 'success' : 'warning'" effect="light">
            {{ fb.status === 'handled' ? '已处理' : '待处理' }}
          </el-tag>
          <span class="fb-time">{{ fb.created_at }}</span>
        </div>
        <div class="fb-content">{{ fb.content }}</div>
        <div v-if="fb.reply" class="fb-reply">
          <b>管理员回复：</b>{{ fb.reply }}
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { onActivated, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'

const form = ref({ ftype: '建议', content: '', contact: '' })
const submitting = ref(false)
const mine = ref([])

async function load() {
  try {
    const { data } = await api.get('/feedback/mine')
    mine.value = data
  } catch { /* 忽略 */ }
}

async function submit() {
  if (!form.value.content.trim()) return ElMessage.warning('请填写反馈内容')
  submitting.value = true
  try {
    await api.post('/feedback', form.value)
    ElMessage.success('反馈已提交，感谢你的意见！')
    form.value = { ftype: form.value.ftype, content: '', contact: '' }
    await load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '提交失败')
  } finally {
    submitting.value = false
  }
}

onMounted(load)
onActivated(load)
</script>

<style scoped>
.fb-page {
  max-width: 860px;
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

.fb-form-card,
.fb-list-card {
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

.fb-item {
  border: 1px solid #e6eaf0;
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 10px;
}

.fb-item-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.fb-time {
  color: #909399;
  font-size: 12px;
  margin-left: auto;
}

.fb-content {
  color: #303133;
  line-height: 1.7;
  white-space: pre-wrap;
}

.fb-reply {
  margin-top: 8px;
  padding: 8px 12px;
  background: #f0f7ff;
  border-radius: 6px;
  color: #2b6cb0;
  line-height: 1.7;
  font-size: 13px;
}
</style>
