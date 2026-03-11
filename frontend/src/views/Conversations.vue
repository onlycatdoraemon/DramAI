<template>
  <div class="conversations-container">
    <!-- 左侧对话列表 -->
    <div class="conversations-list">
      <div class="list-header">
        <h2>对话列表</h2>
        <el-button type="primary" @click="showCreateDialog = true">
          <el-icon>
            <Plus/>
          </el-icon>
          新建对话
        </el-button>
      </div>

      <div class="search-box">
        <el-input
            v-model="searchQuery"
            placeholder="搜索对话..."
            :prefix-icon="Search"
        />
      </div>

      <div class="conversations-items">
        <div
            v-for="conversation in filteredConversations"
            :key="conversation.id"
            :class="['conversation-item', { active: currentConversation?.id === conversation.id, disabled: isGenerating }]"
            @click="selectConversation(conversation)"
        >
          <div class="conversation-avatar">
            <el-tag :type="getConversationTypeTag(conversation.conversation_type)" size="small">
              {{ getConversationTypeText(conversation.conversation_type) }}
            </el-tag>
          </div>
          <div class="conversation-info">
            <div class="conversation-title">{{ conversation.title }}</div>
            <div class="conversation-status">
              <el-tag :type="getStatusType(conversation.status)" size="small">
                {{ getStatusText(conversation.status) }}
              </el-tag>
            </div>
            <div class="conversation-preview">
              {{ truncateText(conversation.background, 50) }}
            </div>
            <div class="conversation-time">
              {{ formatRelativeTime(conversation.updated_at) }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧对话详情 -->
    <div class="conversation-detail" v-if="currentConversation">
      <div class="chat-header">
        <div class="header-left">
          <div class="chat-title">{{ currentConversation.title }}</div>
          <div class="chat-subtitle">
            <el-tag :type="getConversationTypeTag(currentConversation.conversation_type)" size="small">
              {{ getConversationTypeText(currentConversation.conversation_type) }}
            </el-tag>
            <span class="background-text">背景：{{ currentConversation.background }}</span>
            <span v-if="currentConversation.player_role" class="player-role-info">
              你正在扮演：{{ currentConversation.player_role.name }}
            </span>
          </div>
        </div>
        <div class="header-right">
          <el-button
              type="success"
              @click="advanceConversation"
              :disabled="isGenerating || currentConversation.status === 'completed' || currentConversation.conversation_type !== 'agent_to_agent'"
          >
            <el-icon>
              <Right/>
            </el-icon>
            推进对话
          </el-button>
          <el-button
              type="danger"
              @click="deleteCurrentConversation"
              :disabled="isGenerating"
          >
            <el-icon>
              <Delete/>
            </el-icon>
            删除
          </el-button>
        </div>
      </div>

      <div class="chat-messages" ref="messagesContainer">
        <div
            v-for="message in messages"
            :key="message.id"
            :class="['message-wrapper', getMessageWrapperClass(message)]"
        >
          <!-- 角色消息（AI角色） -->
          <div v-if="message.role === 'character'" class="character-message">
            <!-- 左侧头像 -->
            <div class="message-avatar" @click="showCharacterInfo(message.character_id)">
              <img
                  v-if="getCharacterAvatar(message.character_id)"
                  :src="getCharacterAvatar(message.character_id)"
                  class="avatar-img"
                  :alt="getCharacterName(message.character_id)"
              />
              <div v-else class="avatar-placeholder">
                {{ getCharacterInitial(message.character_id) }}
              </div>
            </div>

            <!-- 右侧气泡框 -->
            <div class="message-content-wrapper">
              <div class="message-sender">
                {{ getCharacterName(message.character_id) }}
              </div>
              <div class="message-bubble character-bubble"
                   @mouseenter="showVoiceControls = message.id"
                   @mouseleave="showVoiceControls = null">
                <div class="bubble-content">
                  <!-- 如果有动作描述，显示在对话上方 -->
                  <div v-if="message.action" class="message-action">
                    <span class="action-icon">💪</span> {{ message.action }}
                  </div>
                  <div class="message-text message-text-spaced">{{ message.content }}</div>
                  <!-- 已生成语音提示 -->
                  <div v-if="message.audio_path" class="voice-generated-hint">
                    <el-icon>
                      <Headset/>
                    </el-icon>
                    <span>语音已生成</span>
                  </div>
                </div>
                <div class="bubble-arrow character-arrow"></div>
                <!-- 语音操作按钮组（放在气泡右下角） -->
                <div class="voice-actions-in-bubble" v-if="message.role === 'character'">
                  <!-- 播放按钮 -->
                  <el-button
                      v-if="message.audio_path"
                      type="info"
                      size="small"
                      circle
                      class="voice-btn-in-bubble"
                      @click.stop="playAudio(message)"
                      :loading="playingMessageId === message.id"
                      :disabled="isGenerating"
                      title="播放语音"
                  >
                    <el-icon>
                      <VideoPlay/>
                    </el-icon>
                  </el-button>
                  <!-- 生成语音按钮 -->
                  <el-button
                      type="primary"
                      size="small"
                      circle
                      class="voice-btn-in-bubble"
                      @click.stop="generateVoice(message)"
                      :loading="generatingMessageId === message.id"
                      :disabled="isGenerating"
                      title="生成语音"
                      v-else
                  >
                    <el-icon>
                      <Microphone/>
                    </el-icon>
                  </el-button>
                </div>
              </div>
              <div class="message-time">{{ formatMessageTime(message.created_at) }}</div>
            </div>
          </div>

          <!-- 用户消息 - 已修改，使用扮演角色信息 -->
          <div v-else-if="message.role === 'user'" class="user-message">
            <!-- 左侧气泡框 -->
            <div class="message-content-wrapper user-content-wrapper">
              <div class="message-sender user-sender">
                {{ getCharacterInfo(message)?.name || currentUser?.username }}
              </div>
              <div class="message-bubble user-bubble">
                <div class="bubble-content">
                  <div class="message-text">{{ message.content }}</div>
                </div>
                <div class="bubble-arrow user-arrow"></div>
              </div>
              <div class="message-time">{{ formatMessageTime(message.created_at) }}</div>
            </div>

            <!-- 右侧头像 - 使用扮演角色头像或用户头像 -->
            <div class="message-avatar user-avatar" @click="showUserProfile">
              <img
                  v-if="getCharacterInfo(message)?.avatar"
                  :src="getFullAvatarUrl(getCharacterInfo(message).avatar)"
                  class="avatar-img"
                  :alt="getCharacterInfo(message)?.name"
              />
              <img
                  v-else-if="currentUser?.avatar"
                  :src="getFullAvatarUrl(currentUser.avatar)"
                  class="avatar-img"
                  :alt="currentUser?.username"
              />
              <div v-else class="avatar-placeholder user-avatar-placeholder">
                {{ (getCharacterInfo(message)?.name || currentUser?.username)?.charAt(0) || '我' }}
              </div>
            </div>
          </div>

          <!-- 旁白/系统消息（居中显示） -->
          <div v-else-if="message.role === 'narrator'" class="narrator-message">
            <div class="narrator-content">
              <div class="narrator-icon">🎬</div>
              <div class="narrator-text">{{ message.content }}</div>
              <div class="message-time narrator-time">{{ formatMessageTime(message.created_at) }}</div>
            </div>
          </div>
        </div>

        <!-- 生成状态条 -->
        <div v-if="generationStatus.isVisible" class="generation-status">
          <div class="status-card">
            <div class="status-avatar">
              <!-- 准备中类型：显示齿轮图标 -->
              <div v-if="generationStatus.type === 'scene'" class="status-scene-icon">🎬</div>
              <div v-else-if="generationStatus.type === 'preparing'" class="status-preparing-icon">⚙️</div>
              <!-- 角色类型：有头像则显示头像，否则显示占位符 -->
              <template v-else-if="generationStatus.avatar">
                <img :src="generationStatus.avatar" class="status-avatar-img"/>
              </template>
              <div v-else class="status-avatar-placeholder">
                {{ generationStatus.characterName?.charAt(0) || '角' }}
              </div>
            </div>
            <div class="status-content">
              <div class="status-text">
                <span v-if="generationStatus.type === 'character'">{{ generationStatus.characterName }} 回复生成中</span>
                <span v-else-if="generationStatus.type === 'scene'">下一幕场景生成中</span>
                <span v-else-if="generationStatus.type === 'user_message'">用户消息发送中</span>
                <span v-else-if="generationStatus.type === 'preparing'">准备中...</span>
              </div>
              <div class="status-progress">
                <div class="progress-bar">
                  <div class="progress-fill" :style="{ width: generationStatus.progress + '%' }"></div>
                </div>
                <span class="progress-percentage">{{ generationStatus.progress }}%</span>
              </div>
            </div>
            <div class="status-spinner">
              <svg class="spinner" viewBox="0 0 50 50">
                <circle class="spinner-track" cx="25" cy="25" r="20"></circle>
                <circle class="spinner-fill" cx="25" cy="25" r="20"></circle>
              </svg>
            </div>
          </div>
        </div>
      </div>

      <div class="chat-controls">
        <!-- 用户参与模式：显示文本输入框和发送按钮 -->
        <div class="control-buttons"
             v-if="currentConversation.conversation_type === 'user_participated' && currentConversation.status === 'active'">
          <div class="user-input-section">
            <el-input
                v-model="userMessage"
                type="textarea"
                :rows="3"
                placeholder="输入你的对话..."
                class="user-input"
                @keyup.enter.ctrl="sendUserMessage"
                :disabled="isGenerating"
            />
            <div class="input-buttons">
              <el-button type="primary" @click="sendUserMessage" :disabled="isGenerating">
                参与Agent对话
              </el-button>
              <el-button @click="advanceConversation" :disabled="isGenerating">
                不参与自由对话
              </el-button>
            </div>
          </div>
        </div>

        <!-- Agent自由对话模式：只显示推进按钮 -->
        <div class="control-buttons"
             v-else-if="currentConversation.conversation_type === 'agent_to_agent' && currentConversation.status === 'active'">
          <el-button type="primary" @click="advanceConversation" :disabled="isGenerating">
            继续故事
          </el-button>
        </div>

        <!-- 对话已暂停或完成 -->
        <div class="control-buttons" v-else>
          <el-button type="primary" @click="resumeConversation" v-if="currentConversation.status === 'paused'"
                     :disabled="isGenerating">
            恢复对话
          </el-button>
          <el-tag type="info" v-if="currentConversation.status === 'completed'">
            对话已结束
          </el-tag>
        </div>
      </div>
    </div>

    <!-- 没有选中对话的提示 -->
    <div class="no-conversation" v-else>
      <div class="empty-state">
        <el-icon size="90">
          <ChatDotRound/>
        </el-icon>
        <h3>选择一个对话开始</h3>
        <p>从左侧选择对话，或创建新的对话</p>
        <el-button type="primary" @click="showCreateDialog = true">
          创建新对话
        </el-button>
      </div>
    </div>

    <!-- 创建对话对话框 -->
    <el-dialog
        v-model="showCreateDialog"
        title="创建新对话"
        width="600px"
    >
      <el-form :model="conversationForm" label-width="100px">
        <el-form-item label="对话类型" required>
          <el-radio-group v-model="conversationForm.conversation_type">
            <el-radio label="agent_to_agent">Agent自由对话</el-radio>
            <el-radio label="user_participated">用户参与对话</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="对话标题" required>
          <el-input
              v-model="conversationForm.title"
              placeholder="请输入对话标题"
          />
        </el-form-item>

        <el-form-item label="故事背景" required>
          <el-input
              v-model="conversationForm.background"
              type="textarea"
              :rows="3"
              placeholder="描述故事的整体背景"
          />
        </el-form-item>

        <el-form-item label="初始场景" required>
          <el-input
              v-model="conversationForm.initial_scene"
              type="textarea"
              :rows="3"
              placeholder="描述故事开始时的场景"
          />
        </el-form-item>

        <el-form-item label="结束场景（可选）">
          <el-input
              v-model="conversationForm.final_scene"
              type="textarea"
              :rows="3"
              placeholder="描述故事希望达到的结束场景（不填写则持续对话）"
          />
        </el-form-item>

        <el-form-item label="演绎步数">
          <el-input-number
              v-model="conversationForm.max_rounds"
              :min="1"
              :max="100"
              placeholder="最大对话轮数"
              style="width: 100%"
          />
          <div class="form-tip">
            默认值为10步。如果设置结束场景，建议限制幕数。
          </div>
        </el-form-item>

        <el-form-item label="选择角色" required>
          <el-select
              v-model="conversationForm.character_ids"
              multiple
              placeholder="请选择角色"
              style="width: 100%"
              popper-class="character-select-dropdown"
          >
            <el-option
                v-for="character in characters"
                :key="character.id"
                :label="character.name"
                :value="character.id"
            >
              <div style="display: flex; align-items: center;">
                <div class="select-avatar">
                  <img v-if="character.avatar" :src="getAvatarUrl(character.avatar)"
                       style="width: 30px; height: 30px; border-radius: 15px; object-fit: cover;">
                  <div v-else
                       style="width: 30px; height: 30px; border-radius: 15px; background: #07c160; color: white; display: flex; align-items: center; justify-content: center;">
                    {{ character.name.charAt(0) }}
                  </div>
                </div>
                <div style="margin-left: 10px;">
                  <div>{{ character.name }}</div>
                  <div style="font-size: 12px; color: #999;">
                    {{ character.gender }} | {{ character.description.substring(0, 20) }}...
                  </div>
                </div>
              </div>
            </el-option>
          </el-select>
          <div class="form-tip" v-if="conversationForm.character_ids.length > 0">
            已选择 {{ conversationForm.character_ids.length }} 个角色
          </div>
        </el-form-item>

        <!-- 新增：扮演角色选择（仅在用户参与模式时显示） -->
        <el-form-item label="扮演角色" v-if="conversationForm.conversation_type === 'user_participated'" required>
          <el-select
              v-model="conversationForm.player_role_id"
              placeholder="请选择你要扮演的角色"
              style="width: 100%"
              popper-class="character-select-dropdown"
          >
            <el-option
                v-for="character in userCharacters"
                :key="character.id"
                :label="character.name"
                :value="character.id"
            >
              <div style="display: flex; align-items: center;">
                <div class="select-avatar">
                  <img v-if="character.avatar" :src="getAvatarUrl(character.avatar)"
                       style="width: 30px; height: 30px; border-radius: 15px; object-fit: cover;">
                  <div v-else
                       style="width: 30px; height: 30px; border-radius: 15px; background: #409eff; color: white; display: flex; align-items: center; justify-content: center;">
                    {{ character.name.charAt(0) }}
                  </div>
                </div>
                <div style="margin-left: 10px;">
                  <div>{{ character.name }}</div>
                  <div style="font-size: 12px; color: #999;">
                    {{ character.gender }} | {{ character.description.substring(0, 20) }}...
                  </div>
                </div>
              </div>
            </el-option>
          </el-select>
          <div class="form-tip">选择你在这个对话中要扮演的角色</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showCreateDialog = false">取消</el-button>
          <el-button type="primary" @click="createConversation" :loading="creating">
            创建
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import {ref, onMounted, computed, nextTick, watch, onUnmounted} from 'vue'
import {useRouter} from 'vue-router'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  Plus,
  Search,
  Right,
  Delete,
  ChatDotRound,
  VideoPlay,
  Microphone,
  Headset
} from '@element-plus/icons-vue'
import {useConversationStore} from '../store'
import {useCharacterStore} from '../store'
import {useAuthStore} from '../store'
import {useAppStore} from '../store'

