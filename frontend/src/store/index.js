import {defineStore} from 'pinia'
import axios from 'axios'

// 配置 axios
axios.defaults.baseURL = 'http://localhost:5000'
axios.defaults.withCredentials = true
axios.defaults.headers.common['Content-Type'] = 'application/json'
axios.defaults.headers.common['Accept'] = 'application/json'

// 注意：请求拦截器和响应拦截器已在 App.vue 中统一配置

export const useAuthStore = defineStore('auth', {
    state: () => ({
        user: null,
        token: localStorage.getItem('token') || null,
        // ========== 新增：缓存认证状态 ==========
        lastChecked: 0,          // 上次验证时间戳（毫秒）
        isValid: false           // 缓存的有效性
    }),

    actions: {
        async login(username, password, remember) {
            try {
                const response = await axios.post('/api/auth/login', {
                    username,
                    password,
                    remember
                })

                this.user = response.data.user
                this.token = 'authenticated'
                localStorage.setItem('token', this.token)

                // 登录成功后重置缓存，下次需要重新验证
                this.lastChecked = 0
                this.isValid = false

                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '登录失败'
                }
            }
        },

        async register(username, email, password) {
            try {
                const response = await axios.post('/api/auth/register', {
                    username,
                    email,
                    password
                })

                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '注册失败'
                }
            }
        },

        async logout() {
            try {
                await axios.post('/api/auth/logout')
            } catch (error) {
                console.error('登出失败:', error)
            }

            this.user = null
            this.token = null
            localStorage.removeItem('token')
            // ========== 新增：重置缓存 ==========
            this.lastChecked = 0
            this.isValid = false
        },

        // ========== 修改：加入缓存逻辑 ==========
        async checkAuth(force = false) {
            const now = Date.now()

            // 非强制刷新且上次验证在 5 分钟内，直接返回缓存结果
            if (!force && this.lastChecked && (now - this.lastChecked < 5 * 60 * 1000)) {
                return this.isValid
            }

            try {
                const response = await axios.get('/api/auth/current', {globalLoading: false})
                this.user = response.data.user
                this.isValid = true
            } catch (error) {
                // 验证失败，执行登出（清空状态）
                this.logout()
                this.isValid = false
            } finally {
                this.lastChecked = now
            }
            return this.isValid
        }
    }
})


export const useCharacterStore = defineStore('characters', {
    state: () => ({
        characters: [],
        currentCharacter: null
    }),

    actions: {
        async fetchCharacters() {
            try {
                const response = await axios.get('/api/characters')
                this.characters = response.data
            } catch (error) {
                console.error('获取角色失败:', error)
            }
        },

        async createCharacter(characterData) {
            try {
                const response = await axios.post('/api/characters', characterData)
                await this.fetchCharacters()
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '创建失败'
                }
            }
        },

        async updateCharacter(id, characterData) {
            try {
                const response = await axios.put(`/api/characters/${id}`, characterData)
                await this.fetchCharacters()
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '更新失败'
                }
            }
        },

        async uploadCharacterAvatar(id, formData) {
            try {
                const response = await axios.post(`/api/characters/${id}/avatar`, formData, {
                    headers: {'Content-Type': 'multipart/form-data'}
                })
                await this.fetchCharacters()
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '上传失败'
                }
            }
        },

        async deleteCharacter(id) {
            try {
                await axios.delete(`/api/characters/${id}`)
                await this.fetchCharacters()
                return {success: true}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '删除失败'
                }
            }
        },

        async trainCharacterDialogue(id, textData, file = null) {
            try {
                let response

                if (file) {
                    // 文件上传方式
                    const formData = new FormData()
                    formData.append('file', file)

                    response = await axios.post(`/api/characters/${id}/train-dialogue`, formData, {
                        headers: {'Content-Type': 'multipart/form-data'}
                    })
                } else {
                    // 文本输入方式
                    response = await axios.post(`/api/characters/${id}/train-dialogue`, {
                        text_data: textData
                    })
                }

                await this.fetchCharacters()
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '台词训练失败'
                }
            }
        },

        async exportCharacter(id) {
            try {
                const response = await axios.get(`/api/characters/${id}/export`)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '导出失败'
                }
            }
        },

        async importCharacter(exportData) {
            try {
                const response = await axios.post('/api/characters/import', exportData)
                await this.fetchCharacters()
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '导入失败'
                }
            }
        }
    }
})

