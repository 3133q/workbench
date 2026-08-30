<template>
  <div>
    <h2>随机点名</h2>
    <el-alert v-if="!me?.head_class" type="warning" :closable="false" show-icon
              title="请先在「班级设置」里设置班主任班级。" />

    <template v-else>
      <div style="display:flex;gap:16px;align-items:flex-start">
        <el-card style="flex:1">
          <el-form inline>
            <el-form-item label="范围">
              <el-select v-model="scope" style="width:120px" @change="resetCall">
                <el-option label="全班" value="" />
                <el-option label="男生" value="男" />
                <el-option label="女生" value="女" />
              </el-select>
            </el-form-item>
            <el-form-item label="抽取人数">
              <el-input-number v-model="count" :min="1" :max="10" />
            </el-form-item>
            <el-form-item label="排除已点名">
              <el-switch v-model="excludeCalled" />
            </el-form-item>
            <el-form-item>
              <el-button type="danger" size="large" :loading="rolling" @click="start">
                {{ rolling ? '点名中…' : '开始点名' }}
              </el-button>
              <el-button @click="resetCall">重置</el-button>
            </el-form-item>
          </el-form>

          <div class="stage" :class="{ rolling }">
            <template v-if="rolling">
              <div v-for="n in count" :key="n" class="slot slot-anim">
                <div class="slot-name">{{ rollNames[n - 1] || '…' }}</div>
              </div>
            </template>
            <template v-else-if="result.length">
              <div v-for="(s, i) in result" :key="s.id" class="slot slot-hit">
                <div class="slot-name">{{ s.name }}</div>
                <div class="slot-sub">{{ s.seat_no }}号{{ s.gender }}</div>
              </div>
            </template>
            <div v-else class="empty-tip">点击「开始点名」随机抽取</div>
          </div>

          <el-divider content-position="left">本轮已点名</el-divider>
          <div class="called-list">
            <el-tag v-for="s in calledList" :key="s.id" closable size="small"
                    @close="removeCalled(s)" style="margin:0 6px 6px 0">
              {{ s.name }}
            </el-tag>
            <span v-if="calledList.length === 0" style="color:#c0c4cc;font-size:13px">暂无</span>
          </div>
        </el-card>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '../api'

const me = ref(null)
const students = ref([])
const scope = ref('')
const count = ref(1)
const excludeCalled = ref(true)
const rolling = ref(false)
const rollNames = ref([])
const result = ref([])
const called = ref([])

const pool = computed(() => {
  let list = students.value
  if (scope.value) list = list.filter(s => s.gender === scope.value)
  if (excludeCalled.value) {
    const ids = new Set(called.value.map(s => s.id))
    list = list.filter(s => !ids.has(s.id))
  }
  return list
})

const calledList = computed(() => {
  const ids = new Set(called.value.map(s => s.id))
  return students.value.filter(s => ids.has(s.id))
})

async function load() {
  const { data } = await api.get('/auth/me')
  me.value = data
  if (data.head_class) {
    const res = await api.get('/students', { params: { status: '在读', size: 300 } })
    students.value = res.data.items
  }
}

function shuffle(arr) {
  const a = [...arr]
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[a[i], a[j]] = [a[j], a[i]]
  }
  return a
}

let timer = null
function start() {
  const poolNow = pool.value
  if (poolNow.length === 0) {
    return result.value.length
      ? start()
      : (rolling.value = false, rollNames.value = [], result.value = [])
  }
  const n = Math.min(count.value, poolNow.length)
  result.value = []
  rolling.value = true
  rollNames.value = Array(n).fill('…')
  let ticks = 0
  clearInterval(timer)
  timer = setInterval(() => {
    const sample = shuffle(poolNow).slice(0, n)
    rollNames.value = sample.map(s => s.name)
    ticks++
    if (ticks > 18) {
      clearInterval(timer)
      rolling.value = false
      const chosen = shuffle(poolNow).slice(0, n)
      result.value = chosen
      for (const s of chosen) {
        if (!called.value.some(c => c.id === s.id)) called.value.push(s)
      }
    }
  }, 70)
}

function resetCall() {
  clearInterval(timer)
  rolling.value = false
  result.value = []
  rollNames.value = []
  called.value = []
}

function removeCalled(s) {
  called.value = called.value.filter(c => c.id !== s.id)
}

onMounted(load)
</script>

<style scoped>
.stage {
  min-height: 200px;
  display: flex;
  gap: 20px;
  align-items: center;
  justify-content: center;
  background: #f7f9fc;
  border-radius: 12px;
  margin-top: 8px;
}
.slot {
  width: 130px;
  height: 110px;
  border-radius: 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: #fff;
  box-shadow: 0 2px 10px rgba(0,0,0,.06);
}
.slot-anim { border: 2px solid #f56c6c; animation: pulse .7s infinite alternate; }
.slot-hit { border: 2px solid #67c23a; animation: pop .3s ease; }
.slot-name { font-size: 24px; font-weight: 700; color: #303133; }
.slot-sub { font-size: 12px; color: #909399; margin-top: 6px; }
.empty-tip { color: #c0c4cc; font-size: 15px; }
.called-list { min-height: 30px; }
@keyframes pulse { from { transform: scale(1); } to { transform: scale(1.05); } }
@keyframes pop { from { transform: scale(.8); opacity: .5; } to { transform: scale(1); opacity: 1; } }
</style>
