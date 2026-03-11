<template>
  <div class="user-profile-container">
    <!-- 左侧：用户信息 -->
    <div class="user-info-section">
      <div class="user-info-card">
        <!-- 头像显示 -->
        <div class="avatar-section">
          <div class="avatar-display" @click="showAvatarDialog = true">
            <img
              v-if="avatarPreview"
              :src="avatarPreview"
              class="avatar-image"
              alt="头像"
            />
            <div v-else class="avatar-placeholder">
              {{ userInfo?.username?.charAt(0) || 'U' }}
            </div>
            <div class="avatar-overlay">
              <el-icon><Camera /></el-icon>
              <span>更换头像</span>
            </div>
          </div>

          <div class="user-info">
            <h3>{{ userInfo?.username || '用户' }}</h3>
            <p class="user-email">{{ userInfo?.email || '暂无邮箱' }}</p>
            <p class="user-bio">{{ userInfo?.bio || '暂无个人简介' }}</p>
          </div>
        </div>

        <!-- 用户信息编辑表单 -->
        <el-form :model="form" label-width="80px">
          <el-form-item label="性别">
            <el-select v-model="form.gender" placeholder="请选择性别">
              <el-option label="男" value="男" />
              <el-option label="女" value="女" />
              <el-option label="保密" value="保密" />
            </el-select>
          </el-form-item>

          <el-form-item label="个人简介">
            <el-input
              v-model="form.bio"
              type="textarea"
              :rows="3"
              placeholder="介绍一下自己吧"
              maxlength="200"
              show-word-limit
            />
          </el-form-item>

          <el-form-item>
            <el-button type="primary" @click="saveProfile" :loading="saving">
              保存信息
            </el-button>
          </el-form-item>
        </el-form>
        <el-button
          type="danger"
          plain
          @click="handleSimpleLogout"
          style="margin-top: 20px;margin-left: 80px;"
        >
          <el-icon><SwitchButton /></el-icon>
          退出登录
        </el-button>
      </div>
    </div>

    <!-- 右侧：使用分析部分 -->
    <div class="usage-analysis-section" v-if="showAnalysis">
      <h3 class="analysis-title">📊 使用分析</h3>
      
      <!-- 第一行：统计数、API token状态和扇形图 -->
      <div class="analysis-row first-row">
        <div class="stats-and-token-container">
          <div class="stats-grid">
            <div class="stat-card">
              <div class="stat-icon">👤</div>
              <div class="stat-content">
                <div class="stat-value">{{ stats.character_count || 0 }}</div>
                <div class="stat-label">创建角色数</div>
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-icon">💬</div>
              <div class="stat-content">
                <div class="stat-value">{{ stats.conversation_count || 0 }}</div>
                <div class="stat-label">对话总数</div>
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-icon">📅</div>
              <div class="stat-content">
                <div class="stat-value">{{ stats.days_since_join || 1 }}</div>
                <div class="stat-label">使用天数</div>
              </div>
            </div>
            <div class="stat-card">
              <div class="stat-icon">🔥</div>
              <div class="stat-content">
                <div class="stat-value">{{ stats.active_conversations || 0 }}</div>
                <div class="stat-label">活跃对话数</div>
              </div>
            </div>
            <!-- API token使用情况状态条 - 占据前两个统计卡的宽度 -->
            <div class="token-status-card wide-card">
              <div class="token-status-header">
                <div class="token-status-icon">🔑</div>
                <div class="token-status-title">API Token 使用情况</div>
              </div>
              <div class="token-status-content">
                <div class="token-status-row">
                  <span class="token-status-label">当前状态：</span>
                  <span class="token-status-value" :class="{'status-available': tokenStatus.available, 'status-limited': !tokenStatus.available}">
                    {{ tokenStatus.available ? '可使用' : '已限制' }}
                  </span>
                </div>
                <div class="token-status-row">
                  <span class="token-status-label">已使用Token：</span>
                  <span class="token-status-value">{{ tokenStatus.used || 0 }}</span>
                </div>
                <div class="token-progress-container">
                  <div class="token-progress-label">
                    <span>使用进度</span>
                    <span class="token-progress-percentage">{{ tokenProgress }}%</span>
                  </div>
                  <el-progress 
                    :percentage="tokenProgress" 
                    :stroke-width="10" 
                    :color="tokenProgressColor"
                    :show-text="false"
                  />
                  <div class="token-progress-info">
                    <span class="token-progress-used">{{ tokenStatus.used || 0 }} / {{ tokenStatus.limit || 10000 }}</span>
                    <span class="token-progress-remaining">剩余 {{ tokenStatus.remaining || 10000 }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        
        <div class="pie-chart-container">
          <h4>对话类型分布</h4>
          <div class="chart-wrapper">
            <VueECharts class="chart" :option="conversationTypeChartOption" autoresize />
          </div>
        </div>
      </div>

      <!-- 第二行：7天活跃度柱形图 -->
      <div class="analysis-row">
        <div class="chart-card full-width">
          <h4>📈 最近7天活跃度</h4>
          <div class="chart-wrapper">
            <VueECharts class="chart" :option="activityChartOption" autoresize />
          </div>
          <div class="chart-note">显示最近7天每天的角色创建数、对话创建数和消息发送数/10</div>
        </div>
      </div>

      <!-- 第三行：近期活动统计 -->
      <div class="analysis-row">
        <div class="stats-container three-stats">
          <div class="stat-card large">
            <div class="stat-icon">📈</div>
            <div class="stat-content">
              <div class="stat-value">{{ stats.recent_activity?.characters_last_7_days || 0 }}</div>
              <div class="stat-label">近期活动（7天内）</div>
              <div class="stat-subtext">新创建角色</div>
            </div>
          </div>
          <div class="stat-card large">
            <div class="stat-icon">🎯</div>
            <div class="stat-content">
              <div class="stat-value">{{ stats.engagement_metrics?.avg_messages_per_conversation || 0 }}</div>
              <div class="stat-label">参与度指标</div>
              <div class="stat-subtext">平均每对话消息数</div>
            </div>
          </div>
          <div class="stat-card large">
            <div class="stat-icon">⏱️</div>
            <div class="stat-content">
              <div class="stat-value">{{ stats.hours_since_join || 1 }}</div>
              <div class="stat-label">使用时间</div>
              <div class="stat-subtext">总使用小时数</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 第四行：词云图 -->
      <div class="analysis-row">
        <div class="chart-card full-width">
          <h4>☁️ 对话词云</h4>
          <div class="chart-wrapper">
            <VueECharts class="chart" :option="wordCloudChartOption" autoresize />
          </div>
          <div class="chart-note">展示对话中最常出现的词汇</div>
        </div>
      </div>

      <!-- 第五行：前五个角色参与对话数量的柱形图 -->
      <div class="analysis-row">
        <div class="chart-card full-width">
          <h4>🏆 前五个角色参与对话数量</h4>
          <div class="chart-wrapper">
            <VueECharts class="chart" :option="topCharactersChartOption" autoresize />
          </div>
        </div>
      </div>

      <!-- 加载状态 -->
      <div class="loading-container" v-if="loading">
        <el-icon class="loading-icon"><Loading /></el-icon>
        <span>加载分析数据中...</span>
      </div>
    </div>
    <!-- 头像上传对话框 -->
    <el-dialog
      v-model="showAvatarDialog"
      title="更换头像"
      width="700px"
      @close="resetAvatarCropper"
    >
      <div class="avatar-upload-container">
        <!-- 文件选择 -->
        <div class="upload-section" v-if="!selectedFile">
          <el-upload
            class="avatar-uploader"
            action=""
            :show-file-list="false"
            :before-upload="handleFileSelect"
            accept=".jpg,.jpeg,.png,.gif,.webp"
          >
            <div class="upload-area">
              <el-icon size="60"><Upload /></el-icon>
              <p>点击上传图片</p>
              <p class="upload-tip">支持 JPG、PNG、GIF、WEBP 格式，大小不超过 5MB</p>
            </div>
          </el-upload>
        </div>

        <!-- 图片裁剪 -->
        <div class="crop-section" v-if="selectedFile && cropImageSrc">
          <div class="crop-preview">
            <div class="crop-container">
              <div class="crop-wrapper" ref="cropWrapperRef">
                <canvas ref="cropCanvasRef" class="crop-canvas"></canvas>
                <!-- 裁剪框 -->
                <div
                  class="crop-box"
                  :style="cropBoxStyle"
                  @mousedown="startDrag"
                >
                  <!-- 四角拖拽点 -->
                  <div class="resize-handle tl" @mousedown.stop="startResize('tl')"></div>
                  <div class="resize-handle tr" @mousedown.stop="startResize('tr')"></div>
                  <div class="resize-handle bl" @mousedown.stop="startResize('bl')"></div>
                  <div class="resize-handle br" @mousedown.stop="startResize('br')"></div>
                  <!-- 四边拖拽点 -->
                  <div class="resize-handle t" @mousedown.stop="startResize('t')"></div>
                  <div class="resize-handle b" @mousedown.stop="startResize('b')"></div>
                  <div class="resize-handle l" @mousedown.stop="startResize('l')"></div>
                  <div class="resize-handle r" @mousedown.stop="startResize('r')"></div>
                </div>
              </div>
            </div>

            <div class="preview-container">
              <div class="preview-title">预览</div>
              <div class="preview-image">
                <canvas ref="previewCanvasRef"></canvas>
              </div>
              <div class="aspect-ratio-controls">
                <el-radio-group v-model="aspectRatio" size="small" @change="resetCrop">
                  <el-radio-button label="1">1:1</el-radio-button>
                  <el-radio-button label="4/3">4:3</el-radio-button>
                  <el-radio-button label="16/9">16:9</el-radio-button>
                  <el-radio-button label="free">自由</el-radio-button>
                </el-radio-group>
              </div>
            </div>
          </div>

          <div class="crop-controls">
            <div class="slider-container">
              <span class="slider-label">缩放：</span>
              <el-slider
                v-model="zoom"
                :min="0.1"
                :max="3"
                :step="0.1"
                @input="handleZoom"
                style="flex: 1;"
              />
              <span class="zoom-value">{{ zoom.toFixed(1) }}x</span>
            </div>

            <div class="control-buttons">
              <el-button-group>
                <el-button @click="rotate(-90)" size="small">
                  <el-icon><RefreshLeft /></el-icon>
                  左旋转
                </el-button>
                <el-button @click="rotate(90)" size="small">
                  右旋转
                  <el-icon><RefreshRight /></el-icon>
                </el-button>
              </el-button-group>
              <el-button @click="resetCrop" size="small">
                <el-icon><Refresh /></el-icon>
                重置
              </el-button>
              <el-button @click="fitToImage" size="small">
                <el-icon><FullScreen /></el-icon>
                适应图片
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showAvatarDialog = false">取消</el-button>
          <el-button
            v-if="selectedFile"
            @click="uploadAvatar"
            type="primary"
            :loading="uploading"
            :disabled="!isCropValid"
          >
            确定
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, watch, nextTick, computed } from 'vue'
import { Camera, Upload, RefreshLeft, RefreshRight, Refresh, FullScreen, Loading } from '@element-plus/icons-vue'
import { useUserStore, useAuthStore } from '../store'
import { SwitchButton } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter, useRoute } from 'vue-router'
// 创建自定义的ECharts实例并注册所需组件
import * as echarts from 'echarts/core'
import { TooltipComponent, LegendComponent, GridComponent } from 'echarts/components'
import { PieChart, BarChart } from 'echarts/charts'
import { CanvasRenderer } from 'echarts/renderers'
import 'echarts-wordcloud'
import VueECharts from 'vue-echarts'

