<!-- App.vue -->
<template>
  <div id="app">
    <router-view />

    <!-- 全局加载状态 -->
    <div v-if="globalLoading" class="global-loading">
      <RainbowCatLoading />
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import RainbowCatLoading from './components/RainbowCatLoading.vue'
import { useAuthStore } from './store' // 导入 auth store

const router = useRouter()
const route = useRoute()
const globalLoading = ref(false)

// 配置axios拦截器
axios.defaults.baseURL = 'http://localhost:5000'
axios.defaults.withCredentials = true

// 请求拦截器
axios.interceptors.request.use(
  config => {
    // 添加认证 token
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    // 确保 POST/PUT 请求都有正确的 Content-Type
    if (config.method === 'post' || config.method === 'put') {
      if (!config.headers['Content-Type']) {
        config.headers['Content-Type'] = 'application/json'
      }
    }
    // 显示全局加载（除非明确禁用）
    if (config.globalLoading !== false) {
      globalLoading.value = true
    }
    return config
  },
  error => {
    globalLoading.value = false
    return Promise.reject(error)
  }
)

// 响应拦截器
axios.interceptors.response.use(
  response => {
    globalLoading.value = false
    return response
  },
  error => {
    globalLoading.value = false

    const status = error.response?.status

    if (status === 401) {
      // 未授权，跳转到登录页
      localStorage.removeItem('token')
      ElMessage.error('登录已过期，请重新登录')
      router.push('/login')
    } else if (status === 403) {
      ElMessage.error('没有权限访问')
    } else if (status === 404) {
      ElMessage.error('请求的资源不存在')
    } else if (status >= 500) {
      ElMessage.error('服务器错误，请稍后重试')
    } else if (error.message === 'Network Error') {
      ElMessage.error('网络连接失败，请检查网络设置')
    }

    return Promise.reject(error)
  }
)

// 监听路由变化
watch(() => route.fullPath, () => {
  // 滚动到顶部
  window.scrollTo(0, 0)
})

// ========== 新增：预热认证缓存 ==========
onMounted(() => {
  const authStore = useAuthStore()
  if (authStore.token) {
    // 调用 checkAuth 会缓存用户信息，且内部已禁用全局 loading
    authStore.checkAuth()
  }
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif;
  background-color: #f0f0f0;
  height: 100vh;
  max-width: 100%;
  overflow-x: hidden;
}

#app {
  height: 100vh;
  position: relative;
}

/* 全局加载样式 */
.global-loading {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(255, 255, 255, 0.8);
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  z-index: 9999;
}

.loading-text {
  color: #333;
  font-size: 18px;
  font-weight: 500;
  margin-top: 20px;
  animation: fade-pulse 2s infinite;
}

@keyframes fade-pulse {
  0%, 100% { opacity: 0.7; }
  50% { opacity: 1; }
}

/* 自定义滚动条样式 */
::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 4px;
}

::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

/* 全局链接样式 */
a {
  color: #07c160;
  text-decoration: none;
  transition: color 0.3s;
}

a:hover {
  color: #06ad56;
  text-decoration: underline;
}

/* 全局按钮样式 */
.btn {
  display: inline-block;
  padding: 10px 20px;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.3s;
  text-align: center;
}

.btn-primary {
  background-color: #07c160;
  color: white;
}

.btn-primary:hover {
  background-color: #06ad56;
}

.btn-primary:disabled {
  background-color: #ccc;
  cursor: not-allowed;
}

.btn-secondary {
  background-color: #f0f0f0;
  color: #333;
}

.btn-secondary:hover {
  background-color: #e6e6e6;
}

.btn-danger {
  background-color: #f56c6c;
  color: white;
}

.btn-danger:hover {
  background-color: #e65c5c;
}

/* 全局表单样式 */
.form-group {
  margin-bottom: 20px;
}

.form-label {
  display: block;
  margin-bottom: 8px;
  font-weight: 500;
  color: #333;
}

.form-control {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 14px;
  transition: border 0.3s;
}

.form-control:focus {
  outline: none;
  border-color: #07c160;
  box-shadow: 0 0 0 2px rgba(7, 193, 96, 0.1);
}

/* 全局消息样式 */
.message-success {
  background-color: #f0f9eb;
  color: #67c23a;
  border: 1px solid #e1f3d8;
  padding: 10px 15px;
  border-radius: 6px;
  margin-bottom: 15px;
}

.message-error {
  background-color: #fef0f0;
  color: #f56c6c;
  border: 1px solid #fde2e2;
  padding: 10px 15px;
  border-radius: 6px;
  margin-bottom: 15px;
}

.message-warning {
  background-color: #fdf6ec;
  color: #e6a23c;
  border: 1px solid #faecd8;
  padding: 10px 15px;
  border-radius: 6px;
  margin-bottom: 15px;
}

.message-info {
  background-color: #f4f4f5;
  color: #909399;
  border: 1px solid #e9e9eb;
  padding: 10px 15px;
  border-radius: 6px;
  margin-bottom: 15px;
}

/* 全局卡片样式 */
.card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  margin-bottom: 20px;
}

.card-title {
  font-size: 18px;
  font-weight: 500;
  margin-bottom: 15px;
  color: #333;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .card {
    padding: 15px;
    margin-bottom: 15px;
  }

  .btn {
    padding: 8px 16px;
    font-size: 13px;
  }

  .form-control {
    padding: 8px 10px;
  }

  .loading-text {
    font-size: 16px;
    margin-top: 15px;
  }
}

/* 动画效果 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.slide-fade-enter-active {
  transition: all 0.3s ease-out;
}

.slide-fade-leave-active {
  transition: all 0.3s cubic-bezier(1, 0.5, 0.8, 1);
}

.slide-fade-enter-from,
.slide-fade-leave-to {
  transform: translateY(20px);
  opacity: 0;
}
</style>
