<template>
  <div>
    <h2 style="display:flex;justify-content:space-between;align-items:center">
      <span>班费管理</span>
      <span>
        <el-button type="success" @click="openAdd('income')"><el-icon><Plus /></el-icon> 记收入</el-button>
        <el-button type="danger" @click="openAdd('expense')"><el-icon><Minus /></el-icon> 记支出</el-button>
      </span>
    </h2>
    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <!-- 结余总览 -->
      <div class="sum-row">
        <div class="sum-card in">
          <div class="sum-label">总收入</div>
          <div class="sum-val">¥{{ summary.income.toFixed(2) }}</div>
        </div>
        <div class="sum-card out">
          <div class="sum-label">总支出</div>
          <div class="sum-val">¥{{ summary.expense.toFixed(2) }}</div>
        </div>
        <div class="sum-card bal">
          <div class="sum-label">当前结余</div>
          <div class="sum-val" :class="{ neg: summary.balance < 0 }">¥{{ summary.balance.toFixed(2) }}</div>
        </div>
      </div>

      <el-empty v-if="summary.count === 0" description="还没有班费记录，点右上角记账" :image-size="90" />

      <!-- 流水列表 -->
      <div v-else class="fund-list">
        <div v-for="f in list" :key="f.id" class="fund-card">
          <div class="fund-main">
            <div class="fund-type" :class="f.ftype">
              {{ f.ftype === 'income' ? '收' : '支' }}
            </div>
            <div class="fund-info">
              <div class="fund-title">
                {{ f.title || '（无备注）' }}
                <el-button size="small" text type="danger" style="margin-left:6px" @click="remove(f)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
              <div class="fund-meta">
                <span v-if="f.fund_date">{{ f.fund_date }}</span>
                <span v-if="f.handler">经手人：{{ f.handler }}</span>
                <span v-if="f.created_at">录入：{{ f.created_at }}</span>
              </div>
            </div>
            <div class="fund-amount" :class="f.ftype">
              {{ f.ftype === 'income' ? '+' : '-' }}¥{{ f.amount.toFixed(2) }}
            </div>
          </div>
          <!-- 发票图片 -->
          <div v-if="f.invoice" class="fund-invoice">
            <el-image :src="invUrl(f.invoice)" fit="cover" class="inv-img"
                      :preview-src-list="[invUrl(f.invoice)]" preview-teleported />
            <span class="inv-tip">发票/凭证</span>
          </div>
        </div>
      </div>
    </template>

    <!-- 记账弹窗 -->
    <el-dialog v-model="addVisible" :title="form.ftype === 'income' ? '记一笔收入' : '记一笔支出'" width="560px">
      <el-form label-width="80px">
        <el-form-item label="金额" required>
          <el-input-number v-model="form.amount" :min="0.01" :precision="2" :step="10" style="width:200px" />
          <span style="margin-left:8px;color:#909399">元</span>
        </el-form-item>
        <el-form-item label="用途">
          <el-input v-model="form.title" :placeholder="form.ftype === 'income' ? '如：班费收缴、卖废品收入' : '如：班服、打印资料、活动费用'" />
        </el-form-item>
        <el-form-item label="经手人">
          <el-input v-model="form.handler" placeholder="谁经手的（可留空）" style="width:220px" />
        </el-form-item>
        <el-form-item label="日期">
          <el-date-picker v-model="form.fund_date" type="date" value-format="YYYY-MM-DD" style="width:180px" placeholder="选择日期" />
        </el-form-item>
        <el-form-item label="发票/凭证">
          <el-upload :auto-upload="false" :show-file-list="true" :limit="1" accept="image/*"
                     v-model:file-list="invoiceList" :on-change="onInvoiceChange">
            <el-button><el-icon><Picture /></el-icon> 上传发票图片</el-button>
            <template #tip><div class="el-upload__tip">收据、发票等凭证照片，支持 jpg/png</div></template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import { getToken } from '../auth'