// 注册必需的组件
echarts.use([
  TooltipComponent,
  LegendComponent,
  GridComponent,
  PieChart,
  BarChart,
  CanvasRenderer
])

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const userStore = useUserStore()
const loggingOut = ref(false)
const handleSimpleLogout = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要退出登录吗？',
      '退出登录',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )

    // 清除本地存储
    localStorage.removeItem('access_token')
    localStorage.removeItem('user_info')

    // 重置 store 状态
    authStore.isAuthenticated = false
    authStore.userInfo = null
    loggingOut.value = true
    await authStore.logout()
    ElMessage.success('已成功退出登录')

    // 跳转到登录页
    router.push('/login')

  } catch (error) {
    // 用户取消操作
    if (error !== 'cancel') {
      ElMessage.error('退出登录失败' + error.message)
    }
  }finally {
    loggingOut.value = false
  }
}

const showAvatarDialog = ref(false)
const selectedFile = ref(null)
const cropImageSrc = ref('')
const cropCanvasRef = ref(null)
const cropWrapperRef = ref(null)
const previewCanvasRef = ref(null)

const zoom = ref(1)
const aspectRatio = ref('1') // 1:1, 4/3, 16/9, free
const uploading = ref(false)
const saving = ref(false)

const userInfo = ref(null)
const form = reactive({
  gender: '',
  bio: ''
})

