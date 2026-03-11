<template>
  <div class="register-container">
    <div class="register-form">
      <div class="form-title">注册新账号</div>

      <div class="form-group">
        <label class="form-label">用户名</label>
        <input v-model="username" type="text" class="form-input" placeholder="请输入用户名">
        <div class="form-tip">3-20个字符，只能包含字母、数字和下划线</div>
      </div>

      <div class="form-group">
        <label class="form-label">邮箱</label>
        <input v-model="email" type="email" class="form-input" placeholder="请输入邮箱">
        <div class="form-tip">用于找回密码和接收通知</div>
      </div>

      <div class="form-group">
        <label class="form-label">密码</label>
        <input v-model="password" type="password" class="form-input" placeholder="请输入密码">
        <div class="form-tip">至少8个字符,请包含英文，数字，符号等确保安全性</div>
      </div>

      <div class="form-group">
        <label class="form-label">确认密码</label>
        <input v-model="confirmPassword" type="password" class="form-input" placeholder="请再次输入密码">
      </div>

      <button @click="handleRegister" class="btn-primary" :disabled="loading">
        {{ loading ? '注册中...' : '注册' }}
      </button>

      <div class="form-footer">
        <router-link to="/login">已有账号？立即登录</router-link>
      </div>

      <div v-if="error" class="error-message">{{ error }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store'

const router = useRouter()
const authStore = useAuthStore()

const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const loading = ref(false)
const error = ref('')

const validateInputs = () => {
  if (!username.value || !email.value || !password.value || !confirmPassword.value) {
    error.value = '请填写所有字段'
    return false
  }

  if (username.value.length < 3 || username.value.length > 20) {
    error.value = '用户名长度应为3-20个字符'
    return false
  }

  if (!/^[a-zA-Z0-9_]+$/.test(username.value)) {
    error.value = '用户名只能包含字母、数字和下划线'
    return false
  }

  if (!/^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(email.value)) {
    error.value = '邮箱格式不正确'
    return false
  }

  if (password.value.length < 8) {
    error.value = '密码至少需要8个字符'
    return false
  }

  if (password.value !== confirmPassword.value) {
    error.value = '两次输入的密码不一致'
    return false
  }

  return true
}

const handleRegister = async () => {
  if (!validateInputs()) {
    return
  }

  loading.value = true
  error.value = ''

  const result = await authStore.register(username.value, email.value, password.value)

  if (result.success) {
    // 注册成功后自动登录
    const loginResult = await authStore.login(username.value, password.value, false)
    if (loginResult.success) {
      router.push('/main/characters')
    } else {
      error.value = '注册成功，但自动登录失败：' + loginResult.error
    }
  } else {
    error.value = result.error
  }

  loading.value = false
}
</script>

<style scoped>
.register-container {
    display: flex;
    justify-content: center;
    align-items: center;
    height: 100vh;
    width: 100vw;
    background: url("../../background/1.jpg") center center no-repeat;
    background-size: cover;
    position: fixed;
    background-attachment: fixed;
    overflow: hidden;
}

.register-form {
    background: rgba(255, 255, 255, 0.8); 
    padding: 40px;
    border-radius: 12px;
    box-shadow: 0 10px 40px rgba(0, 0, 0, 0.1);
    width: 400px;
}

.form-title {
  font-size: 28px;
  font-weight: 600;
  margin-bottom: 30px;
  text-align: center;
  color: #333;
}

.form-tip {
  color: #666;
  font-size: 12px;
  margin-top: 5px;
}

.form-footer {
  margin-top: 20px;
  text-align: center;
}

.form-footer a {
  color: #07c160;
  text-decoration: none;
  font-size: 14px;
}

.form-footer a:hover {
  text-decoration: underline;
}

.error-message {
  margin-top: 15px;
  padding: 10px;
  background: #fee;
  color: #c33;
  border-radius: 6px;
  font-size: 14px;
  text-align: center;
}
</style>