// 登录态管理：
// - token 只存 sessionStorage：关掉标签页/浏览器即失效，每次打开都是登录页
// - 「记住我」= 记住账号密码（localStorage），打开登录页时自动填充，但不会自动登录，
//   想登别人的账号直接改即可。教室等公用电脑不勾选记住我，就不会有任何残留。

const TOKEN_KEY = 'token'
const REMEMBER_KEY = 'remembered_account'

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token)
  localStorage.removeItem(TOKEN_KEY) // 清理旧的持久 token
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(TOKEN_KEY)
}

// —— 记住我的账号密码（仅本机自动填充用）——
export function getRemembered() {
  try {
    return JSON.parse(localStorage.getItem(REMEMBER_KEY) || 'null')
  } catch {
    return null
  }
}

export function setRemembered(username, password) {
  localStorage.setItem(REMEMBER_KEY, JSON.stringify({ username, password }))
}

export function clearRemembered() {
  localStorage.removeItem(REMEMBER_KEY)
}