const appStore = useAppStore()
// ========== 初始化和变量声明 ==========
const router = useRouter()
const conversationStore = useConversationStore()
const characterStore = useCharacterStore()
const authStore = useAuthStore()

// 响应式变量
const searchQuery = ref('')
const showCreateDialog = ref(false)
const creating = ref(false)
const messagesContainer = ref(null)
const userMessage = ref('')

// 表单数据
const conversationForm = ref({
  title: '',
  background: '',
  initial_scene: '',
  final_scene: '',
  max_rounds: 10,
  character_ids: [],
  conversation_type: 'agent_to_agent',
  player_role_id: null // 新增：扮演角色ID
})

// ========== 计算属性 ==========
const characters = computed(() => characterStore.characters)
const conversations = computed(() => conversationStore.conversations)
const currentConversation = computed(() => conversationStore.currentConversation)
const messages = computed(() => conversationStore.messages)
const currentUser = computed(() => {
  if (!authStore.user) {
    console.warn('authStore.user 为 null/undefined，使用默认用户对象')
    return {
      id: null,
      username: '未登录用户',
      avatar: null
    }
  }
  return authStore.user
})

// 计算用户角色列表（排除已选择的对话角色）
const userCharacters = computed(() => {
  if (!characters.value) return []

  // 如果已经选择了对话角色，从用户角色中排除这些角色
  const selectedIds = conversationForm.value.character_ids || []
  return characters.value.filter(char => !selectedIds.includes(char.id))
})