const me = ref(null)
const list = ref([])
const summary = ref({ income: 0, expense: 0, balance: 0, count: 0 })
const addVisible = ref(false)
const saving = ref(false)
const invoiceList = ref([])
const invoiceRaw = ref(null)
const form = reactive({ ftype: 'income', amount: 100, title: '', handler: '', fund_date: '' })

const API = api.defaults.baseURL || '' // '/api'
function invUrl(p) {
  // <img>/<el-image> 加载不带 Authorization 头，用 ?token= 传鉴权；API 已含 /api 前缀
  const t = getToken()
  return `${API}/fund/invoice/${p}?token=${encodeURIComponent(t)}`
}

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (data.head_class) {
    try {
      const res = await api.get('/fund')
      list.value = res.data.items
      summary.value = res.data.summary
    } catch { /* 忽略 */ }
  }
}

function openAdd(ftype) {
  form.ftype = ftype
  form.amount = 100
  form.title = ''
  form.handler = ''
  form.fund_date = ''
  invoiceList.value = []
  invoiceRaw.value = null
  addVisible.value = true
}

function onInvoiceChange(file) {
  invoiceRaw.value = file.raw || null
}

async function save() {
  if (!form.amount || form.amount <= 0) return ElMessage.warning('请输入金额')
  saving.value = true
  try {
    const fd = new FormData()
    fd.append('ftype', form.ftype)
    fd.append('amount', String(form.amount))
    fd.append('title', form.title)
    fd.append('handler', form.handler)
    fd.append('fund_date', form.fund_date || '')
    if (invoiceRaw.value) fd.append('invoice', invoiceRaw.value)
    await api.post('/fund', fd)
    ElMessage.success('已保存')
    addVisible.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally { saving.value = false }
}

async function remove(f) {
  try { await ElMessageBox.confirm(`删除这笔${f.ftype === 'income' ? '收入' : '支出'}（${f.title || f.amount}）？`, '删除', { type: 'warning' }) } catch { return }
  await api.delete(`/fund/${f.id}`)
  ElMessage.success('已删除')
  load()
}

onMounted(load)
</script>

<style scoped>
.sum-row { display: flex; gap: 14px; margin-bottom: 16px; }
.sum-card {
  flex: 1; max-width: 240px; background: #fff; border-radius: 10px; padding: 16px 20px;
  border: 1px solid #ebeef5;
}
.sum-card.in { border-top: 3px solid #67c23a; }
.sum-card.out { border-top: 3px solid #f56c6c; }
.sum-card.bal { border-top: 3px solid #409eff; }
.sum-label { color: #909399; font-size: 13px; }
.sum-val { font-size: 24px; font-weight: 700; margin-top: 6px; color: #303133; }
.sum-val.neg { color: #f56c6c; }
.fund-list { display: flex; flex-direction: column; gap: 10px; }
.fund-card {
  background: #fff; border: 1px solid #ebeef5; border-radius: 8px; padding: 12px 16px;
  display: flex; align-items: center; gap: 16px;
}
.fund-main { flex: 1; display: flex; align-items: center; gap: 14px; min-width: 0; }
.fund-type {
  width: 40px; height: 40px; border-radius: 50%; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: 18px; font-weight: 700; color: #fff;
}
.fund-type.income { background: #67c23a; }
.fund-type.expense { background: #f56c6c; }
.fund-info { flex: 1; min-width: 0; }
.fund-title { font-weight: 600; display: flex; align-items: center; }
.fund-meta { color: #909399; font-size: 12px; margin-top: 4px; display: flex; gap: 14px; flex-wrap: wrap; }
.fund-amount { font-size: 18px; font-weight: 700; white-space: nowrap; }
.fund-amount.income { color: #67c23a; }
.fund-amount.expense { color: #f56c6c; }
.fund-invoice { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
.inv-img { width: 64px; height: 64px; border-radius: 6px; border: 1px solid #ebeef5; cursor: zoom-in; }
.inv-tip { color: #909399; font-size: 12px; }
</style>