// 裁剪相关状态
let image = null
let canvasWidth = 0
let canvasHeight = 0
let imageScale = 1
let imageX = 0
let imageY = 0

// 裁剪框状态
const cropBox = reactive({
  x: 0,
  y: 0,
  width: 100,
  height: 100,
  minSize: 50, // 最小裁剪尺寸
  maxSize: 500, // 最大裁剪尺寸
  isDragging: false,
  isResizing: false,
  resizeDirection: null,
  startX: 0,
  startY: 0,
  startCropX: 0,
  startCropY: 0,
  startCropWidth: 0,
  startCropHeight: 0
})

// 计算裁剪框样式
const cropBoxStyle = computed(() => ({
  left: `${cropBox.x}px`,
  top: `${cropBox.y}px`,
  width: `${cropBox.width}px`,
  height: `${cropBox.height}px`,
  cursor: cropBox.isDragging || cropBox.isResizing ? 'grabbing' : 'grab'
}))

// 检查裁剪是否有效
const isCropValid = computed(() => {
  return cropBox.width > 10 && cropBox.height > 10
})

// 头像预览
const avatarPreview = ref('')

// 初始化数据
onMounted(async () => {
  await loadUserProfile()
})

const loadUserProfile = async () => {
  try {
    const result = await userStore.fetchUserProfile()
    if (result.success && userStore.userInfo) {
      userInfo.value = userStore.userInfo
      form.gender = userInfo.value.gender || ''
      form.bio = userInfo.value.bio || ''

      // 设置头像预览
      if (userInfo.value.avatar) {
        if (userInfo.value.avatar.startsWith('data:')) {
          avatarPreview.value = userInfo.value.avatar
        } else if (userInfo.value.avatar.startsWith('/')) {
          avatarPreview.value = `http://localhost:5000${userInfo.value.avatar}`
        } else {
          avatarPreview.value = userInfo.value.avatar
        }
      }
    }
  } catch (error) {
    ElMessage.error('加载用户信息失败：' + error.message)
  }
}

const handleFileSelect = (file) => {
  // 验证文件类型
  const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp']
  const isImage = validTypes.includes(file.type)
  const isLt5M = file.size / 1024 / 1024 < 5

  if (!isImage) {
    ElMessage.error('只能上传图片文件！')
    return false
  }

  if (!isLt5M) {
    ElMessage.error('图片大小不能超过 5MB！')
    return false
  }

  selectedFile.value = file

  const reader = new FileReader()
  reader.onload = (e) => {
    cropImageSrc.value = e.target.result

    // 加载图片
    image = new Image()
    image.onload = () => {
      nextTick(() => {
        setupCanvas()
        initCropBox()
        updatePreview()
      })
    }
    image.onerror = () => {
      ElMessage.error('图片加载失败，请选择其他图片')
      selectedFile.value = null
      cropImageSrc.value = ''
    }
    image.src = e.target.result
  }
  reader.readAsDataURL(file)

  return false
}

// 设置画布
const setupCanvas = () => {
  if (!cropCanvasRef.value || !cropWrapperRef.value) return

  const wrapper = cropWrapperRef.value
  canvasWidth = wrapper.clientWidth
  canvasHeight = wrapper.clientHeight

  cropCanvasRef.value.width = canvasWidth
  cropCanvasRef.value.height = canvasHeight

  // 计算图片在画布中的位置和缩放比例
  const scaleX = canvasWidth / image.width
  const scaleY = canvasHeight / image.height
  imageScale = Math.min(scaleX, scaleY)

  imageX = (canvasWidth - image.width * imageScale) / 2
  imageY = (canvasHeight - image.height * imageScale) / 2

  drawCanvas()
}

// 初始化裁剪框
const initCropBox = () => {
  const size = Math.min(canvasWidth, canvasHeight) * 0.6
  cropBox.x = (canvasWidth - size) / 2
  cropBox.y = (canvasHeight - size) / 2
  cropBox.width = size
  cropBox.height = size
}

// 绘制画布
const drawCanvas = () => {
  if (!cropCanvasRef.value || !image) return

  const ctx = cropCanvasRef.value.getContext('2d')
  ctx.clearRect(0, 0, canvasWidth, canvasHeight)

  // 绘制图片
  ctx.save()
  ctx.drawImage(
    image,
    imageX,
    imageY,
    image.width * imageScale * zoom.value,
    image.height * imageScale * zoom.value
  )
  ctx.restore()
}

// 开始拖动裁剪框
const startDrag = (e) => {
  cropBox.isDragging = true
  cropBox.startX = e.clientX
  cropBox.startY = e.clientY
  cropBox.startCropX = cropBox.x
  cropBox.startCropY = cropBox.y

  document.addEventListener('mousemove', handleDrag)
  document.addEventListener('mouseup', stopDrag)
}

// 处理拖动
const handleDrag = (e) => {
  if (!cropBox.isDragging) return

  const dx = e.clientX - cropBox.startX
  const dy = e.clientY - cropBox.startY

  // 计算新位置
  let newX = cropBox.startCropX + dx
  let newY = cropBox.startCropY + dy

  // 限制边界
  newX = Math.max(0, Math.min(newX, canvasWidth - cropBox.width))
  newY = Math.max(0, Math.min(newY, canvasHeight - cropBox.height))

  cropBox.x = newX
  cropBox.y = newY

  drawCanvas()
  drawCropBox()
  updatePreview()
}

// 停止拖动
const stopDrag = () => {
  cropBox.isDragging = false
  document.removeEventListener('mousemove', handleDrag)
  document.removeEventListener('mouseup', stopDrag)
}

// 开始调整大小
const startResize = (direction) => {
  cropBox.isResizing = true
  cropBox.resizeDirection = direction
  cropBox.startX = event.clientX
  cropBox.startY = event.clientY
  cropBox.startCropX = cropBox.x
  cropBox.startCropY = cropBox.y
  cropBox.startCropWidth = cropBox.width
  cropBox.startCropHeight = cropBox.height

  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
}