// 过滤对话列表
const filteredConversations = computed(() => {
  if (!searchQuery.value) return conversations.value
  const query = searchQuery.value.toLowerCase()
  return conversations.value.filter(conv =>
      conv.title.toLowerCase().includes(query) ||
      conv.background.toLowerCase().includes(query)
  )
})

// ========== 生命周期钩子 ==========
onMounted(async () => {
  // 页面加载时获取数据
  await Promise.all([
    conversationStore.fetchConversations(),
    characterStore.fetchCharacters()
  ])

  // 添加键盘事件监听
  window.addEventListener('keydown', handleKeyDown)
})

onUnmounted(() => {
  // 清理键盘事件监听
  window.removeEventListener('keydown', handleKeyDown)
})

// ========== 监听器 ==========
// 监听对话角色选择变化，如果选择的扮演角色在对话角色中，则清空
watch(() => conversationForm.value.character_ids, (newVal) => {
  if (newVal.includes(conversationForm.value.player_role_id)) {
    conversationForm.value.player_role_id = null
    ElMessage.warning('扮演角色不能同时是对话角色，已清空扮演角色选择')
  }
})

// 监听对话类型变化，如果切换到AI自由对话，清空扮演角色
watch(() => conversationForm.value.conversation_type, (newVal) => {
  if (newVal === 'agent_to_agent') {
    conversationForm.value.player_role_id = null
  }
})

// 监听消息变化，自动滚动到底部
watch(messages, () => {
  nextTick(() => {
    scrollToBottom()
  })
}, {deep: true})

// ========== URL处理函数 ==========
/**
 * 获取头像完整URL
 * @param {string} avatarPath - 头像路径
 * @returns {string} 完整头像URL
 */
const getAvatarUrl = (avatarPath) => {
  if (!avatarPath) return ''
  if (avatarPath.startsWith('data:') || avatarPath.startsWith('http')) {
    return avatarPath
  }
  return `http://localhost:5000${avatarPath}`
}

/**
 * 获取完整头像URL（用户）
 * @param {string} avatarPath - 头像路径
 * @returns {string} 完整头像URL
 */
const getFullAvatarUrl = (avatarPath) => getAvatarUrl(avatarPath)

// ========== 对话类型和状态函数 ==========
/**
 * 获取对话类型标签样式
 * @param {string} type - 对话类型
 * @returns {string} Element Plus标签类型
 */
const getConversationTypeTag = (type) => {
  const types = {
    'agent_to_agent': 'success',
    'user_participated': 'primary'
  }
  return types[type] || 'info'
}

/**
 * 获取对话类型文本
 * @param {string} type - 对话类型
 * @returns {string} 对话类型文本
 */
const getConversationTypeText = (type) => {
  const texts = {
    'agent_to_agent': 'AI对话',
    'user_participated': '用户参与'
  }
  return texts[type] || '未知类型'
}

/**
 * 获取状态标签样式
 * @param {string} status - 对话状态
 * @returns {string} Element Plus标签类型
 */
const getStatusType = (status) => {
  const types = {
    'active': 'success',
    'paused': 'warning',
    'completed': 'info'
  }
  return types[status] || 'info'
}

/**
 * 获取状态文本
 * @param {string} status - 对话状态
 * @returns {string} 状态文本
 */
const getStatusText = (status) => {
  const texts = {
    'active': '进行中',
    'paused': '已暂停',
    'completed': '已完成'
  }
  return texts[status] || '未知状态'
}

// ========== 时间格式化函数 ==========
/**
 * 格式化相对时间
 * @param {string} timestamp - 时间戳
 * @returns {string} 格式化后的时间
 */
