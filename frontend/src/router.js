import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from './auth'

const routes = [
  { path: '/login', component: () => import('./views/Login.vue') },
  { path: '/hw', component: () => import('./views/HomeworkView.vue'), meta: { auth: true } },
  {
    path: '/',
    component: () => import('./views/Layout.vue'),
    meta: { auth: true },
    children: [
      { path: '', redirect: () => {
        const user = JSON.parse(localStorage.getItem('user') || 'null')
        return user?.role === 'admin' ? '/admin' : '/dashboard'
      } },
      { path: 'dashboard', component: () => import('./views/Dashboard.vue') },
      { path: 'students', component: () => import('./views/Students.vue') },
      { path: 'records', component: () => import('./views/Records.vue') },
      { path: 'personal', component: () => import('./views/Personal.vue') },
      { path: 'grades', component: () => import('./views/grades/Grades.vue') },
      { path: 'grades/student/:stuId', component: () => import('./views/grades/GradesStudent.vue') },
      { path: 'homework', component: () => import('./views/Homework.vue') },
      { path: 'fund', component: () => import('./views/Fund.vue') },
      { path: 'seats', component: () => import('./views/Seats.vue') },
      { path: 'rollcall', component: () => import('./views/RollCall.vue') },
      { path: 'duty', component: () => import('./views/Duty.vue') },
      { path: 'report', component: () => import('./views/Report.vue') },
      { path: 'reminders', component: () => import('./views/Reminders.vue') },
      { path: 'announcements', component: () => import('./views/Announcements.vue') },
      { path: 'feedback', component: () => import('./views/Feedback.vue') },
      { path: 'settings', component: () => import('./views/Settings.vue') },
      { path: 'admin', component: () => import('./views/Admin.vue'), meta: { admin: true } },
    ],
  },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  const token = getToken()
  const user = JSON.parse(localStorage.getItem('user') || 'null')
  if (to.meta.auth && !token) return '/login'
  if (to.path === '/login' && token) return user?.role === 'student' ? '/hw' : '/'
  // 学生共享账号只能看作业查看页，其它页面一律拦截
  if (user && user.role === 'student' && to.path !== '/hw') return '/hw'
  if (to.meta.admin) {
    if (!user || user.role !== 'admin') return '/'
  }
  return true
})

export default router