// 处理调整大小
const handleResize = (e) => {
  if (!cropBox.isResizing) return

  const dx = e.clientX - cropBox.startX
  const dy = e.clientY - cropBox.startY

  let newX = cropBox.startCropX
  let newY = cropBox.startCropY
  let newWidth = cropBox.startCropWidth
  let newHeight = cropBox.startCropHeight

  const ratio = aspectRatio.value === 'free' ? null : eval(aspectRatio.value)

  switch (cropBox.resizeDirection) {
    case 'tl': // 左上
      newX += dx
      newY += dy
      newWidth -= dx
      newHeight -= dy
      break
    case 'tr': // 右上
      newY += dy
      newWidth += dx
      newHeight -= dy
      break
    case 'bl': // 左下
      newX += dx
      newWidth -= dx
      newHeight += dy
      break
    case 'br': // 右下
      newWidth += dx
      newHeight += dy
      break
    case 't': // 上边
      newY += dy
      newHeight -= dy
      break
    case 'b': // 下边
      newHeight += dy
      break
    case 'l': // 左边
      newX += dx
      newWidth -= dx
      break
    case 'r': // 右边
      newWidth += dx
      break
  }

  // 限制最小尺寸
  if (newWidth < cropBox.minSize) {
    newWidth = cropBox.minSize
    if (cropBox.resizeDirection === 'tl' || cropBox.resizeDirection === 'l' || cropBox.resizeDirection === 'bl') {
      newX = cropBox.startCropX + cropBox.startCropWidth - cropBox.minSize
    }
  }

  if (newHeight < cropBox.minSize) {
    newHeight = cropBox.minSize
    if (cropBox.resizeDirection === 'tl' || cropBox.resizeDirection === 't' || cropBox.resizeDirection === 'tr') {
      newY = cropBox.startCropY + cropBox.startCropHeight - cropBox.minSize
    }
  }

  // 限制边界
  newX = Math.max(0, Math.min(newX, canvasWidth - 10))
  newY = Math.max(0, Math.min(newY, canvasHeight - 10))
  newWidth = Math.min(newWidth, canvasWidth - newX)
  newHeight = Math.min(newHeight, canvasHeight - newY)

  // 保持宽高比
  if (ratio && aspectRatio.value !== 'free') {
    if (cropBox.resizeDirection.includes('t') || cropBox.resizeDirection.includes('b')) {
      newWidth = newHeight * ratio
      if (cropBox.resizeDirection.includes('l')) {
        newX = cropBox.startCropX + (cropBox.startCropWidth - newWidth)
      }
    } else if (cropBox.resizeDirection.includes('l') || cropBox.resizeDirection.includes('r')) {
      newHeight = newWidth / ratio
      if (cropBox.resizeDirection.includes('t')) {
        newY = cropBox.startCropY + (cropBox.startCropHeight - newHeight)
      }
    }
  }

  cropBox.x = newX
  cropBox.y = newY
  cropBox.width = newWidth
  cropBox.height = newHeight

  drawCanvas()
  drawCropBox()
  updatePreview()
}

// 停止调整大小
const stopResize = () => {
  cropBox.isResizing = false
  cropBox.resizeDirection = null
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
}

// 绘制裁剪框
const drawCropBox = () => {
  if (!cropCanvasRef.value) return

  const ctx = cropCanvasRef.value.getContext('2d')

  // 绘制遮罩层
  ctx.save()
  ctx.fillStyle = 'rgba(0, 0, 0, 0.5)'
  ctx.fillRect(0, 0, canvasWidth, canvasHeight)

  // 清除裁剪区域
  ctx.globalCompositeOperation = 'destination-out'
  ctx.fillRect(cropBox.x, cropBox.y, cropBox.width, cropBox.height)
  ctx.globalCompositeOperation = 'source-over'
  ctx.restore()

  // 绘制裁剪框边框
  ctx.save()
  ctx.strokeStyle = '#07c160'
  ctx.lineWidth = 2
  ctx.setLineDash([5, 5])
  ctx.strokeRect(cropBox.x, cropBox.y, cropBox.width, cropBox.height)
  ctx.restore()

  // 绘制网格线
  ctx.save()
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.3)'
  ctx.lineWidth = 1
  ctx.beginPath()

  // 垂直三等分
  const v1 = cropBox.x + cropBox.width / 3
  const v2 = cropBox.x + (cropBox.width * 2) / 3
  ctx.moveTo(v1, cropBox.y)
  ctx.lineTo(v1, cropBox.y + cropBox.height)
  ctx.moveTo(v2, cropBox.y)
  ctx.lineTo(v2, cropBox.y + cropBox.height)

  // 水平三等分
  const h1 = cropBox.y + cropBox.height / 3
  const h2 = cropBox.y + (cropBox.height * 2) / 3
  ctx.moveTo(cropBox.x, h1)
  ctx.lineTo(cropBox.x + cropBox.width, h1)
  ctx.moveTo(cropBox.x, h2)
  ctx.lineTo(cropBox.x + cropBox.width, h2)

  ctx.stroke()
  ctx.restore()
}

// 更新预览
const updatePreview = () => {
  if (!previewCanvasRef.value || !image) return

  // 计算裁剪区域在原始图片中的坐标和尺寸
  const cropX = (cropBox.x - imageX) / (imageScale * zoom.value)
  const cropY = (cropBox.y - imageY) / (imageScale * zoom.value)
  const cropWidth = cropBox.width / (imageScale * zoom.value)
  const cropHeight = cropBox.height / (imageScale * zoom.value)

  const previewCtx = previewCanvasRef.value.getContext('2d')
  previewCanvasRef.value.width = 120
  previewCanvasRef.value.height = 120

  // 清除画布
  previewCtx.clearRect(0, 0, 120, 120)

  // 绘制圆形裁剪
  previewCtx.beginPath()
  previewCtx.arc(60, 60, 60, 0, Math.PI * 2)
  previewCtx.closePath()
  previewCtx.clip()

  // 绘制裁剪后的图片
  previewCtx.drawImage(
    image,
    cropX,
    cropY,
    cropWidth,
    cropHeight,
    0,
    0,
    120,
    120
  )
}

const handleZoom = (value) => {
  zoom.value = value
  drawCanvas()
  drawCropBox()
  updatePreview()
}