const formatRelativeTime = (timestamp) => {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  const now = new Date()
  const diff = now - date

  if (diff < 60000) { // 1分钟内
    return '刚刚'
  } else if (diff < 3600000) { // 1小时内
    return `${Math.floor(diff / 60000)}分钟前`
  } else if (diff < 86400000) { // 1天内
    return `${Math.floor(diff / 3600000)}小时前`
  } else if (diff < 604800000) { // 1周内
    return `${Math.floor(diff / 86400000)}天前`
  } else {
    return date.toLocaleDateString('zh-CN')
  }
}

/**
 * 格式化消息时间
 * @param {string} timestamp - 时间戳
 * @returns {string} 格式化后的时间
 */
const formatMessageTime = (timestamp) => {
  if (!timestamp) return ''
  return new Date(timestamp).toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit'
  })
}

// ========== 文本处理函数 ==========
/**
 * 截断文本并添加省略号
 * @param {string} text - 原始文本
 * @param {number} length - 最大长度
 * @returns {string} 截断后的文本
 */
const truncateText = (text, length) => {
  if (!text) return ''
  return text.length > length ? `${text.substring(0, length)}...` : text
}

// ========== 角色相关函数 ==========
/**
 * 获取角色名称
 * @param {number} characterId - 角色ID
 * @returns {string} 角色名称
 */
const getCharacterName = (characterId) => {
  if (!characterId) return '旁白'
  const character = characters.value.find(c => c.id === characterId)
  return character ? character.name : '未知角色'
}

/**
 * 获取角色头像
 * @param {number} characterId - 角色ID
 * @returns {string} 角色头像URL
 */
const getCharacterAvatar = (characterId) => {
  if (!characterId) return ''
  const character = characters.value.find(c => c.id === characterId)
  if (!character) return ''
  return getFullAvatarUrl(character.avatar)
}

/**
 * 获取角色名称首字母
 * @param {number} characterId - 角色ID
 * @returns {string} 首字母
 */
const getCharacterInitial = (characterId) => {
  if (!characterId) return '旁'
  const character = characters.value.find(c => c.id === characterId)
  return character ? character.name.charAt(0) : '?'
}

/**
 * 获取角色信息（新增：用于用户消息的扮演角色信息）
 * @param {Object} message - 消息对象
 * @returns {Object|null} 角色信息
 */
const getCharacterInfo = (message) => {
  // 如果是用户消息，使用扮演角色的信息
  if (message.role === 'user') {
    if (currentConversation.value?.player_role) {
      return {
        name: currentConversation.value.player_role.name,
        avatar: currentConversation.value.player_role.avatar,
        id: currentConversation.value.player_role.id
      }
    }
  }
  // 如果是角色消息，使用原有逻辑
  if (message.character_id) {
    const character = characters.value.find(c => c.id === message.character_id)
    return character ? {
      name: character.name,
      avatar: character.avatar,
      id: character.id
    } : null
  }
  return null
}

// ========== 对话操作函数 ==========
/**
 * 选择对话
 * @param {Object} conversation - 对话对象
 */
const selectConversation = async (conversation) => {
  // 生成期间禁止切换对话
  if (isGenerating.value) {
    ElMessage.warning('生成期间不能切换对话')
    return
  }

  const result = await conversationStore.fetchConversation(conversation.id)
  if (result.success) {
    nextTick(() => {
      scrollToBottom()
    })
  }
}

/**
 * 创建对话
 */
const createConversation = async () => {
  // 验证表单
  const requiredFields = ['title', 'background', 'initial_scene', 'character_ids']
  const missingFields = requiredFields.filter(field => !conversationForm.value[field])

  // 如果是用户参与模式，额外验证扮演角色
  if (conversationForm.value.conversation_type === 'user_participated') {
    if (!conversationForm.value.player_role_id) {
      missingFields.push('player_role_id')
    }
  }

  if (missingFields.length > 0) {
    ElMessage.error(`请填写完整信息，缺少：${missingFields.join(', ')}`)
    return
  }

  creating.value = true

  try {
    const result = await conversationStore.createConversation(conversationForm.value)

    if (result.success) {
      ElMessage.success('对话创建成功')
      showCreateDialog.value = false

      // 重置表单
      conversationForm.value = {
        title: '',
        background: '',
        initial_scene: '',
        final_scene: '',
        max_rounds: 10,
        character_ids: [],
        conversation_type: 'agent_to_agent',
        player_role_id: null
      }

      // 自动选中新创建的对话
      await selectConversation(result.data.conversation)
    } else {
      ElMessage.error(result.error || '创建失败')
    }
  } catch (error) {
    ElMessage.error('创建对话时出错')
  } finally {
    creating.value = false
  }
}

/**
 * 推进对话（AI角色自动交互）
 */
const advanceConversation = async () => {
  if (!currentConversation.value) return
  // 开始生成
  appStore.setIsGenerating(true)
  isGenerating.value = true
  // 显示状态条并立即滚动
  generationStatus.value.isVisible = true
  await nextTick() // 或 nextTick(scrollToBottom)
  scrollToBottom()
  try {
    // 先显示准备状态
    generationStatus.value = {
      isVisible: true,
      type: 'preparing',
      characterName: '',
      characterId: null,
      avatar: '',
      progress: 10
    }

    // Step 1: 准备任务
    const prepareResult = await conversationStore.advancePrepare(
        currentConversation.value.id,
        null // 自由对话，无用户输入
    )

    if (!prepareResult.success) {
      throw new Error(prepareResult.error || '准备任务失败')
    }

    const {task_id, characters: characterOrder} = prepareResult.data

    currentTaskId.value = task_id

    // Step 2: 循环生成每个角色的回复
    for (let i = 0; i < characterOrder.length; i++) {
      const character = characterOrder[i]  // { id, name, avatar }
      const characterId = character.id

      // 在调用 API 之前更新状态条显示当前生成的角色
      generationStatus.value = {
        isVisible: true,
        type: 'character',
        characterName: character ? character.name : '未知角色',
        characterId: characterId,
        avatar: character ? getFullAvatarUrl(character.avatar) : '',
        progress: 20 + Math.round(((i) / characterOrder.length) * 60)
      }

      // Step 2a: 执行生成
      const executeResult = await conversationStore.advanceExecute(
          currentConversation.value.id,
          task_id
      )

      if (!executeResult.success) {
        throw new Error(executeResult.error || '生成失败')
      }

      // Step 2b: 获取生成的消息并添加到消息列表
      const {message, completed} = executeResult.data

      if (message) {
        // 为消息分配一个临时唯一 ID（如果后端没有返回）
        if (!message.id || message.id === -1) {
          message.id = 'temp_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
        }
        // 将新消息添加到消息列表
        conversationStore.messages.push(message)
      }

      // 如果任务已完成，退出循环
      if (completed) {
        break
      }

      // 短暂延迟，让用户看到进度变化
      await new Promise(resolve => setTimeout(resolve, 300))
    }

    // Step 3: 生成场景
    generationStatus.value = {
      isVisible: true,
      type: 'scene',
      characterName: '',
      characterId: null,
      avatar: '',
      progress: 90
    }

    const sceneExecuteResult = await conversationStore.advanceExecute(
        currentConversation.value.id,
        task_id
    )

    if (sceneExecuteResult.success && sceneExecuteResult.data.scene) {
      // 创建旁白消息
      const sceneMessage = {
        role: 'narrator',
        content: sceneExecuteResult.data.scene,
        character_id: null,
        created_at: new Date().toISOString(),
        id: 'scene_' + Date.now()
      }
      conversationStore.messages.push(sceneMessage)
    }

    // Step 4: 完成任务
    generationStatus.value = {
      isVisible: true,
      type: 'scene',
      characterName: '',
      characterId: null,
      avatar: '',
      progress: 100
    }

    const completeResult = await conversationStore.advanceComplete(
        currentConversation.value.id,
        task_id
    )

    if (!completeResult.success) {
      console.warn('完成任务失败，但消息已显示')
    }

    // 重新拉取整个对话，更新消息列表（此时数据库已保存）
    await conversationStore.fetchConversation(currentConversation.value.id)

    // 隐藏状态条
    setTimeout(() => {
      generationStatus.value.isVisible = false
    }, 1000)

    ElMessage.success('对话已推进')
    nextTick(() => {
      scrollToBottom()
    })

  } catch (error) {
    console.error('推进对话失败:', error)
    ElMessage.error(error.message || '推进对话时出错')

    // 发生错误时重置状态
    if (currentTaskId.value) {
      try {
        await conversationStore.advanceComplete(
            currentConversation.value.id,
            currentTaskId.value
        )
      } catch (e) {
        console.warn('清理任务失败:', e)
      }
    }
  } finally {
    // 结束生成
    appStore.setIsGenerating(false)
    isGenerating.value = false
    currentTaskId.value = null
    generationStatus.value.isVisible = false
  }
}