export const useConversationStore = defineStore('conversations', {
    state: () => ({
        conversations: [],
        currentConversation: null,
        messages: []
    }),

    actions: {
        async fetchConversations() {
            try {
                const response = await axios.get('/api/conversations')
                this.conversations = response.data
            } catch (error) {
                console.error('获取对话失败:', error)
            }
        },

        async createConversation(conversationData) {
            try {
                const response = await axios.post('/api/conversations', conversationData)
                await this.fetchConversations()
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '创建失败'
                }
            }
        },

        async fetchConversation(id) {
            try {
                const response = await axios.get(`/api/conversations/${id}`)
                this.currentConversation = response.data
                this.messages = response.data.messages || []
                return {success: true}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取失败'
                }
            }
        },

        async updateConversationStatus(id, status) {
            try {
                const response = await axios.put(`/api/conversations/${id}/status`, {status})
                this.currentConversation.status = status
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '更新失败'
                }
            }
        },

        // 发送用户消息并触发 AI 回应
        async sendUserMessage(conversationId, message) {
            try {
                const response = await axios.post(
                    `/api/conversations/${conversationId}/advance`,
                    {user_input: message}
                )
                await this.fetchConversation(conversationId)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '发送失败'
                }
            }
        },

        // AI 自由对话（无用户输入）
        async advanceConversation(conversationId) {
            try {
                const response = await axios.post(
                    `/api/conversations/${conversationId}/advance`,
                    {}  // 空对象，但会设置正确的 Content-Type
                )
                await this.fetchConversation(conversationId)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '推进失败'
                }
            }
        },

        // ========== 轮询模式 API 方法 ==========

        // Step 1: 准备任务 - 提交用户输入，获取 task_id 和角色列表
        async advancePrepare(conversationId, userInput = null) {
            try {
                const response = await axios.post(
                    `/api/conversations/${conversationId}/advance/prepare`,
                    userInput ? {user_input: userInput} : {},
                    {globalLoading: false}
                )
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '准备任务失败'
                }
            }
        },

        // Step 2: 查询任务状态
        async advanceStatus(conversationId, taskId) {
            try {
                const response = await axios.get(
                    `/api/conversations/${conversationId}/advance/status?task_id=${taskId}`,
                    {globalLoading: false}
                )
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '查询状态失败'
                }
            }
        },

        // Step 3: 执行一步生成
        async advanceExecute(conversationId, taskId) {
            try {
                const response = await axios.post(
                    `/api/conversations/${conversationId}/advance/execute?task_id=${taskId}`,
                    null,
                    {globalLoading: false}
                )
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '执行生成失败'
                }
            }
        },

        // Step 4: 完成任务 - 保存到数据库
        async advanceComplete(conversationId, taskId) {
            try {
                const response = await axios.post(
                    `/api/conversations/${conversationId}/advance/complete?task_id=${taskId}`,
                    null,
                    {globalLoading: false}
                )
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '完成任务失败'
                }
            }
        },

        async deleteConversation(id) {
            try {
                await axios.delete(`/api/conversations/${id}`)
                await this.fetchConversations()
                if (this.currentConversation?.id === id) {
                    this.currentConversation = null
                    this.messages = []
                }
                return {success: true}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '删除失败'
                }
            }
        },

        async getUserMessages(conversationId) {
            try {
                const response = await axios.get(`/api/conversations/${conversationId}/user_messages`)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取失败'
                }
            }
        },

        async getConversationMessages(conversationId) {
            try {
                const response = await axios.get(`/api/conversations/${conversationId}/messages`)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取失败'
                }
            }
        },

        async getConversationCount() {
            try {
                const response = await axios.get('/api/user/conversations/count')
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取失败'
                }
            }
        },

        async testApiConnection(apiConfig) {
            try {
                const response = await axios.post('/api/test/connection', apiConfig)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '连接测试失败'
                }
            }
        }
    }
})

// store/index.js 中的 useSettingsStore 部分

export const useSettingsStore = defineStore('settings', {
    state: () => ({
        settings: null
    }),

    actions: {
        async fetchSettings() {
            try {
                const response = await axios.get('/api/settings')
                this.settings = response.data
            } catch (error) {
                console.error('获取设置失败:', error)
            }
        },

        async saveSettings(settingsData) {
            try {
                const response = await axios.post('/api/settings', settingsData)
                this.settings = response.data.settings
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '保存失败'
                }
            }
        },

        // 添加测试连接方法
        async testConnection(apiConfig) {
            try {
                const response = await axios.post('/api/test/connection', apiConfig)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.message || error.message || '连接测试失败'
                }
            }
        }
    }
})

export const useUserStore = defineStore('user', {
    state: () => ({
        userInfo: null
    }),

    actions: {
        async fetchUserProfile() {
            try {
                const response = await axios.get('/api/user/profile')
                this.userInfo = response.data.user
                return {success: true}
            } catch (error) {
                return {
                    success: false,
                    error: '获取用户信息失败'
                }
            }
        },

        async updateUserProfile(profileData) {
            try {
                const response = await axios.put('/api/user/profile', profileData)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '更新失败'
                }
            }
        },

        async uploadAvatar(formData) {
            try {
                const response = await axios.post('/api/user/avatar', formData, {
                    headers: {'Content-Type': 'multipart/form-data'}
                })
                if (response.data.success && this.userInfo) {
                    this.userInfo.avatar = response.data.avatar_url
                }
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '上传失败'
                }
            }
        },

        async getCharacterCount() {
            try {
                const response = await axios.get('/api/user/characters/count')
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取失败'
                }
            }
        },

        async getUserStats() {
            try {
                const response = await axios.get('/api/user/stats')
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取统计数据失败'
                }
            }
        },

        async getUserCharts() {
            try {
                const response = await axios.get('/api/user/charts')
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取图表数据失败'
                }
            }
        }
    }
})