let rotation = 0
const rotate = (degree) => {
  rotation += degree

  // 创建新的canvas旋转图片
  const rotatedCanvas = document.createElement('canvas')
  const ctx = rotatedCanvas.getContext('2d')

  // 交换宽高以适应旋转
  rotatedCanvas.width = image.height
  rotatedCanvas.height = image.width

  // 平移并旋转
  ctx.translate(rotatedCanvas.width / 2, rotatedCanvas.height / 2)
  ctx.rotate(degree * Math.PI / 180)
  ctx.translate(-image.width / 2, -image.height / 2)
  ctx.drawImage(image, 0, 0)

  // 更新图片
  image.src = rotatedCanvas.toDataURL()

  // 等待图片加载
  image.onload = () => {
    setupCanvas()
    updatePreview()
  }
}

const resetCrop = () => {
  zoom.value = 1
  rotation = 0
  setupCanvas()
  initCropBox()
  updatePreview()
}

const fitToImage = () => {
  if (!image) return

  // 使裁剪框适应图片内容
  cropBox.x = imageX
  cropBox.y = imageY
  cropBox.width = image.width * imageScale * zoom.value
  cropBox.height = image.height * imageScale * zoom.value

  drawCanvas()
  drawCropBox()
  updatePreview()
}

const resetAvatarCropper = () => {
  selectedFile.value = null
  cropImageSrc.value = ''
  zoom.value = 1
  rotation = 0
  image = null
  cropBox.x = 0
  cropBox.y = 0
  cropBox.width = 100
  cropBox.height = 100
  cropBox.isDragging = false
  cropBox.isResizing = false
  cropBox.resizeDirection = null
}

const uploadAvatar = async () => {
  if (!image) {
    ElMessage.warning('请先选择并裁剪图片！')
    return
  }

  uploading.value = true

  try {
    // 计算裁剪区域在原始图片中的坐标和尺寸
    const cropX = (cropBox.x - imageX) / (imageScale * zoom.value)
    const cropY = (cropBox.y - imageY) / (imageScale * zoom.value)
    const cropWidth = cropBox.width / (imageScale * zoom.value)
    const cropHeight = cropBox.height / (imageScale * zoom.value)

    // 创建裁剪后的canvas
    const canvas = document.createElement('canvas')
    canvas.width = 400
    canvas.height = 400
    const ctx = canvas.getContext('2d')

    // 绘制裁剪区域
    ctx.drawImage(
      image,
      cropX,
      cropY,
      cropWidth,
      cropHeight,
      0,
      0,
      400,
      400
    )

    // 将canvas转换为blob
    canvas.toBlob(async (blob) => {
      if (!blob) {
        ElMessage.error('生成图片文件失败')
        uploading.value = false
        return
      }

      try {
        // 创建FormData
        const formData = new FormData()
        formData.append('avatar', blob, 'avatar.png')

        // 上传到服务器
        const result = await userStore.uploadAvatar(formData)

        if (result.success) {
          ElMessage.success('头像上传成功')
          showAvatarDialog.value = false
          await loadUserProfile()
        } else {
          ElMessage.error(result.error || '上传失败')
        }
      } catch (error) {
        ElMessage.error('上传过程中出错：' + error.message)
      } finally {
        uploading.value = false
      }
    }, 'image/png', 0.9)
  } catch (error) {
    ElMessage.error('处理图片时出错：' + error.message)
    uploading.value = false
  }
}

const saveProfile = async () => {
  saving.value = true

  try {
    const result = await userStore.updateUserProfile(form)
    if (result.success) {
      ElMessage.success('个人信息已保存')
      await loadUserProfile()
    } else {
      ElMessage.error(result.error || '保存失败')
    }
  } catch (error) {
    ElMessage.error('保存信息失败：' + error.message)
  } finally {
    saving.value = false
  }
}

// 监听宽高比变化
watch(aspectRatio, () => {
  if (aspectRatio.value !== 'free') {
    const ratio = eval(aspectRatio.value)
    // 保持中心位置，调整尺寸以符合宽高比
    const centerX = cropBox.x + cropBox.width / 2
    const centerY = cropBox.y + cropBox.height / 2

    if (cropBox.width / cropBox.height > ratio) {
      // 太宽了，减少宽度
      cropBox.width = cropBox.height * ratio
    } else {
      // 太高了，减少高度
      cropBox.height = cropBox.width / ratio
    }

    // 重新计算位置以保持中心
    cropBox.x = centerX - cropBox.width / 2
    cropBox.y = centerY - cropBox.height / 2

    // 确保不超出边界
    cropBox.x = Math.max(0, Math.min(cropBox.x, canvasWidth - cropBox.width))
    cropBox.y = Math.max(0, Math.min(cropBox.y, canvasHeight - cropBox.height))

    drawCanvas()
    drawCropBox()
    updatePreview()
  }
})

// 监听窗口大小变化
window.addEventListener('resize', () => {
  if (selectedFile.value && cropCanvasRef.value) {
    setupCanvas()
    updatePreview()
  }
})

// ========== 使用分析部分 ==========
const showAnalysis = ref(true)
const loading = ref(false)
const stats = ref({})
const chartsData = ref({})
const dailyActivity = ref([])

// API token状态
const tokenStatus = ref({
  available: true,
  used: 1250,
  limit: 10000,
  remaining: 8750
})

// 计算token进度
const tokenProgress = computed(() => {
  if (!tokenStatus.value.limit) return 0
  return Math.round((tokenStatus.value.used / tokenStatus.value.limit) * 100)
})

// 计算进度条颜色
const tokenProgressColor = computed(() => {
  if (tokenProgress.value < 70) {
    return '#07c160' // 绿色
  } else if (tokenProgress.value < 90) {
    return '#e6a23c' // 黄色
  } else {
    return '#f56c6c' // 红色
  }
})