/**
 * 发送用户消息
 */
const sendUserMessage = async () => {
  if (!userMessage.value.trim() || !currentConversation.value) {
    ElMessage.warning('消息内容不能为空')
    return
  }
  // 开始生成
  appStore.setIsGenerating(true)
  isGenerating.value = true
  // 显示状态条并立即滚动
  generationStatus.value.isVisible = true
  await nextTick() // 或 nextTick(scrollToBottom)
  scrollToBottom()
  try {
    // 立即将用户消息添加到消息列表（优化用户体验）
    const userMessageData = {
      role: 'user',
      content: userMessage.value.trim(),
      character_id: currentConversation.value.player_role?.id || null,
      created_at: new Date().toISOString(),
      id: 'user_' + Date.now()
    }
    conversationStore.messages.push(userMessageData)

    // 清空输入框
    const messageToSend = userMessage.value.trim()
    userMessage.value = ''

    // 显示用户消息发送状态
    generationStatus.value = {
      isVisible: true,
      type: 'user_message',
      characterName: '',
      characterId: null,
      avatar: '',
      progress: 10
    }

    // Step 1: 准备任务（包含用户输入）
    const prepareResult = await conversationStore.advancePrepare(
        currentConversation.value.id,
        messageToSend
    )

    if (!prepareResult.success) {
      throw new Error(prepareResult.error || '准备任务失败')
    }

    const {task_id, characters: characterOrder} = prepareResult.data
    currentTaskId.value = task_id

    // Step 2: 循环生成每个角色的回复
    for (let i = 0; i < characterOrder.length; i++) {
      const character = characterOrder[i]  // { id, name, avatar }
      const characterId = character.id

      // 更新状态条显示当前生成的角色
      generationStatus.value = {
        isVisible: true,
        type: 'character',
        characterName: character ? character.name : '未知角色',
        characterId: characterId,
        avatar: character ? getFullAvatarUrl(character.avatar) : '',
        progress: 20 + Math.round(((i) / characterOrder.length) * 60)
      }

      // Step 2a: 执行生成
      const executeResult = await conversationStore.advanceExecute(
          currentConversation.value.id,
          task_id
      )

      if (!executeResult.success) {
        throw new Error(executeResult.error || '生成失败')
      }

      // Step 2b: 获取生成的消息并添加到消息列表
      const {message, completed} = executeResult.data

      if (message) {
        // 为消息分配一个临时唯一 ID（如果后端没有返回）
        if (!message.id || message.id === -1) {
          message.id = 'temp_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
        }
        conversationStore.messages.push(message)
      }

      // 如果任务已完成，退出循环
      if (completed) {
        break
      }

      await new Promise(resolve => setTimeout(resolve, 300))
    }

    // Step 3: 生成场景
    generationStatus.value = {
      isVisible: true,
      type: 'scene',
      characterName: '',
      characterId: null,
      avatar: '',
      progress: 90
    }

    const sceneExecuteResult = await conversationStore.advanceExecute(
        currentConversation.value.id,
        task_id
    )

    if (sceneExecuteResult.success && sceneExecuteResult.data.scene) {
      // 创建旁白消息
      const sceneMessage = {
        role: 'narrator',
        content: sceneExecuteResult.data.scene,
        character_id: null,
        created_at: new Date().toISOString(),
        id: 'scene_' + Date.now()
      }
      conversationStore.messages.push(sceneMessage)
    }

    // Step 4: 完成任务
    generationStatus.value = {
      isVisible: true,
      type: 'scene',
      characterName: '',
      characterId: null,
      avatar: '',
      progress: 100
    }

    const completeResult = await conversationStore.advanceComplete(
        currentConversation.value.id,
        task_id
    )

    if (!completeResult.success) {
      console.warn('完成任务失败，但消息已显示')
    }
    // 重新拉取整个对话，更新消息列表（此时数据库已保存）
    await conversationStore.fetchConversation(currentConversation.value.id)
    // 隐藏状态条
    setTimeout(() => {
      generationStatus.value.isVisible = false
    }, 1000)

    ElMessage.success('消息发送成功')
    nextTick(() => {
      scrollToBottom()
    })

  } catch (error) {
    console.error('发送消息失败:', error)
    ElMessage.error(error.message || '发送消息时出错')

    // 发生错误时重置状态
    if (currentTaskId.value) {
      try {
        await conversationStore.advanceComplete(
            currentConversation.value.id,
            currentTaskId.value
        )
      } catch (e) {
        console.warn('清理任务失败:', e)
      }
    }
  } finally {
    // 结束生成
    isGenerating.value = false
    appStore.setIsGenerating(false)
    currentTaskId.value = null
    generationStatus.value.isVisible = false
  }
}

/**
 * 恢复对话
 */
const resumeConversation = async () => {
  if (!currentConversation.value) return

  try {
    const result = await conversationStore.updateConversationStatus(currentConversation.value.id, 'active')
    if (result.success) {
      ElMessage.success('对话已恢复')
    } else {
      ElMessage.error(result.error || '恢复失败')
    }
  } catch (error) {
    ElMessage.error('恢复对话时出错')
  }
}

/**
 * 删除当前对话
 */
