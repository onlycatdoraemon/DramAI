<template>
    <div class="settings-container">
        <div class="settings-form">
            <h2>基础设置</h2>

            <el-form :model="settingsForm" label-width="120px" label-position="top">
                <el-form-item label="API Key" required>
                    <el-input
                        v-model="settingsForm.api_key"
                        type="password"
                        placeholder="请输入API Key"
                        show-password
                    />
                    <div class="form-tip">用于访问大模型服务的API密钥</div>
                </el-form-item>

                <el-form-item label="Base URL" required>
                    <el-input
                        v-model="settingsForm.base_url"
                        placeholder="请输入API基础URL"
                    />
                    <div class="form-tip">例如：https://dashscope.aliyuncs.com/compatible-mode/v1</div>
                </el-form-item>

                <el-form-item label="模型名称" required>
                    <el-input
                        v-model="settingsForm.model_name"
                        placeholder="请输入模型名称"
                    />
                    <div class="form-tip">例如：qwen3-max、gpt-4等</div>
                </el-form-item>

                <el-form-item label="Temperature">
                    <el-slider
                        v-model="settingsForm.temperature"
                        :min="0"
                        :max="2"
                        :step="0.1"
                        show-input
                    />
                    <div class="form-tip">控制生成文本的随机性，值越大越随机</div>
                </el-form-item>

                <el-form-item label="Max Tokens">
                    <el-input-number
                        v-model="settingsForm.max_tokens"
                        :min="100"
                        :max="4000"
                        :step="100"
                    />
                    <div class="form-tip">控制生成文本的最大长度</div>
                </el-form-item>

                <el-form-item>
                    <el-button type="primary" @click="saveSettings" :loading="loading">
                        保存设置
                    </el-button>
                    <el-button @click="testConnection" :loading="testing">
                        测试连接
                    </el-button>
                </el-form-item>
            </el-form>

            <div v-if="testResult" class="test-result">
                <div :class="['result-message', testResult.success ? 'success' : 'error']">
                    {{ testResult.message }}
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useSettingsStore } from '../store'

const settingsStore = useSettingsStore()

const settingsForm = ref({
    api_key: '',
    base_url: '',
    model_name: 'qwen3-max',
    temperature: 0.7,
    max_tokens: 2000
})

const loading = ref(false)
const testing = ref(false)
const testResult = ref(null)

onMounted(async () => {
    await settingsStore.fetchSettings()
    if (settingsStore.settings) {
        settingsForm.value = { ...settingsForm.value, ...settingsStore.settings }
    }
})

const saveSettings = async () => {
    if (!settingsForm.value.api_key || !settingsForm.value.base_url || !settingsForm.value.model_name) {
        ElMessage.error('请填写完整信息')
        return
    }

    loading.value = true

    const result = await settingsStore.saveSettings(settingsForm.value)

    if (result.success) {
        ElMessage.success('设置保存成功')
    } else {
        ElMessage.error(result.error || '保存失败')
    }

    loading.value = false
}

const testConnection = async () => {
    if (!settingsForm.value.api_key) {
        ElMessage.error('请先填写API Key')
        return
    }

    if (!settingsForm.value.base_url) {
        ElMessage.error('请填写Base URL')
        return
    }

    testing.value = true
    testResult.value = null

    try {
        // 使用store中的测试方法
        const result = await settingsStore.testConnection({
            api_key: settingsForm.value.api_key,
            base_url: settingsForm.value.base_url,
            model_name: settingsForm.value.model_name
        })

        if (result.success) {
            testResult.value = {
                success: true,
                message: result.data.message || '连接测试成功！API配置正确。'
            }
            ElMessage.success('连接测试成功')
        } else {
            testResult.value = {
                success: false,
                message: result.error || '连接测试失败'
            }
            ElMessage.error(result.error || '连接测试失败')
        }
    } catch (error) {
        console.error('测试连接失败:', error)
        testResult.value = {
            success: false,
            message: `连接测试失败: ${error.message}`
        }
        ElMessage.error('连接测试失败')
    } finally {
        testing.value = false
    }
}
</script>

<style scoped>
.settings-container {
    padding: 30px;
    flex: 1;
    overflow-y: auto;
}

.settings-form {
    max-width: 800px;
    margin: 0 auto;
    background: white;
    padding: 40px;
    border-radius: 12px;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.settings-form h2 {
    margin-bottom: 30px;
    color: #333;
    font-size: 24px;
    font-weight: 500;
}

.form-tip {
    color: #666;
    font-size: 12px;
    margin-top: 5px;
}

.test-result {
    margin-top: 20px;
    padding: 15px;
    border-radius: 8px;
}

.result-message {
    padding: 10px 15px;
    border-radius: 6px;
    font-size: 14px;
}

.result-message.success {
    background: #e8f5e9;
    color: #2e7d32;
    border: 1px solid #c8e6c9;
}

.result-message.error {
    background: #ffebee;
    color: #c62828;
    border: 1px solid #ffcdd2;
}
</style>