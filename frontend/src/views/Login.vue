<template>
    <div class="login-container">
        <div class="login-form">
            <div class="form-title">DramAI</div>

            <div class="form-group">
                <label class="form-label">用户名</label>
                <input v-model="username" type="text" class="form-input" placeholder="请输入用户名">
            </div>

            <div class="form-group">
                <label class="form-label">密码</label>
                <input v-model="password" type="password" class="form-input" placeholder="请输入密码">
            </div>


            <button @click="handleLogin" class="btn-primary" :disabled="loading">
                {{ loading ? '登录中...' : '登录' }}
            </button>

            <div class="form-footer">
                <router-link to="/register">还没有账号？立即注册</router-link>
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
const password = ref('')
const remember = ref(false)
const loading = ref(false)
const error = ref('')

const handleLogin = async () => {
    if (!username.value || !password.value) {
        error.value = '请输入用户名和密码'
        return
    }

    loading.value = true
    error.value = ''

    const result = await authStore.login(username.value, password.value, remember.value)

    if (result.success) {
        router.push('/main/characters')
    } else {
        error.value = result.error
    }

    loading.value = false
}
</script>

<style scoped>
.login-container {
    display: flex;
    justify-content: center;
    align-items: center;
    height: 100vh;
    width: 100vw;
    background: url("../../background/0.jpg") center center no-repeat;
    background-size: cover;
    position: fixed;
    background-attachment: fixed;
    overflow: hidden;
}

.login-form {
    background: rgba(255, 255, 255, 0.7); 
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