const deleteCurrentConversation = async () => {
  if (!currentConversation.value) return

  // 生成期间禁止删除对话
  if (isGenerating.value) {
    ElMessage.warning('生成期间不能删除对话')
    return
  }

  try {
    await ElMessageBox.confirm('确定要删除这个对话吗？所有对话记录将丢失', '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })

    const result = await conversationStore.deleteConversation(currentConversation.value.id)
    if (result.success) {
      ElMessage.success('对话已删除')
    } else {
      ElMessage.error(result.error || '删除失败')
    }
  } catch {
    // 用户取消删除
  }
}

// ========== UI相关函数 ==========
/**
 * 获取消息容器类名
 * @param {Object} message - 消息对象
 * @returns {Object} 类名对象
 */
const getMessageWrapperClass = (message) => {
  return {
    'character': message.role === 'character',
    'user': message.role === 'user',
    'narrator': message.role === 'narrator'
  }
}

/**
 * 滚动到消息底部
 */
const scrollToBottom = () => {
  if (messagesContainer.value) {
    nextTick(() => {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    })
  }
}

/**
 * 显示角色信息
 * @param {number} characterId - 角色ID
 */
const showCharacterInfo = (characterId) => {
  const character = characters.value.find(c => c.id === characterId)
  if (character) {
    ElMessageBox.alert(`
      <div style="text-align: center;">
        <img src="${getCharacterAvatar(characterId)}"
             style="width: 80px; height: 80px; border-radius: 50%; margin-bottom: 10px;"
             onerror="this.style.display='none'"/>
        <h3 style="margin: 10px 0; color: #333;">${character.name}</h3>
        <p style="margin: 5px 0; color: #666;"><strong>性别：</strong>${character.gender}</p>
        <p style="margin: 5px 0; color: #666;"><strong>描述：</strong>${character.description}</p>
      </div>
    `, '角色信息', {
      dangerouslyUseHTMLString: true,
      customClass: 'character-info-dialog',
      confirmButtonText: '关闭'
    })
  }
}

/**
 * 显示用户资料
 */
const showUserProfile = () => {
  router.push('/main/profile')
}

/**
 * 处理键盘事件
 * @param {KeyboardEvent} e - 键盘事件
 */
const handleKeyDown = (e) => {
  if (e.ctrlKey && e.key === 'Enter') {
    sendUserMessage()
  }
}

// ========== 语音功能相关 ==========
const showVoiceControls = ref(null)  // 当前显示语音控制的消息 ID
const playingMessageId = ref(null)   // 正在播放的消息 ID
const generatingMessageId = ref(null) // 正在生成语音的消息 ID
const audioRef = ref(null)           // 音频元素引用

// ========== 生成状态相关 ==========
const generationStatus = ref({
  isVisible: false,
  type: 'character',  // 'character' | 'scene' | 'user_message'
  characterName: '',
  characterId: null,
  avatar: '',
  progress: 0
})

const isGenerating = ref(false)  // 是否正在生成中
const currentTaskId = ref(null)  // 当前任务 ID
const pollTimer = ref(null)      // 轮询定时器

/**
 * 生成语音
 * @param {Object} message - 消息对象
 */
const generateVoice = async (message) => {
  if (message.id === -1 || (typeof message.id === 'string' && message.id.startsWith('temp_'))) {
    ElMessage.warning('消息尚未保存到数据库，请稍后再试')
    return
  }
  if (!currentConversation.value) return

  generatingMessageId.value = message.id

  try {
    const response = await fetch(
        `http://localhost:5000/api/conversations/${currentConversation.value.id}/messages/${message.id}/generate-voice`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          credentials: 'include'
        }
    )

    const result = await response.json()

    if (result.success) {
      ElMessage.success('语音生成成功！')
      // 更新消息中的 audio_path
      message.audio_path = result.audio_path
      if (result.translated_text) {
        message.translated_text = result.translated_text
      }
      // 自动播放生成的语音
      playAudio(message)
    } else {
      ElMessage.error(result.error || '语音生成失败')

      // 如果是角色语音设置不全，跳转到角色设置页面
      if (result.missing_fields) {
        ElMessageBox.confirm(
            '角色语音设置不全，是否前往角色设置页面完善？',
            '需要完善角色设置',
            {
              confirmButtonText: '前往设置',
              cancelButtonText: '取消',
              type: 'warning'
            }
        ).then(() => {
          router.push(`/main/characters?edit=${message.character_id}&tab=voice`)
        }).catch(() => {
        })
      }
    }
  } catch (error) {
    console.error('生成语音失败:', error)
    ElMessage.error('网络错误，请稍后重试')
  } finally {
    generatingMessageId.value = null
  }
}

/**
 * 播放语音
 * @param {Object} message - 消息对象
 */
const playAudio = async (message) => {
  if (!message.audio_path) return

  // 如果正在播放同一个音频，暂停它
  if (playingMessageId.value === message.id && audioRef.value) {
    audioRef.value.pause()
    audioRef.value = null
    playingMessageId.value = null
    return
  }

  // 停止当前正在播放的其他音频
  if (audioRef.value) {
    audioRef.value.pause()
    audioRef.value = null
  }

  playingMessageId.value = message.id

  try {
    // 第一步：规范化原始路径，提取出相对路径（相对于 GPT-SoVITS/output）
    let rawPath = message.audio_path

    // 1. 如果是完整 URL，提取路径部分（去掉协议和主机）
    if (rawPath.startsWith('http://') || rawPath.startsWith('https://')) {
      try {
        const url = new URL(rawPath)
        rawPath = url.pathname
      } catch (e) {
        // URL 解析失败，保留原样
      }
    }

    // 2. 去除开头的斜杠
    if (rawPath.startsWith('/')) {
      rawPath = rawPath.substring(1)
    }

    // 3. 如果路径中包含 API 前缀，去掉它
    const apiPrefix = 'api/gpt-sovits/audio-files/'
    if (rawPath.includes(apiPrefix)) {
      rawPath = rawPath.split(apiPrefix)[1]
    }

    // 4. 核心：如果路径以 'GPT-SoVITS/output/' 开头，去掉该前缀
    const prefix = 'GPT-SoVITS/output/'
    if (rawPath.startsWith(prefix)) {
      rawPath = rawPath.substring(prefix.length)
    }

    // 5. 如果路径是纯文件名（如 'xxx.wav'），可能需要假定它在默认角色文件夹下？
    // 但这种情况极少，暂时按原样处理，最终 URL 可能错误，但可留作兼容

    // 第二步：构建最终的音频 URL
    const audioUrl = `http://localhost:5000/api/gpt-sovits/audio-files/${rawPath}`

    console.log('播放音频:', audioUrl)

    audioRef.value = new Audio(audioUrl)

    audioRef.value.onended = () => {
      playingMessageId.value = null
      audioRef.value = null
    }

    audioRef.value.onerror = (error) => {
      console.error('音频播放失败:', error)
      ElMessage.error('音频播放失败')
      playingMessageId.value = null
      audioRef.value = null
    }

    await audioRef.value.play()

  } catch (error) {
    console.error('播放音频失败:', error)
    ElMessage.error('播放音频失败')
    playingMessageId.value = null
    audioRef.value = null
  }
}
</script>

<style scoped>
.conversations-container {
  display: flex;
  height: 100vh;
  background: #f7f7f7;
}