// 加载分析数据
const loadAnalysisData = async () => {
  if (!showAnalysis.value) return
  
  loading.value = true
  try {
    // 加载统计数据
    const statsResponse = await fetch('/api/user/stats', {
      headers: {
        'Authorization': `Bearer ${localStorage.getItem('access_token')}`
      }
    })
    if (statsResponse.ok) {
      const statsResult = await statsResponse.json()
      if (statsResult.success) {
        stats.value = statsResult.stats
      }
    }
    
    // 加载图表数据
    const chartsResponse = await fetch('/api/user/charts?days=7', {
      headers: {
        'Authorization': `Bearer ${localStorage.getItem('access_token')}`
      }
    })
    if (chartsResponse.ok) {
      const chartsResult = await chartsResponse.json()
      if (chartsResult.success) {
        chartsData.value = chartsResult.charts
        dailyActivity.value = chartsResult.charts.daily_activity || []
      }
    }
    
    // 加载词云数据
    const wordcloudResponse = await fetch('/api/user/wordcloud', {
      headers: {
        'Authorization': `Bearer ${localStorage.getItem('access_token')}`
      }
    })
    if (wordcloudResponse.ok) {
      const wordcloudResult = await wordcloudResponse.json()
      if (wordcloudResult.success) {
        chartsData.value.wordcloud = wordcloudResult.wordcloud
      }
    }
    
    // 加载API Token使用情况
    const tokenUsageResponse = await fetch('/api/user/token-usage', {
      headers: {
        'Authorization': `Bearer ${localStorage.getItem('access_token')}`
      }
    })
    if (tokenUsageResponse.ok) {
      const tokenUsageResult = await tokenUsageResponse.json()
      if (tokenUsageResult.success) {
        // 更新tokenStatus数据
        tokenStatus.value = {
          available: tokenUsageResult.token_usage.available,
          used: tokenUsageResult.token_usage.used,
          limit: tokenUsageResult.token_usage.limit,
          remaining: tokenUsageResult.token_usage.remaining
        }
      }
    }
  } catch (error) {
    console.error('加载分析数据失败:', error)
  } finally {
    loading.value = false
  }
}

// 对话类型分布图表选项 - 包含扇形图和横置条形图（分开显示，各有图注）
const conversationTypeChartOption = computed(() => {
  const distribution = chartsData.value.conversation_type_distribution || { user_participated: 0, agent_only: 0 }
  const pieData = [
    { value: distribution.user_participated, name: '用户参与' },
    { value: distribution.agent_only, name: 'AI对话' }
  ]
  
  return {
    tooltip: {
      trigger: 'item',
      formatter: function(params) {
        // 为扇形图和条形图分别处理tooltip
        if (params.seriesType === 'pie') {
          // 扇形图：显示百分比
          return `${params.seriesName}<br/>${params.name}: ${params.value} (${params.percent}%)`;
        } else if (params.seriesType === 'bar') {
          // 条形图：只显示数值，不显示百分比
          return `${params.seriesName}<br/>${params.name}: ${params.value}`;
        }
        return `${params.seriesName}<br/>${params.name}: ${params.value}`;
      }
    },
    legend: [
      {
        orient: 'horizontal',
        top: '6%', // 扇形图图注向上移动
        left: 'center',
        data: ['用户参与', 'AI对话'],
        textStyle: {
          fontSize: 12
        }
      }
    ],
    grid: [
      {
        top: '60%', // 条形图从65%开始，增加与扇形图的间距
        height: '30%', // 占据25%高度
        left: '20%', // 增加左边距，给y轴标签更多空间
        right: '10%'
      }
    ],
    series: [
      {
        name: '对话类型分布（扇形图）',
        type: 'pie',
        radius: ['35%', '65%'], // 减小扇形图半径
        center: ['50%', '35%'], // 扇形图向上移动，增加与条形图的间距
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: '#fff',
          borderWidth: 2
        },
        label: {
          show: false,
          position: 'center'
        },
        emphasis: {
          label: {
            show: true,
            fontSize: '14',
            fontWeight: 'bold'
          }
        },
        labelLine: {
          show: false
        },
        data: pieData,
        color: ['#07c160', '#409EFF']
      },
      {
        name: '对话类型分布（条形图）',
        type: 'bar',
        xAxisIndex: 0,
        yAxisIndex: 0,
        barWidth: '30%', // 减小条形图宽度
        itemStyle: {
          color: function(params) {
            return params.dataIndex === 0 ? '#07c160' : '#409EFF'
          }
        },
        label: {
          show: true,
          position: 'right',
          formatter: '{c}',
          fontSize: 12
        },
        data: [
          { value: distribution.user_participated, name: '用户参与' },
          { value: distribution.agent_only, name: 'AI对话' }
        ]
      }
    ],
    xAxis: [
      {
        gridIndex: 0,
        type: 'value',
        position: 'bottom',
        axisLabel: {
          show: true
        },
        splitLine: {
          show: false
        }
      }
    ],
    yAxis: [
      {
        gridIndex: 0,
        type: 'category',
        data: ['用户参与', 'AI对话'],
        axisLabel: {
          show: true,
          padding: [0, 0, 0, 10], // 增加左边距，确保文字显示完整
          fontSize: 12
        },
        axisLine: {
          show: false
        },
        axisTick: {
          show: false
        },
        inverse: true // 使条形图从上到下显示
      }
    ]
  }
})

// 7天活跃度柱形图选项 - 显示三个独立的柱子
const activityChartOption = computed(() => {
  const activityData = dailyActivity.value
  const dates = activityData.map(item => item.date)
  const charactersData = activityData.map(item => item.characters || 0)
  const conversationsData = activityData.map(item => item.conversations || 0)
  const messagesData = activityData.map(item => Math.round((item.messages || 0) / 10 * 10) / 10) // 消息数/10，保留一位小数
  
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow'
      }
    },
    legend: {
      data: ['角色创建数', '对话创建数', '消息发送数/10'],
      top: 'top'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: 45
      }
    },
    yAxis: {
      type: 'value',
      name: '数量'
    },
    series: [
      {
        name: '角色创建数',
        type: 'bar',
        data: charactersData,
        itemStyle: {
          color: '#07c160'
        },
        emphasis: {
          itemStyle: {
            color: '#06ad56'
          }
        }
      },
      {
        name: '对话创建数',
        type: 'bar',
        data: conversationsData,
        itemStyle: {
          color: '#409EFF'
        },
        emphasis: {
          itemStyle: {
            color: '#2378f7'
          }
        }
      },
      {
        name: '消息发送数/10',
        type: 'bar',
        data: messagesData,
        itemStyle: {
          color: '#FF6B6B'
        },
        emphasis: {
          itemStyle: {
            color: '#FF5252'
          }
        }
      }
    ]
  }
})

