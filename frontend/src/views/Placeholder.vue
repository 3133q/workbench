<template>
  <div>
    <h2>{{ title }}</h2>
    <el-empty description="该模块正在开发中，敬请期待" style="margin-top:40px" />
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const title = computed(() => route.meta.title || '')
</script>