/* 调整下拉框最大高度 */
.character-select-dropdown .el-select-dropdown__wrap {
  max-height: 500px;
}

/* 调整单个选项的高度 */
.character-select-dropdown .el-select-dropdown__item {
  height: 70px;
  padding: 12px 20px;
  line-height: normal;
  display: flex;
  align-items: center;
}

.conversations-list {
  width: 320px;
  border-right: 1px solid #e6e6e6;
  background: white;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.list-header {
  padding: 20px;
  border-bottom: 1px solid #e6e6e6;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.list-header h2 {
  margin: 0;
  font-size: 18px;
  color: #333;
}

.search-box {
  padding: 15px;
  border-bottom: 1px solid #e6e6e6;
}

.conversations-items {
  flex: 1;
  overflow-y: auto;
}

.conversation-item {
  padding: 15px;
  border-bottom: 1px solid #f0f0f0;
  display: flex;
  cursor: pointer;
  transition: background 0.3s;
}

.conversation-item.disabled {
  opacity: 0.6;
  cursor: not-allowed;
  pointer-events: none;
}

.conversation-item:hover {
  background: #f7f7f7;
}

.conversation-item.active {
  background: #e6f7ff;
}

.conversation-avatar {
  width: 40px;
  height: 40px;
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 12px;
  flex-shrink: 0;
}

.conversation-info {
  flex: 1;
  min-width: 0;
}

.conversation-title {
  font-weight: 500;
  margin-bottom: 5px;
  color: #333;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conversation-status {
  margin-bottom: 5px;
}

.conversation-preview {
  color: #666;
  font-size: 13px;
  margin-bottom: 5px;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.conversation-time {
  color: #999;
  font-size: 12px;
}

.conversation-detail {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: white;
}

.chat-header {
  padding: 20px;
  border-bottom: 1px solid #e6e6e6;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-left {
  flex: 1;
}

.chat-title {
  font-size: 20px;
  font-weight: 500;
  margin-bottom: 8px;
  color: #333;
}

.chat-subtitle {
  color: #666;
  font-size: 14px;
  overflow: hidden;
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 10px;
}

.background-text {
  word-break: break-word;
  white-space: normal;
  flex: 1;
  min-width: 0;
}

.player-role-info {
  background-color: #e6f4ff;
  color: #1677ff;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.header-right {
  display: flex;
  gap: 10px;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background: #f5f5f7;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.message-wrapper {
  display: flex;
  flex-direction: column;
  animation: fadeIn 0.3s ease-out;
}

/* 角色消息样式 */
.character-message {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  max-width: 80%;
}

/* 用户消息样式 */
.user-message {
  display: flex;
  align-items: flex-start;
  justify-content: flex-end;
  gap: 12px;
  max-width: 80%;
  margin-left: auto;
}
/* 准备样式 */
.status-preparing-icon {
  width: 100%;
  height: 100%;
  background: linear-gradient(135deg, #909399, #5d5f64);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  border-radius: 50%;
  box-shadow: 0 2px 8px rgba(0,0,0,0.2);
}

/* 旁白消息样式 */
.narrator-message {
  display: flex;
  justify-content: center;
  margin: 15px 0;
  max-width: 90%;
}

.narrator-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  max-width: 80%;
  text-align: center;
}

.narrator-icon {
  font-size: 24px;
  margin-bottom: 8px;
  background: rgba(255, 255, 255, 0.8);
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.narrator-text {
  background: rgba(255, 255, 255, 0.9);
  padding: 10px 20px;
  border-radius: 20px;
  color: #666;
  font-size: 14px;
  font-style: italic;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  line-height: 1.5;
}

/* 头像样式 */
.message-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  overflow: hidden;
  flex-shrink: 0;
  cursor: pointer;
  transition: transform 0.2s;
}

.message-avatar:hover {
  transform: scale(1.05);
}

.avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-placeholder {
  width: 100%;
  height: 100%;
  background: linear-gradient(135deg, #07c160, #06ad56);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: bold;
}

.user-avatar-placeholder {
  background: linear-gradient(135deg, #409eff, #337ecc);
}

/* 消息内容容器 */
.message-content-wrapper {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: 100%;
}

.user-content-wrapper {
  align-items: flex-end;
}

/* 发送者名称 */
.message-sender {
  font-size: 12px;
  color: #666;
  margin-bottom: 4px;
  margin-left: 10px;
  font-weight: 500;
}

.user-sender {
  align-self: flex-end;
  margin-right: 10px;
}

/* 气泡框 */
.message-bubble {
  position: relative;
  padding: 12px 16px;
  border-radius: 18px;
  max-width: 100%;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.character-bubble {
  background: white;
  color: #333;
  border-top-left-radius: 4px;
  margin-left: 10px;
}

.user-bubble {
  background: #07c160;
  color: white;
  border-top-right-radius: 4px;
  margin-right: 10px;
}

/* 气泡箭头 */
.bubble-arrow {
  position: absolute;
  top: 12px;
  width: 0;
  height: 0;
  border-style: solid;
}

.character-arrow {
  left: -8px;
  border-width: 8px 8px 8px 0;
  border-color: transparent white transparent transparent;
}

.user-arrow {
  right: -8px;
  border-width: 8px 0 8px 8px;
  border-color: transparent transparent transparent #07c160;
}

/* 气泡内容 */
.bubble-content {
  word-wrap: break-word;
  word-break: break-word;
  line-height: 1.4;
}

.message-action {
  font-size: 12px;
  color: #666;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.action-icon {
  font-size: 14px;
}

.message-text {
  font-size: 14px;
}

/* 消息时间 */
.message-time {
  font-size: 11px;
  color: #999;
  margin-top: 4px;
  margin-left: 10px;
}

.user-message .message-time {
  margin-right: 10px;
  text-align: right;
}

.narrator-time {
  margin-top: 6px;
  font-size: 10px;
}

/* 聊天控制区域 */
.chat-controls {
  padding: 20px;
  border-top: 1px solid #e6e6e6;
}

.control-buttons {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.user-input-section {
  width: 100%;
}

.user-input {
  margin-bottom: 10px;
}

.input-buttons {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

/* 空状态 */
.no-conversation {
  flex: 1;
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  background: white;
  padding: 0 20px;
}

.empty-state {
  text-align: center;
  color: #999;
  padding: 350px;
  max-width: 900px;
  width: 100%;
  margin: 0 auto;
}

.empty-state h3 {
  margin: 20px 0 10px;
  color: #333;
}

.empty-state p {
  margin-bottom: 20px;
  line-height: 1.5;
}

/* 选择器头像 */
.select-avatar {
  width: 30px;
  height: 30px;
  border-radius: 15px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.form-tip {
  color: #666;
  font-size: 12px;
  margin-top: 5px;
  font-style: italic;
}

/* 语音功能相关样式 */
.voice-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: 8px;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.voice-actions:hover {
  opacity: 1;
}

.voice-btn {
  width: 24px;
  height: 24px;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
}

.voice-btn .el-icon {
  font-size: 12px;
}

/* ✅✅✅ 添加这段新的语音按钮样式（方案2：悬浮卡片式）✅✅✅ */

/* 语音操作按钮组 - 悬浮卡片效果 */
.voice-actions-in-bubble {
  position: absolute;
  bottom: 12px;
  right: 16px;
  display: flex;
  gap: 8px;
  opacity: 0;
  transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  padding: 6px;
  border-radius: 40px;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.15), 0 2px 6px rgba(0, 0, 0, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.5);
  transform: translateY(8px) scale(0.95);
  z-index: 10;
}

.character-bubble:hover .voice-actions-in-bubble {
  opacity: 1;
  transform: translateY(0) scale(1);
}

/* 语音按钮基础样式 */
.voice-btn-in-bubble {
  width: 34px;
  height: 34px;
  padding: 0;
  border: none !important;
  transition: all 0.2s ease;
  font-size: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  border-radius: 30px !important;
}

/* 生成按钮 - 渐变蓝色 🟦 */
.voice-btn-in-bubble.el-button--primary {
  background: linear-gradient(145deg, #1677ff, #0958d9);
  color: white;
  box-shadow: 0 4px 12px rgba(22, 119, 255, 0.4);
  border: 1px solid rgba(255, 255, 255, 0.3);
}

.voice-btn-in-bubble.el-button--primary:hover {
  background: linear-gradient(145deg, #0958d9, #003eb3);
  transform: scale(1.15) rotate(3deg);
  box-shadow: 0 8px 16px rgba(22, 119, 255, 0.5);
}

.voice-btn-in-bubble.el-button--primary:active {
  transform: scale(0.95);
}

/* 播放按钮 - 渐变绿色 🟩 */
.voice-btn-in-bubble.el-button--info {
  background: linear-gradient(145deg, #52c41a, #389e0d);
  color: white;
  box-shadow: 0 4px 12px rgba(82, 196, 26, 0.4);
  border: 1px solid rgba(255, 255, 255, 0.3);
}

.voice-btn-in-bubble.el-button--info:hover {
  background: linear-gradient(145deg, #389e0d, #2b8200);
  transform: scale(1.15) rotate(-3deg);
  box-shadow: 0 8px 16px rgba(82, 196, 26, 0.5);
}

.voice-btn-in-bubble.el-button--info:active {
  transform: scale(0.95);
}

/* 按钮加载状态 */
.voice-btn-in-bubble.is-loading {
  opacity: 0.9;
  pointer-events: none;
}

.voice-btn-in-bubble[disabled] {
  opacity: 0.5;
  cursor: not-allowed;
  pointer-events: none;
}

.voice-btn-in-bubble.is-loading:before {
  display: none;
}

/* 按钮内的图标 */
.voice-btn-in-bubble .el-icon {
  font-size: 16px;
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.2));
}

/* 已生成语音提示 - 美化版（绿色） */
.voice-generated-hint {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #52c41a; /* 改成绿色 */
  margin-top: 10px;
  padding: 6px 14px 6px 10px;
  border-radius: 30px;
  background: linear-gradient(145deg, rgba(246, 255, 237, 0.9), rgba(230, 247, 212, 0.9));
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
  border: 1px solid rgba(82, 196, 26, 0.4);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  font-weight: 500;
  letter-spacing: 0.3px;
  transition: all 0.2s;
}

.voice-generated-hint:hover {
  background: linear-gradient(145deg, #f6ffed, #d9f7be);
  box-shadow: 0 4px 12px rgba(82, 196, 26, 0.15);
  transform: translateY(-1px);
}

.voice-generated-hint .el-icon {
  font-size: 16px;
  color: #52c41a;
  filter: drop-shadow(0 1px 3px rgba(82, 196, 26, 0.4));
  animation: gentleFloat 2s infinite ease-in-out;
}

/* 新增动画 */
@keyframes gentleFloat {
  0%, 100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-2px);
  }
}

/* 加载状态时的脉冲动画 - 为生成按钮（蓝色） */
@keyframes bluePulse {
  0% {
    box-shadow: 0 0 0 0 rgba(22, 119, 255, 0.7);
  }
  70% {
    box-shadow: 0 0 0 10px rgba(22, 119, 255, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(22, 119, 255, 0);
  }
}

.voice-btn-in-bubble.is-loading.el-button--primary {
  animation: bluePulse 1.5s infinite;
}

/* ========== 生成状态条样式 ========== */
.generation-status {
  width: 100%;
  display: flex;
  justify-content: center;
  padding: 10px 0;
  animation: slideIn 0.3s ease-out;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.status-card {
  display: flex;
  align-items: center;
  gap: 15px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 15px 25px;
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(102, 126, 234, 0.35);
  max-width: 500px;
  width: 90%;
  color: white;
}

.status-avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  overflow: hidden;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.status-avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.status-avatar-placeholder {
  width: 100%;
  height: 100%;
  background: rgba(255, 255, 255, 0.3);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: bold;
}

.status-content {
  flex: 1;
  min-width: 0;
}

.status-text {
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 8px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.status-progress {
  display: flex;
  align-items: center;
  gap: 10px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: rgba(255, 255, 255, 0.3);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #fff, #e0e7ff);
  border-radius: 3px;
  transition: width 0.3s ease;
  position: relative;
}

.progress-fill::after {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(
      90deg,
      transparent,
      rgba(255, 255, 255, 0.4),
      transparent
  );
  animation: shimmer 1.5s infinite;
}

@keyframes shimmer {
  0% {
    transform: translateX(-100%);
  }
  100% {
    transform: translateX(100%);
  }
}

.progress-percentage {
  font-size: 12px;
  font-weight: 600;
  min-width: 35px;
  text-align: right;
}

.status-spinner {
  width: 32px;
  height: 32px;
  flex-shrink: 0;
}

.spinner {
  width: 100%;
  height: 100%;
  animation: spin 1s linear infinite;
}

.spinner-track {
  fill: none;
  stroke: rgba(255, 255, 255, 0.3);
  stroke-width: 4;
}

.spinner-fill {
  fill: none;
  stroke: white;
  stroke-width: 4;
  stroke-linecap: round;
  stroke-dasharray: 100;
  stroke-dashoffset: 25;
}

@keyframes spin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

/* 为气泡添加一个轻微的过渡效果 */
.character-bubble {
  transition: box-shadow 0.3s ease;
}

.character-bubble:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
}

/* 动画 */
@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 响应式设计 */
@media (max-width: 768px) {
  .conversations-container {
    flex-direction: column;
  }

  .conversations-list {
    width: 100%;
    height: 300px;
  }

  .conversation-detail {
    height: calc(100vh - 300px);
  }

  .message-content-wrapper {
    max-width: 50%;
  }

  .message-bubble {
    position: relative;
    padding: 12px 16px;
    border-radius: 18px;
    max-width: 70%; /* 气泡本身的最大宽度 */
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  }

  .message-avatar {
    width: 36px;
    height: 36px;
  }

  .message-text-spaced {
    margin-top: 1em;
  }
}
</style>