// 词云图选项 - 调整字体大小占满空白区域
const wordCloudChartOption = computed(() => {
  // 确保数据格式正确
  let wordcloudData = chartsData.value.wordcloud || []
  
  // 如果数据为空，使用默认数据
  if (!Array.isArray(wordcloudData) || wordcloudData.length === 0) {
    wordcloudData = [
      { name: '对话', value: 20 },
      { name: '角色', value: 18 },
      { name: '故事', value: 16 },
      { name: '场景', value: 15 },
      { name: '互动', value: 14 },
      { name: '聊天', value: 13 },
      { name: 'AI', value: 12 },
      { name: '用户', value: 11 },
      { name: '消息', value: 10 },
      { name: '回复', value: 9 },
      { name: '情感', value: 8 },
      { name: '分析', value: 7 },
      { name: '智能', value: 6 },
      { name: '交流', value: 5 },
      { name: '体验', value: 4 }
    ]
  }
  
  // 确保数据有正确的字段名
  const formattedData = wordcloudData.map(item => ({
    name: item.text || item.name || item.word || '未知',
    value: item.value || item.count || 1
  }))
  
  return {
    tooltip: {
      show: true,
      formatter: function (params) {
        return `${params.name}: ${params.value}`
      }
    },
    series: [{
      type: 'wordCloud',
      shape: 'circle',
      left: 'center',
      top: 'center',
      width: '95%',
      height: '95%',
      right: null,
      bottom: null,
      sizeRange: [30, 100], // 增大字体大小范围
      rotationRange: [-45, 45],
      rotationStep: 45,
      gridSize: 6, // 减小网格大小，让字更密集
      drawOutOfBound: false,
      textStyle: {
        fontFamily: 'sans-serif',
        fontWeight: 'bold',
        color: function () {
          return 'rgb(' + [
            Math.round(Math.random() * 160 + 40),
            Math.round(Math.random() * 160 + 40),
            Math.round(Math.random() * 160 + 40)
          ].join(',') + ')';
        }
      },
      emphasis: {
        focus: 'self',
        textStyle: {
          shadowBlur: 15,
          shadowColor: '#333',
          fontWeight: 'bolder'
        }
      },
      data: formattedData
    }]
  }
})

// 前五个角色参与对话数量的柱形图选项 - 改进配色和样式
const topCharactersChartOption = computed(() => {
  const topCharacters = chartsData.value.top_characters || []
  const characterNames = topCharacters.map(item => item.character_name)
  const conversationCounts = topCharacters.map(item => item.conversation_count)
  
  // 使用更美观的颜色数组
  const colors = [
    '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7',
    '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9'
  ]
  
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow'
      },
      formatter: function(params) {
        const data = params[0]
        return `${data.name}<br/>参与对话数: ${data.value}`
      }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: characterNames,
      axisLabel: {
        rotate: 30,
        fontSize: 12,
        color: '#666'
      },
      axisLine: {
        lineStyle: {
          color: '#ddd'
        }
      },
      axisTick: {
        alignWithLabel: true
      }
    },
    yAxis: {
      type: 'value',
      name: '参与对话数',
      nameTextStyle: {
        color: '#666',
        fontSize: 12
      },
      axisLine: {
        lineStyle: {
          color: '#ddd'
        }
      },
      axisLabel: {
        color: '#666'
      },
      splitLine: {
        lineStyle: {
          color: '#f0f0f0',
          type: 'dashed'
        }
      }
    },
    series: [
      {
        name: '参与对话数',
        type: 'bar',
        data: conversationCounts.map((value, index) => ({
          value,
          itemStyle: {
            color: colors[index % colors.length]
          }
        })),
        barWidth: '60%',
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          borderWidth: 0
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(0, 0, 0, 0.3)'
          }
        },
        label: {
          show: true,
          position: 'top',
          color: '#333',
          fontSize: 12,
          fontWeight: 'bold',
          formatter: '{c}'
        }
      }
    ]
  }
})

// 在组件挂载时加载分析数据
onMounted(() => {
  loadUserProfile()
  loadAnalysisData()
})
</script>

<style scoped>
.user-profile-container {
  display: flex;
  gap: 30px;
  padding: 20px;
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  min-height: 800px;
}

.user-info-section {
  flex: 1;
}

.user-info-card {
  padding: 20px;
  background: #f9f9f9;
  border-radius: 12px;
  border: 1px solid #e8e8e8;
  height: 100%;
}

.usage-analysis-section {
  flex: 2;
  padding: 20px;
  background: #f9f9f9;
  border-radius: 12px;
  border: 1px solid #e8e8e8;
  overflow-y: auto;
  overflow-y: auto;
  max-height: 800px;
}

.avatar-section {
  display: flex;
  align-items: center;
  margin-bottom: 30px;
  padding-bottom: 20px;
  border-bottom: 1px solid #eee;
}

.avatar-display {
  position: relative;
  width: 100px;
  height: 100px;
  border-radius: 50%;
  overflow: hidden;
  cursor: pointer;
  margin-right: 20px;
  border: 3px solid #07c160;
}

.avatar-image {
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
  font-size: 36px;
  font-weight: bold;
}

.avatar-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.6);
  color: white;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.3s;
}

.avatar-display:hover .avatar-overlay {
  opacity: 1;
}

.avatar-overlay .el-icon {
  font-size: 24px;
  margin-bottom: 5px;
}

.user-info h3 {
  margin: 0 0 5px 0;
  color: #333;
  font-size: 20px;
}

.user-email {
  color: #666;
  margin: 0 0 10px 0;
  font-size: 14px;
}

.user-info {
  flex: 1;
  min-width: 0; /* 关键：允许内容收缩换行 */
}

.user-bio {
  color: #888;
  margin: 0;
  font-size: 14px;
  font-style: italic;
  white-space: pre-wrap;
  word-break: break-word;
  max-width: 100%;
  overflow-wrap: break-word;
}

/* 头像上传对话框样式 */
.avatar-upload-container {
  padding: 10px;
}

.upload-area {
  border: 2px dashed #ddd;
  border-radius: 8px;
  padding: 40px 20px;
  text-align: center;
  cursor: pointer;
  transition: border-color 0.3s;
}

.upload-area:hover {
  border-color: #07c160;
}

.upload-tip {
  color: #999;
  font-size: 12px;
  margin-top: 10px;
}

.crop-preview {
  display: flex;
  gap: 30px;
  margin-bottom: 20px;
}

.crop-container {
  flex: 3;
  height: 400px;
  border: 1px solid #ddd;
  border-radius: 8px;
  overflow: hidden;
  position: relative;
  background: #f5f5f5;
}

