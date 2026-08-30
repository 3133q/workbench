<template>
  <router-view />
</template>

<style>
:root {
  --el-color-primary: #2b6cb0;
  --el-color-primary-light-3: #5c94c8;
  --el-color-primary-light-5: #8db8dc;
  --el-color-primary-light-7: #bdd7ec;
  --el-color-primary-light-8: #d6e5f3;
  --el-color-primary-light-9: #eaf2f9;
  --el-color-primary-dark-2: #205a8d;
  --el-border-radius-base: 8px;
}

* { margin: 0; padding: 0; box-sizing: border-box; }
html, body, #app { height: 100%; }
body {
  font-family: "Microsoft YaHei", "PingFang SC", "Helvetica Neue", sans-serif;
  background: #eef1f5;
  color: #303133;
}

/* 卡片统一圆角与柔和阴影 */
.el-card {
  border-radius: 10px;
  border: 1px solid #e6eaf0;
  box-shadow: 0 2px 8px rgba(31, 56, 88, 0.05) !important;
}
.el-card__header {
  font-weight: 600;
  color: #1f3858;
}

/* 页面主标题 */
h2 {
  font-size: 20px;
  color: #1f3858;
  font-weight: 700;
  margin-bottom: 6px;
}

/* 表格美化 */
.el-table {
  --el-table-header-bg-color: #f5f8fc;
  --el-table-header-text-color: #1f3858;
  border-radius: 8px;
}
.el-table th.el-table__cell {
  font-weight: 600;
}

/* 按钮圆角 */
.el-button {
  border-radius: 8px;
}
</style>