// AI 工具箱 store
export const useAIToolboxStore = defineStore('aiToolbox', {
    state: () => ({
        // 剧本专家相关
        scriptChats: [],
        currentScriptChat: null,
        currentScriptChatMessages: [],

        // AI 绘图相关
        drawingModels: [],
        drawingHistory: [],

        // AI 配音相关
        voiceModels: [],
        voiceHistory: []
    }),

    actions: {
        // 剧本专家相关方法
        async scriptExpertChat(prompt, chatId = null) {
            try {
                const requestData = {prompt}
                if (chatId) {
                    requestData.chat_id = chatId
                }
                const response = await axios.post('/api/ai-toolbox/script/chat', requestData)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '对话失败'
                }
            }
        },

        async generateScriptOutline(conversationHistory, userInput = '', chatId = null) {
            try {
                const requestData = {conversation_history: conversationHistory}
                // 如果提供了用户输入，也发送它
                if (userInput) {
                    requestData.user_input = userInput
                }
                if (chatId) {
                    requestData.chat_id = chatId
                }
                const response = await axios.post('/api/ai-toolbox/script/generate', requestData)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '生成剧本大纲失败'
                }
            }
        },

        async saveScriptChat(chatData) {
            try {
                const response = await axios.post('/api/ai-toolbox/script/save', chatData)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '保存对话失败'
                }
            }
        },

        async getScriptChats() {
            try {
                const response = await axios.get('/api/ai-toolbox/script/chats')
                this.scriptChats = response.data.chats || []
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取对话列表失败'
                }
            }
        },

        async getScriptChat(chatId) {
            try {
                const response = await axios.get(`/api/ai-toolbox/script/chats/${chatId}`)
                this.currentScriptChat = response.data.chat
                this.currentScriptChatMessages = response.data.messages || []
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取对话详情失败'
                }
            }
        },

        async deleteScriptChat(chatId) {
            try {
                const response = await axios.delete(`/api/ai-toolbox/script/chats/${chatId}`)
                // 从本地列表中移除
                this.scriptChats = this.scriptChats.filter(chat => chat.id !== chatId)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '删除对话失败'
                }
            }
        },

        async updateScriptChatTitle(chatId, title) {
            try {
                const response = await axios.put(`/api/ai-toolbox/script/chats/${chatId}/title`, {title})
                // 更新本地列表
                const chatIndex = this.scriptChats.findIndex(chat => chat.id === chatId)
                if (chatIndex !== -1) {
                    this.scriptChats[chatIndex].title = title
                    this.scriptChats[chatIndex].updated_at = new Date().toISOString()
                }
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '更新标题失败'
                }
            }
        },

        // AI 绘图相关方法
        async uploadDrawingModel(formData) {
            try {
                const response = await axios.post('/api/ai-toolbox/drawing/upload-model', formData, {
                    headers: {'Content-Type': 'multipart/form-data'}
                })
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '上传模型失败'
                }
            }
        },

        async generateImage(params) {
            try {
                const response = await axios.post('/api/ai-toolbox/drawing/generate', params)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '生成图像失败'
                }
            }
        },

        async getDrawingHistory() {
            try {
                const response = await axios.get('/api/ai-toolbox/drawing/history')
                this.drawingHistory = response.data
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取历史记录失败'
                }
            }
        },

        // AI 配音相关方法
        async uploadVoiceModel(formData) {
            try {
                const response = await axios.post('/api/ai-toolbox/voice/upload-model', formData, {
                    headers: {'Content-Type': 'multipart/form-data'}
                })
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '上传音色模型失败'
                }
            }
        },

        async generateVoice(params) {
            try {
                const response = await axios.post('/api/ai-toolbox/voice/generate', params)
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '生成配音失败'
                }
            }
        },

        async getVoiceHistory() {
            try {
                const response = await axios.get('/api/ai-toolbox/voice/history')
                this.voiceHistory = response.data
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '获取历史记录失败'
                }
            }
        },

        // 通用方法
        async testAIConnection() {
            try {
                const response = await axios.get('/api/ai-toolbox/test-connection')
                return {success: true, data: response.data}
            } catch (error) {
                return {
                    success: false,
                    error: error.response?.data?.error || error.message || '测试连接失败'
                }
            }
        }
    }
})

// store/index.js 末尾
export const useAppStore = defineStore('app', {
    state: () => ({
        isGenerating: false
    }),
    actions: {
        setIsGenerating(value) {
            this.isGenerating = value
        }
    }
})