.crop-wrapper {
  width: 100%;
  height: 100%;
  position: relative;
}

.crop-canvas {
  width: 100%;
  height: 100%;
  display: block;
}

.crop-box {
  position: absolute;
  border: 2px dashed #07c160;
  background: transparent;
  box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.5);
  z-index: 1;
}

.resize-handle {
  position: absolute;
  width: 10px;
  height: 10px;
  background: #07c160;
  border: 2px solid white;
  border-radius: 50%;
}

.resize-handle.tl {
  top: -5px;
  left: -5px;
  cursor: nwse-resize;
}

.resize-handle.tr {
  top: -5px;
  right: -5px;
  cursor: nesw-resize;
}

.resize-handle.bl {
  bottom: -5px;
  left: -5px;
  cursor: nesw-resize;
}

.resize-handle.br {
  bottom: -5px;
  right: -5px;
  cursor: nwse-resize;
}

.resize-handle.t {
  top: -5px;
  left: 50%;
  transform: translateX(-50%);
  cursor: ns-resize;
}

.resize-handle.b {
  bottom: -5px;
  left: 50%;
  transform: translateX(-50%);
  cursor: ns-resize;
}

.resize-handle.l {
  left: -5px;
  top: 50%;
  transform: translateY(-50%);
  cursor: ew-resize;
}

.resize-handle.r {
  right: -5px;
  top: 50%;
  transform: translateY(-50%);
  cursor: ew-resize;
}

.preview-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 15px;
}

.preview-title {
  font-size: 14px;
  color: #666;
  margin-bottom: 5px;
}

.preview-image {
  width: 120px;
  height: 120px;
  border-radius: 50%;
  overflow: hidden;
  border: 2px solid #07c160;
  background: #f5f5f5;
}

.preview-image canvas {
  width: 100%;
  height: 100%;
  display: block;
}

.aspect-ratio-controls {
  width: 100%;
  margin-top: 10px;
}

.crop-controls {
  margin-top: 20px;
}

.slider-container {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 15px;
}

.slider-label {
  font-size: 14px;
  color: #666;
  min-width: 50px;
}

.zoom-value {
  font-size: 14px;
  color: #333;
  min-width: 40px;
  text-align: right;
}

.control-buttons {
  display: flex;
  gap: 10px;
  justify-content: center;
  flex-wrap: wrap;
}

.analysis-title {
  font-size: 20px;
  color: #333;
  margin-bottom: 25px;
  padding-bottom: 10px;
  border-bottom: 1px solid #eee;
}

.analysis-row {
  display: flex;
  gap: 20px;
  margin-bottom: 30px;
}

.analysis-row.first-row {
  align-items: stretch;
}

.stats-and-token-container {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 15px;
}

.stats-container {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 15px;
}

.token-status-card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  border: 1px solid #e8e8e8;
  transition: transform 0.3s, box-shadow 0.3s;
}

.token-status-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.1);
}

.token-status-card.wide-card {
  grid-column: span 2;
}

.token-status-header {
  display: flex;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 10px;
  border-bottom: 1px solid #eee;
}

.token-status-icon {
  font-size: 24px;
  margin-right: 10px;
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #ff9800, #f57c00);
  color: white;
  border-radius: 50%;
}

.token-status-title {
  font-size: 16px;
  font-weight: bold;
  color: #333;
}

.token-status-content {
  padding: 5px 0;
}

.token-status-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  padding: 5px 0;
}

.token-status-label {
  font-size: 14px;
  color: #666;
}

.token-status-value {
  font-size: 14px;
  font-weight: bold;
}

.token-status-value.status-available {
  color: #07c160;
}

.token-status-value.status-limited {
  color: #ff6b6b;
}

.token-progress-container {
  margin-top: 15px;
}

.token-progress-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 14px;
  color: #666;
}

.token-progress-percentage {
  font-weight: bold;
  color: #333;
}

.token-progress-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
  font-size: 12px;
  color: #999;
}

.token-progress-used {
  font-weight: bold;
  color: #333;
}

.token-progress-remaining {
  color: #07c160;
}

.stat-card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  border: 1px solid #e8e8e8;
  display: flex;
  align-items: center;
  transition: transform 0.3s, box-shadow 0.3s;
}

.stat-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.1);
}

.stat-card.large {
  padding: 25px;
}

.stat-icon {
  font-size: 32px;
  margin-right: 15px;
  width: 60px;
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #07c160, #06ad56);
  color: white;
  border-radius: 50%;
}

.stat-content {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #333;
  margin-bottom: 5px;
}

.stat-label {
  font-size: 14px;
  color: #666;
  margin-bottom: 5px;
}

.stat-subtext {
  font-size: 12px;
  color: #999;
}

.pie-chart-container {
  flex: 1;
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  border: 1px solid #e8e8e8;
}

.pie-chart-container h4 {
  margin: 0 0 15px 0;
  color: #333;
  font-size: 16px;
}

.chart-card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  border: 1px solid #e8e8e8;
}

.chart-card.full-width {
  width: 100%;
}

.chart-card h4 {
  margin: 0 0 15px 0;
  color: #333;
  font-size: 16px;
}

.chart-wrapper {
  width: 100%;
  height: 500px;
  position: relative;
}

.chart {
  width: 100%;
  height: 100%;
}

.chart-note {
  font-size: 12px;
  color: #999;
  margin-top: 10px;
  text-align: center;
}

.three-stats {
  grid-template-columns: repeat(3, 1fr);
}

.loading-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: #666;
}

.loading-icon {
  font-size: 32px;
  margin-bottom: 10px;
  color: #07c160;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

/* 响应式设计 */
@media (max-width: 1400px) {
  .user-profile-container {
    flex-direction: column;
  }
  
  .user-info-section {
    min-width: 100%;
    max-width: 100%;
  }
  
  .usage-analysis-section {
    min-width: 100%;
  }
}

@media (max-width: 1200px) {
  .analysis-row {
    flex-direction: column;
  }
  
  .stats-container {
    grid-template-columns: repeat(2, 1fr);
  }
  
  .three-stats {
    grid-template-columns: repeat(3, 1fr);
  }
}

@media (max-width: 768px) {
  .stats-container {
    grid-template-columns: 1fr;
  }
  
  .three-stats {
    grid-template-columns: 1fr;
  }
  
  .chart-wrapper {
    height: 250px;
  }
}

</style>
