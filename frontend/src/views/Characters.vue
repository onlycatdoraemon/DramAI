<template>
    <div class="characters-container">
        <div class="characters-list">
            <div class="list-header">
                <h2>角色设定</h2>
                <div class="header-actions">
                    <el-button type="primary" @click="openCreateDialog" size="large">
                        <el-icon><Plus /></el-icon>
                        新建角色
                    </el-button>
                    <el-button type="success" @click="showImportDialog = true" size="large">
                        <el-icon><Upload /></el-icon>
                        导入角色
                    </el-button>
                </div>
            </div>

            <div class="character-cards">
                <div
                    v-for="character in characters"
                    :key="character.id"
                    class="character-card"
                    @click="editCharacter(character)"
                >
                    <!-- 上方头像和信息区域 -->
                    <div class="character-main">
                        <div class="character-avatar" @click.stop="showCharacterAvatar(character)">
                            <img v-if="character.avatar" :src="getAvatarUrl(character.avatar)" alt="avatar" class="avatar-image">
                            <div v-else class="avatar-placeholder">
                                {{ character.name.charAt(0) }}
                            </div>
                        </div>
                        <div class="character-info">
                            <div class="character-name">{{ character.name }}</div>
                            <div class="character-gender">{{ character.gender }}</div>

                            <!-- 描述区域，悬停显示完整内容，最多显示3行 -->
                            <div
                                class="character-description"
                                :title="character.description"
                            >
                                {{ truncateDescription(character.description, 80) }}
                            </div>

                            <div class="character-custom">
                                <template v-if="character.custom_attributes">
                                    <!-- 最多显示3个自定义属性 -->
                                    <span
                                        v-for="(value, key, index) in character.custom_attributes"
                                        :key="key"
                                        v-show="index < 3"
                                    >
                                        {{ key }}: {{ value }}
                                    </span>
                                    <span v-if="Object.keys(character.custom_attributes).length > 3" class="more-attributes">
                                        +{{ Object.keys(character.custom_attributes).length - 3 }}更多
                                    </span>
                                </template>
                            </div>
                        </div>
                    </div>

                    <!-- 底部按钮区域，水平排列，自动贴底 -->
                    <div class="character-actions" @click.stop>
                        <el-button type="warning" size="small" @click.stop="uploadCharacterAvatar(character)">
                            上传头像
                        </el-button>
                        <el-button type="primary" size="small" @click.stop="trainCharacterDialogue(character)">
                            台词训练
                        </el-button>
                        <el-button type="success" size="small" @click.stop="exportCharacter(character)">
                            导出角色
                        </el-button>
                        <el-button type="danger" size="small" @click.stop="deleteCharacter(character.id)">
                            删除角色
                        </el-button>
                    </div>
                </div>
            </div>
        </div>

        <!-- 创建/编辑角色对话框（添加语音参数） -->
        <el-dialog
            v-model="showCreateDialog"
            :title="editingCharacter ? '编辑角色' : '新建角色'"
            width="500px"
        >
            <el-form :model="characterForm" label-width="80px">
                <el-form-item label="姓名" required>
                    <el-input v-model="characterForm.name" placeholder="请输入角色姓名" />
                </el-form-item>

                <el-form-item label="性别" required>
                    <el-select v-model="characterForm.gender" placeholder="请选择性别">
                        <el-option label="男" value="男" />
                        <el-option label="女" value="女" />
                        <el-option label="其他" value="其他" />
                    </el-select>
                </el-form-item>

                <el-form-item label="描述" required>
                    <el-input
                        v-model="characterForm.description"
                        type="textarea"
                        placeholder="描述角色的性格特点，生活习惯等"
                        :rows="3"
                    />
                </el-form-item>

                <!-- ========== 新增语音相关表单项 ========== -->
                <el-divider />
                <el-form-item label="GPT 模型">
                    <el-select v-model="characterForm.gpt_model" placeholder="请选择 GPT 模型" clearable filterable style="width: 100%">
                        <el-option v-for="model in gptModels" :key="model.value" :label="model.label" :value="model.value" />
                    </el-select>
                    <div class="form-tip">选择 GPT-SoVITS GPT 模型权重文件 (.ckpt)</div>
                </el-form-item>

                <el-form-item label="SoVITS 模型">
                    <el-select v-model="characterForm.sovits_model" placeholder="请选择 SoVITS 模型" clearable filterable style="width: 100%">
                        <el-option v-for="model in sovitsModels" :key="model.value" :label="model.label" :value="model.value" />
                    </el-select>
                    <div class="form-tip">选择 GPT-SoVITS SoVITS 模型权重文件 (.pth)</div>
                </el-form-item>

                <el-form-item label="输出语种">
                    <el-select v-model="characterForm.voice_language" placeholder="请选择输出语种" clearable style="width: 100%">
                        <el-option v-for="lang in voiceLanguages" :key="lang.value" :label="lang.label" :value="lang.value" />
                    </el-select>
                    <div class="form-tip">选择角色语音输出的语种</div>
                </el-form-item>

                <el-divider />
                <el-form-item label="参考语音">
                    <div class="reference-audio-section">
                        <div class="audio-upload-area" v-if="!audioFile">
                            <el-upload class="audio-uploader" action="" :show-file-list="false" :before-upload="handleAudioFileSelect" accept=".wav,.mp3,.flac,.ogg,.m4a,.aac">
                                <div class="upload-area">
                                    <el-icon size="40"><Upload /></el-icon>
                                    <p>点击上传参考语音</p>
                                    <p class="upload-tip">支持 WAV、MP3、FLAC、OGG、M4A、AAC 格式</p>
                                </div>
                            </el-upload>
                        </div>
                        <div v-else class="uploaded-audio-info">
                            <el-icon size="24" color="#07c160"><Headset /></el-icon>
                            <span class="audio-filename">{{ audioFile.name }}</span>
                            <el-button type="danger" size="small" @click="clearAudioFile"><el-icon><Close /></el-icon>清除</el-button>
                        </div>
                        <div v-if="editingCharacter && characterForm.reference_audio && !audioFile" class="existing-audio-player">
                            <div class="player-label">当前参考语音：</div>
                            <audio :src="getAudioUrl(characterForm.reference_audio)" controls class="audio-player">您的浏览器不支持音频播放</audio>
                        </div>
                        <div class="form-tip">上传参考语音用于 GPT-SoVITS 语音合成</div>
                    </div>
                </el-form-item>

                <el-form-item label="参考语音文本">
                    <el-input v-model="characterForm.reference_audio_text" type="textarea" placeholder="请输入参考语音的文本内容" :rows="3" />
                    <div class="form-tip">参考语音文本需要与上传的音频内容一致</div>
                </el-form-item>

                <el-form-item label="参考语音语种">
                    <el-select v-model="characterForm.reference_audio_language" placeholder="请选择参考语音语种" clearable style="width: 100%">
                        <el-option v-for="lang in voiceLanguages" :key="lang.value" :label="lang.label" :value="lang.value" />
                    </el-select>
                    <div class="form-tip">选择参考语音的语种，需与音频内容匹配</div>
                </el-form-item>
                <!-- ========== 语音表单项结束 ========== -->

                <el-form-item label="其他属性">
                    <div v-for="(attr, index) in customAttributes" :key="index" class="custom-attribute">
                        <el-input v-model="attr.key" placeholder="属性名" style="width: 120px" />
                        <el-input v-model="attr.value" placeholder="属性值" style="width: 200px; margin-left: 10px" />
                        <el-button type="danger" circle size="small" @click="removeAttribute(index)">
                            <el-icon><Close /></el-icon>
                        </el-button>
                    </div>
                    <el-button type="primary" plain @click="addAttribute">
                        <el-icon><Plus /></el-icon>
                        添加属性
                    </el-button>
                </el-form-item>

                <!-- 角色台词和性格分析（仅在编辑时显示） -->
                <template v-if="editingCharacter">
                    <el-divider />
                    <el-form-item label="角色台词">
                        <el-input
                            v-model="characterForm.role_dialogue"
                            type="textarea"
                            placeholder="角色的台词对话内容"
                            :rows="5"
                        />
                        <div class="form-tip">
                            此字段可由台词训练功能自动生成，也可手动编辑修改
                        </div>
                    </el-form-item>

                    <el-form-item label="性格分析">
                        <el-input
                            v-model="characterForm.personality_by_dialogue"
                            type="textarea"
                            placeholder="基于对话的性格分析"
                            :rows="5"
                        />
                        <div class="form-tip">
                            此字段可由台词训练功能自动生成，也可手动编辑修改
                        </div>
                    </el-form-item>
                </template>
            </el-form>

            <template #footer>
                <span class="dialog-footer">
                    <el-button @click="closeCreateDialog">取消</el-button>
                    <el-button type="primary" @click="saveCharacter">
                        {{ editingCharacter ? '更新' : '创建' }}
                    </el-button>
                </span>
            </template>
        </el-dialog>

        <!-- 角色头像对话框（保持原样，功能正常） -->
        <el-dialog
            v-model="showAvatarDialog"
            :title="avatarTitle"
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
                        @click="uploadCharacterAvatarFile"
                        type="primary"
                        :loading="uploading"
                        :disabled="!isCropValid"
                    >
                        确定
                    </el-button>
                </span>
            </template>
        </el-dialog>

        <!-- 角色台词训练对话框（保持不变） -->
        <el-dialog
            v-model="showTrainDialog"
            :title="`${selectedCharacter?.name} - 台词训练`"
            width="600px"
        >
            <div class="train-dialogue-container">
                <el-tabs v-model="trainTab" class="train-tabs">
                    <el-tab-pane label="文本输入" name="text">
                        <div class="text-input-section">
                            <el-input
                                v-model="dialogueText"
                                type="textarea"
                                placeholder="请输入该角色过往演绎过的剧本对话内容..."
                                :rows="10"
                                resize="none"
                            />
                            <div class="text-tips">
                                <p>💡 提示：</p>
                                <ul>
                                    <li>输入包含该角色的对话内容</li>
                                    <li>系统将自动提取角色的台词和性格特征</li>
                                    <li>支持中文、英文等多种语言</li>
                                </ul>
                            </div>
                        </div>
                    </el-tab-pane>
                    <el-tab-pane label="文件上传" name="file">
                        <div class="file-upload-section">
                            <el-upload
                                class="dialogue-uploader"
                                action=""
                                :show-file-list="false"
                                :before-upload="handleFileUpload"
                                accept=".txt,.doc,.docx,.pdf,.epub"
                                :disabled="uploadingDialogue"
                            >
                                <div class="upload-area">
                                    <el-icon size="50"><Upload /></el-icon>
                                    <p>点击上传文件</p>
                                    <p class="upload-tip">支持 TXT、DOC、DOCX、PDF、EPUB 格式</p>
                                </div>
                            </el-upload>

                            <div v-if="uploadedFileName" class="uploaded-file">
                                <el-icon><Document /></el-icon>
                                <span>{{ uploadedFileName }}</span>
                                <el-button type="text" @click="clearUploadedFile">清除</el-button>
                            </div>
                        </div>
                    </el-tab-pane>
                </el-tabs>

                <div class="train-info">
                    <h4>训练说明：</h4>
                    <p>系统将使用AgentManager分析文本，提取：</p>
                    <ul>
                        <li>📝 角色的所有台词对话</li>
                        <li>🎭 基于对话的性格特征分析</li>
                        <li>🤝 人际关系和互动模式</li>
                        <li>💭 关键记忆和情感表达</li>
                    </ul>
                </div>
            </div>

            <template #footer>
                <span class="dialog-footer">
                    <el-button @click="showTrainDialog = false">取消</el-button>
                    <el-button
                        type="primary"
                        @click="startTraining"
                        :loading="training"
                        :disabled="!canStartTraining"
                    >
                        {{ training ? '训练中...' : '开始训练' }}
                    </el-button>
                </span>
            </template>
        </el-dialog>

        <!-- 角色导入对话框（保持不变） -->
        <el-dialog
            v-model="showImportDialog"
            title="导入角色"
            width="500px"
        >
            <div class="import-container">
                <div class="import-section">
                    <el-upload
                        class="import-uploader"
                        action=""
                        :show-file-list="false"
                        :before-upload="handleImportFileSelect"
                        accept=".json"
                        :disabled="importing"
                    >
                        <div class="upload-area">
                            <el-icon size="50"><Upload /></el-icon>
                            <p>点击上传角色导出文件</p>
                            <p class="upload-tip">支持JSON格式，大小不超过5MB</p>
                        </div>
                    </el-upload>

                    <div v-if="importFileName" class="uploaded-file">
                        <el-icon><Document /></el-icon>
                        <span>{{ importFileName }}</span>
                        <el-button type="text" @click="clearImportFile">清除</el-button>
                    </div>
                </div>

                <div class="import-info">
                    <h4>导入说明：</h4>
                    <ul>
                        <li>📁 支持从其他用户导出的角色文件</li>
                        <li>🖼️ 包含角色信息和头像（base64编码）</li>
                        <li>⚠️ 角色名不能与现有角色重复</li>
                        <li>✅ 导入后角色将添加到您的角色列表中</li>
                    </ul>
                </div>
            </div>

            <template #footer>
                <span class="dialog-footer">
                    <el-button @click="showImportDialog = false">取消</el-button>
                    <el-button
                        type="primary"
                        @click="importCharacter"
                        :loading="importing"
                        :disabled="!importFile"
                    >
                        {{ importing ? '导入中...' : '导入角色' }}
                    </el-button>
                </span>
            </template>
        </el-dialog>
    </div>
</template>

<script setup>
import { ref, onMounted, computed, reactive, nextTick, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Close, Upload, RefreshLeft, RefreshRight, Refresh, FullScreen, Document, Headset } from '@element-plus/icons-vue'
import { useCharacterStore } from '../store'

const characterStore = useCharacterStore()
const characters = computed(() => characterStore.characters)

const showCreateDialog = ref(false)
const editingCharacter = ref(null)
const showAvatarDialog = ref(false)
const selectedCharacter = ref(null)

// ========== 语音相关响应式变量 ==========
const gptModels = ref([])
const sovitsModels = ref([])
const voiceLanguages = ref([])
const audioFile = ref(null)

// 角色表单，添加语音字段
const characterForm = ref({
    name: '',
    gender: '',
    description: '',
    gpt_model: '',
    sovits_model: '',
    voice_language: '',
    reference_audio: '',
    reference_audio_text: '',
    reference_audio_language: ''
})

const customAttributes = ref([])

// 头像上传相关（保持原样，功能正常）
const avatarTitle = ref('上传角色头像')
const selectedFile = ref(null)
const cropImageSrc = ref('')
const cropCanvasRef = ref(null)
const cropWrapperRef = ref(null)
const previewCanvasRef = ref(null)

const zoom = ref(1)
const aspectRatio = ref('1')
const uploading = ref(false)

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
    minSize: 50,
    maxSize: 500,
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

// ========== 台词训练相关 ==========
const showTrainDialog = ref(false)
const trainTab = ref('text')
const dialogueText = ref('')
const uploadedFile = ref(null)
const uploadedFileName = ref('')
const uploadingDialogue = ref(false)
const training = ref(false)

// ========== 角色导入相关 ==========
const showImportDialog = ref(false)
const importFile = ref(null)
const importFileName = ref('')
const importing = ref(false)

// ========== 生命周期 ==========
onMounted(() => {
    characterStore.fetchCharacters()
    fetchVoiceOptions()  // 加载语音选项
})

// ========== 语音选项加载 ==========
const fetchVoiceOptions = async () => {
    try {
        const gptModelsResponse = await fetch('http://localhost:5000/api/voice-models', { headers: { 'Content-Type': 'application/json' }, credentials: 'include' })
        const gptModelsData = await gptModelsResponse.json()
        if (gptModelsData.success) gptModels.value = gptModelsData.models

        const sovitsModelsResponse = await fetch('http://localhost:5000/api/sovits-models', { headers: { 'Content-Type': 'application/json' }, credentials: 'include' })
        const sovitsModelsData = await sovitsModelsResponse.json()
        if (sovitsModelsData.success) sovitsModels.value = sovitsModelsData.models

        const languagesResponse = await fetch('http://localhost:5000/api/voice-languages', { headers: { 'Content-Type': 'application/json' }, credentials: 'include' })
        const languagesData = await languagesResponse.json()
        if (languagesData.success) voiceLanguages.value = languagesData.languages
    } catch (error) {
        console.error('加载语音选项失败:', error)
    }
}

// ========== 辅助函数 ==========
const truncateDescription = (text, maxLength = 80) => {
    if (!text) return '暂无描述'
    if (text.length <= maxLength) return text
    return text.substring(0, maxLength) + '...'
}

const getAvatarUrl = (avatarPath) => {
    if (!avatarPath) return ''
    if (avatarPath.startsWith('data:') || avatarPath.startsWith('http')) {
        return avatarPath
    }
    return `http://localhost:5000${avatarPath}`
}

const getAudioUrl = (audioPath) => {
    if (!audioPath) return ''
    if (audioPath.startsWith('http')) return audioPath
    return `http://localhost:5000${audioPath}`
}

// ========== 角色头像相关（原样） ==========
const showCharacterAvatar = (character) => {
    if (character.avatar) {
        ElMessageBox.alert(`
            <div style="text-align: center;">
                <img src="${getAvatarUrl(character.avatar)}" style="width: 300px; height: 300px; object-fit: cover; border-radius: 8px; margin-bottom: 10px;" />
                <h3 style="margin: 10px 0; color: #333;">${character.name}</h3>
            </div>
        `, '角色头像预览', {
            dangerouslyUseHTMLString: true,
            customClass: 'avatar-preview-dialog',
            confirmButtonText: '关闭'
        })
    }
}

const uploadCharacterAvatar = (character) => {
    selectedCharacter.value = character
    avatarTitle.value = `上传${character.name}的头像`
    showAvatarDialog.value = true
    selectedFile.value = null
    cropImageSrc.value = ''
}

const handleFileSelect = (file) => {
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

const setupCanvas = () => {
    if (!cropCanvasRef.value || !cropWrapperRef.value) return

    const wrapper = cropWrapperRef.value
    canvasWidth = wrapper.clientWidth
    canvasHeight = wrapper.clientHeight

    cropCanvasRef.value.width = canvasWidth
    cropCanvasRef.value.height = canvasHeight

    const scaleX = canvasWidth / image.width
    const scaleY = canvasHeight / image.height
    imageScale = Math.min(scaleX, scaleY)

    imageX = (canvasWidth - image.width * imageScale) / 2
    imageY = (canvasHeight - image.height * imageScale) / 2

    drawCanvas()
}

const initCropBox = () => {
    const size = Math.min(canvasWidth, canvasHeight) * 0.6
    cropBox.x = (canvasWidth - size) / 2
    cropBox.y = (canvasHeight - size) / 2
    cropBox.width = size
    cropBox.height = size
}

const drawCanvas = () => {
    if (!cropCanvasRef.value || !image) return

    const ctx = cropCanvasRef.value.getContext('2d')
    ctx.clearRect(0, 0, canvasWidth, canvasHeight)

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

const startDrag = (e) => {
    cropBox.isDragging = true
    cropBox.startX = e.clientX
    cropBox.startY = e.clientY
    cropBox.startCropX = cropBox.x
    cropBox.startCropY = cropBox.y

    document.addEventListener('mousemove', handleDrag)
    document.addEventListener('mouseup', stopDrag)
}

const handleDrag = (e) => {
    if (!cropBox.isDragging) return

    const dx = e.clientX - cropBox.startX
    const dy = e.clientY - cropBox.startY

    let newX = cropBox.startCropX + dx
    let newY = cropBox.startCropY + dy

    newX = Math.max(0, Math.min(newX, canvasWidth - cropBox.width))
    newY = Math.max(0, Math.min(newY, canvasHeight - cropBox.height))

    cropBox.x = newX
    cropBox.y = newY

    drawCanvas()
    drawCropBox()
    updatePreview()
}

const stopDrag = () => {
    cropBox.isDragging = false
    document.removeEventListener('mousemove', handleDrag)
    document.removeEventListener('mouseup', stopDrag)
}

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

const stopResize = () => {
    cropBox.isResizing = false
    cropBox.resizeDirection = null
    document.removeEventListener('mousemove', handleResize)
    document.removeEventListener('mouseup', stopResize)
}

const drawCropBox = () => {
    if (!cropCanvasRef.value) return

    const ctx = cropCanvasRef.value.getContext('2d')

    ctx.save()
    ctx.fillStyle = 'rgba(0, 0, 0, 0.5)'
    ctx.fillRect(0, 0, canvasWidth, canvasHeight)

    ctx.globalCompositeOperation = 'destination-out'
    ctx.fillRect(cropBox.x, cropBox.y, cropBox.width, cropBox.height)
    ctx.globalCompositeOperation = 'source-over'
    ctx.restore()

    ctx.save()
    ctx.strokeStyle = '#07c160'
    ctx.lineWidth = 2
    ctx.setLineDash([5, 5])
    ctx.strokeRect(cropBox.x, cropBox.y, cropBox.width, cropBox.height)
    ctx.restore()

    ctx.save()
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.3)'
    ctx.lineWidth = 1
    ctx.beginPath()

    const v1 = cropBox.x + cropBox.width / 3
    const v2 = cropBox.x + (cropBox.width * 2) / 3
    ctx.moveTo(v1, cropBox.y)
    ctx.lineTo(v1, cropBox.y + cropBox.height)
    ctx.moveTo(v2, cropBox.y)
    ctx.lineTo(v2, cropBox.y + cropBox.height)

    const h1 = cropBox.y + cropBox.height / 3
    const h2 = cropBox.y + (cropBox.height * 2) / 3
    ctx.moveTo(cropBox.x, h1)
    ctx.lineTo(cropBox.x + cropBox.width, h1)
    ctx.moveTo(cropBox.x, h2)
    ctx.lineTo(cropBox.x + cropBox.width, h2)

    ctx.stroke()
    ctx.restore()
}

const updatePreview = () => {
    if (!previewCanvasRef.value || !image) return

    const cropX = (cropBox.x - imageX) / (imageScale * zoom.value)
    const cropY = (cropBox.y - imageY) / (imageScale * zoom.value)
    const cropWidth = cropBox.width / (imageScale * zoom.value)
    const cropHeight = cropBox.height / (imageScale * zoom.value)

    const previewCtx = previewCanvasRef.value.getContext('2d')
    previewCanvasRef.value.width = 120
    previewCanvasRef.value.height = 120

    previewCtx.clearRect(0, 0, 120, 120)

    previewCtx.beginPath()
    previewCtx.arc(60, 60, 60, 0, Math.PI * 2)
    previewCtx.closePath()
    previewCtx.clip()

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

    const rotatedCanvas = document.createElement('canvas')
    const ctx = rotatedCanvas.getContext('2d')

    rotatedCanvas.width = image.height
    rotatedCanvas.height = image.width

    ctx.translate(rotatedCanvas.width / 2, rotatedCanvas.height / 2)
    ctx.rotate(degree * Math.PI / 180)
    ctx.translate(-image.width / 2, -image.height / 2)
    ctx.drawImage(image, 0, 0)

    image.src = rotatedCanvas.toDataURL()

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

const uploadCharacterAvatarFile = async () => {
    if (!image) {
        ElMessage.warning('请先选择并裁剪图片！')
        return
    }

    if (!selectedCharacter.value) {
        ElMessage.error('未选择角色')
        return
    }

    uploading.value = true

    try {
        const cropX = (cropBox.x - imageX) / (imageScale * zoom.value)
        const cropY = (cropBox.y - imageY) / (imageScale * zoom.value)
        const cropWidth = cropBox.width / (imageScale * zoom.value)
        const cropHeight = cropBox.height / (imageScale * zoom.value)

        const canvas = document.createElement('canvas')
        canvas.width = 400
        canvas.height = 400
        const ctx = canvas.getContext('2d')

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

        canvas.toBlob(async (blob) => {
            if (!blob) {
                ElMessage.error('生成图片文件失败')
                uploading.value = false
                return
            }

            try {
                const formData = new FormData()
                formData.append('avatar', blob, 'avatar.png')

                const result = await characterStore.uploadCharacterAvatar(selectedCharacter.value.id, formData)

                if (result.success) {
                    ElMessage.success('角色头像上传成功')
                    showAvatarDialog.value = false
                    resetAvatarCropper()
                    await characterStore.fetchCharacters()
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

// ========== 语音音频上传 ==========
const handleAudioFileSelect = (file) => {
    const validExtensions = ['.wav', '.mp3', '.flac', '.ogg', '.m4a', '.aac']
    const fileExtension = file.name.substring(file.name.lastIndexOf('.')).toLowerCase()
    if (!validExtensions.includes(fileExtension)) {
        ElMessage.error('只能上传音频文件！')
        return false
    }
    if (file.size / 1024 / 1024 >= 10) {
        ElMessage.error('文件大小不能超过 10MB！')
        return false
    }
    audioFile.value = file
    return false
}

const clearAudioFile = () => {
    audioFile.value = null
}

// ========== 角色创建/编辑 ==========
const openCreateDialog = () => {
    resetForm()
    showCreateDialog.value = true
}

const closeCreateDialog = () => {
    resetForm()
    showCreateDialog.value = false
}

const editCharacter = (character) => {
    editingCharacter.value = character
    characterForm.value = {
        name: character.name,
        gender: character.gender,
        description: character.description,
        role_dialogue: character.role_dialogue || '',
        personality_by_dialogue: character.personality_by_dialogue || '',
        gpt_model: character.gpt_model || '',
        sovits_model: character.sovits_model || '',
        voice_language: character.voice_language || '',
        reference_audio: character.reference_audio || '',
        reference_audio_text: character.reference_audio_text || '',
        reference_audio_language: character.reference_audio_language || ''
    }
    customAttributes.value = Object.entries(character.custom_attributes || {}).map(([key, value]) => ({
        key,
        value
    }))
    audioFile.value = null
    showCreateDialog.value = true
}

const addAttribute = () => {
    customAttributes.value.push({ key: '', value: '' })
}

const removeAttribute = (index) => {
    customAttributes.value.splice(index, 1)
}

const resetForm = () => {
    characterForm.value = {
        name: '',
        gender: '',
        description: '',
        gpt_model: '',
        sovits_model: '',
        voice_language: '',
        reference_audio: '',
        reference_audio_text: '',
        reference_audio_language: ''
    }
    customAttributes.value = []
    editingCharacter.value = null
    audioFile.value = null
}

const uploadReferenceAudio = async (characterId) => {
    if (!audioFile.value) return null
    try {
        const formData = new FormData()
        formData.append('audio', audioFile.value)
        formData.append('reference_text', characterForm.value.reference_audio_text || '')
        formData.append('reference_language', characterForm.value.reference_audio_language || '')
        const response = await fetch(`http://localhost:5000/api/characters/${characterId}/upload-reference-audio`, {
            method: 'POST',
            credentials: 'include',
            body: formData
        })
        const result = await response.json()
        if (result.success) return result.audio_url
        else {
            ElMessage.error(result.error || '音频上传失败')
            return null
        }
    } catch (error) {
        ElMessage.error('音频上传出错：' + error.message)
        return null
    }
}

const saveCharacter = async () => {
    if (!characterForm.value.name || !characterForm.value.gender || !characterForm.value.description) {
        ElMessage.error('请填写完整信息')
        return
    }

    const characterData = {
        ...characterForm.value,
        custom_attributes: customAttributes.value
            .filter(attr => attr.key && attr.value)
            .reduce((obj, attr) => {
                obj[attr.key] = attr.value
                return obj
            }, {})
    }

    let result
    if (editingCharacter.value) {
        // 更新：如果有新音频则上传
        if (audioFile.value) {
            const audioUrl = await uploadReferenceAudio(editingCharacter.value.id)
            if (audioUrl) characterData.reference_audio = audioUrl
        }
        result = await characterStore.updateCharacter(editingCharacter.value.id, characterData)
    } else {
        result = await characterStore.createCharacter(characterData)
        if (result.success && audioFile.value && result.character?.id) {
            const audioUrl = await uploadReferenceAudio(result.character.id)
            if (audioUrl) {
                await characterStore.updateCharacter(result.character.id, { reference_audio: audioUrl })
                await characterStore.fetchCharacters()
            }
        }
    }

    if (result.success) {
        ElMessage.success(editingCharacter.value ? '角色更新成功' : '角色创建成功')
        showCreateDialog.value = false
        resetForm()
    } else {
        ElMessage.error(result.error)
    }
}

const deleteCharacter = async (id) => {
    try {
        await ElMessageBox.confirm('确定要删除这个角色吗？', '确认删除', {
            confirmButtonText: '确定',
            cancelButtonText: '取消',
            type: 'warning'
        })

        const result = await characterStore.deleteCharacter(id)
        if (result.success) {
            ElMessage.success('角色删除成功')
        } else {
            ElMessage.error(result.error)
        }
    } catch {
        // 用户取消删除
    }
}

// 监听宽高比变化（头像裁剪用）
watch(aspectRatio, () => {
    if (aspectRatio.value !== 'free') {
        const ratio = eval(aspectRatio.value)
        const centerX = cropBox.x + cropBox.width / 2
        const centerY = cropBox.y + cropBox.height / 2

        if (cropBox.width / cropBox.height > ratio) {
            cropBox.width = cropBox.height * ratio
        } else {
            cropBox.height = cropBox.width / ratio
        }

        cropBox.x = centerX - cropBox.width / 2
        cropBox.y = centerY - cropBox.height / 2

        cropBox.x = Math.max(0, Math.min(cropBox.x, canvasWidth - cropBox.width))
        cropBox.y = Math.max(0, Math.min(cropBox.y, canvasHeight - cropBox.height))

        drawCanvas()
        drawCropBox()
        updatePreview()
    }
})

// 监听窗口大小变化（头像裁剪用）
window.addEventListener('resize', () => {
    if (selectedFile.value && cropCanvasRef.value) {
        setupCanvas()
        updatePreview()
    }
})

// ========== 台词训练相关函数 ==========
const canStartTraining = computed(() => {
    if (trainTab.value === 'text') {
        return dialogueText.value.trim().length > 0
    } else {
        return uploadedFile.value !== null
    }
})

const trainCharacterDialogue = (character) => {
    selectedCharacter.value = character
    showTrainDialog.value = true
    dialogueText.value = ''
    uploadedFile.value = null
    uploadedFileName.value = ''
    trainTab.value = 'text'
}

const handleFileUpload = (file) => {
    const validTypes = ['.txt', '.doc', '.docx', '.pdf', '.epub']
    const fileExtension = file.name.substring(file.name.lastIndexOf('.')).toLowerCase()

    if (!validTypes.includes(fileExtension)) {
        ElMessage.error('不支持的文件格式，请上传 TXT、DOC、DOCX、PDF 或 EPUB 文件')
        return false
    }

    const isLt10M = file.size / 1024 / 1024 < 10
    if (!isLt10M) {
        ElMessage.error('文件大小不能超过 10MB')
        return false
    }

    uploadedFile.value = file
    uploadedFileName.value = file.name

    if (fileExtension === '.txt') {
        const reader = new FileReader()
        reader.onload = (e) => {
            dialogueText.value = e.target.result
            trainTab.value = 'text'
        }
        reader.readAsText(file)
    }

    return false
}

const clearUploadedFile = () => {
    uploadedFile.value = null
    uploadedFileName.value = ''
}

const startTraining = async () => {
    if (!selectedCharacter.value) {
        ElMessage.error('未选择角色')
        return
    }

    training.value = true

    try {
        let result

        if (trainTab.value === 'text') {
            const textData = dialogueText.value.trim()
            if (!textData) {
                ElMessage.error('请输入对话内容')
                return
            }

            result = await characterStore.trainCharacterDialogue(
                selectedCharacter.value.id,
                textData
            )
        } else {
            if (!uploadedFile.value) {
                ElMessage.error('请上传文件')
                return
            }

            result = await characterStore.trainCharacterDialogue(
                selectedCharacter.value.id,
                null,
                uploadedFile.value
            )
        }

        if (result.success) {
            ElMessage.success('角色台词训练成功！')
            showTrainDialog.value = false

            if (result.data?.data) {
                const data = result.data.data
                ElMessageBox.alert(
                    `<div style="max-height: 400px; overflow-y: auto;">
                        <h3>训练结果</h3>
                        <p><strong>角色：</strong>${data.character_name}</p>

                        <h4>提取的台词（${data.extracted_dialogues?.length || 0}条）：</h4>
                        <ul style="margin-left: 20px;">
                            ${(data.extracted_dialogues || []).slice(0, 5).map(d => `<li>${d}</li>`).join('')}
                            ${(data.extracted_dialogues || []).length > 5 ? `<li>... 还有 ${data.extracted_dialogues.length - 5} 条台词</li>` : ''}
                        </ul>

                        <h4>性格分析：</h4>
                        <p><strong>总结：</strong>${data.summary || '无'}</p>

                        <h5>特征：</h5>
                        <ul style="margin-left: 20px;">
                            ${(data.personality_analysis?.traits || []).map(t => `<li>${t}</li>`).join('')}
                        </ul>
                    </div>`,
                    '训练完成',
                    {
                        dangerouslyUseHTMLString: true,
                        customClass: 'training-result-dialog'
                    }
                )
            }
        } else {
            ElMessage.error(result.error || '训练失败')
        }
    } catch (error) {
        ElMessage.error('训练过程中出错：' + error.message)
    } finally {
        training.value = false
    }
}

// ========== 角色导出 ==========
const exportCharacter = async (character) => {
    try {
        const result = await characterStore.exportCharacter(character.id)

        if (result.success) {
            const exportData = result.data.export_data
            const filename = result.data.download_filename || `character_${character.name}_${character.id}.json`

            const jsonStr = JSON.stringify(exportData, null, 2)
            const blob = new Blob([jsonStr], { type: 'application/json' })
            const url = URL.createObjectURL(blob)
            const link = document.createElement('a')
            link.href = url
            link.download = filename
            document.body.appendChild(link)
            link.click()
            document.body.removeChild(link)
            URL.revokeObjectURL(url)

            ElMessage.success(`角色"${character.name}"导出成功！文件已下载`)
        } else {
            ElMessage.error(result.error || '导出失败')
        }
    } catch (error) {
        ElMessage.error('导出过程中出错：' + error.message)
    }
}

// ========== 角色导入 ==========
const handleImportFileSelect = (file) => {
    const validTypes = ['.json']
    const fileExtension = file.name.substring(file.name.lastIndexOf('.')).toLowerCase()

    if (!validTypes.includes(fileExtension)) {
        ElMessage.error('只支持JSON格式的文件')
        return false
    }

    const isLt5M = file.size / 1024 / 1024 < 5
    if (!isLt5M) {
        ElMessage.error('文件大小不能超过 5MB')
        return false
    }

    importFile.value = file
    importFileName.value = file.name

    const reader = new FileReader()
    reader.onload = (e) => {
        try {
            const content = e.target.result
            JSON.parse(content)
        } catch (error) {
            ElMessage.error('文件格式错误，请上传有效的角色导出文件')
            importFile.value = null
            importFileName.value = ''
        }
    }
    reader.readAsText(file)

    return false
}

const clearImportFile = () => {
    importFile.value = null
    importFileName.value = ''
}

const importCharacter = async () => {
    if (!importFile.value) {
        ElMessage.error('请选择要导入的文件')
        return
    }

    importing.value = true

    try {
        const reader = new FileReader()
        reader.onload = async (e) => {
            try {
                const content = e.target.result
                const exportData = JSON.parse(content)

                if (!exportData.character || !exportData.character.name) {
                    ElMessage.error('无效的角色导出文件格式')
                    importing.value = false
                    return
                }

                const result = await characterStore.importCharacter(exportData)

                if (result.success) {
                    ElMessage.success(`角色"${exportData.character.name}"导入成功！`)
                    showImportDialog.value = false
                    clearImportFile()
                } else {
                    ElMessage.error(result.error || '导入失败')
                }
            } catch (error) {
                ElMessage.error('解析文件失败：' + error.message)
            } finally {
                importing.value = false
            }
        }

        reader.onerror = () => {
            ElMessage.error('读取文件失败')
            importing.value = false
        }

        reader.readAsText(importFile.value)
    } catch (error) {
        ElMessage.error('导入过程中出错：' + error.message)
        importing.value = false
    }
}
</script>

<style scoped>
.characters-container {
    padding: 20px;
    flex: 1;
}

.list-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
}

.list-header h2 {
    margin: 0;
    color: #333;
}

.characters-list {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.character-cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 20px;
    flex: 1;
    overflow-y: auto;
    padding-right: 5px;
}

/* 角色卡片：改为纵向布局，占满网格高度，确保同一行卡片等高 */
.character-card {
    display: flex;
    flex-direction: column;
    height: 100%;
    padding: 20px;
    background: white;
    border-radius: 12px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    cursor: pointer;
    transition: transform 0.3s, box-shadow 0.3s;
}

.character-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
}

/* 上方头像和信息区域：横向排列，撑开剩余空间 */
.character-main {
    display: flex;
    gap: 15px;
    align-items: flex-start;
    flex: 1;
    margin-bottom: 15px;
}

.character-avatar {
    width: 60px;
    height: 60px;
    border-radius: 30px;
    background: #07c160;
    color: white;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    font-weight: bold;
    flex-shrink: 0;
    overflow: hidden;
    cursor: pointer;
}

.avatar-image {
    width: 100%;
    height: 100%;
    object-fit: cover;
}

.avatar-placeholder {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #07c160;
    color: white;
    font-size: 24px;
    font-weight: bold;
}

.character-info {
    flex: 1;
}

.character-name {
    font-size: 18px;
    font-weight: 500;
    margin-bottom: 5px;
    color: #333;
}

.character-gender {
    color: #666;
    font-size: 14px;
    margin-bottom: 8px;
}

.character-description {
    color: #333;
    margin-bottom: 8px;
    line-height: 1.4;
    font-size: 14px;
    max-height: 4.2em;
    overflow: hidden;
    text-overflow: ellipsis;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
    cursor: default;
}

.character-custom {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 10px;
}

.character-custom span {
    background: #f0f0f0;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 12px;
    color: #666;
}

.more-attributes {
    background: #e6f7ff;
    color: #1890ff;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 12px;
    margin-left: 5px;
}

/* 底部按钮区域：水平排列，自动贴底 */
.character-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;    /* 两列等宽 */
  gap: 10px;                          /* 统一行列间距 */
  margin-top: auto;                   /* 贴底 */
  border-top: 1px solid #f0f0f0;      /* 分隔线 */
  padding-top: 16px;                  /* 与上方内容拉开距离 */
}

.character-actions .el-button {
  width: 100%;                        /* 填满网格单元格 */
  height: 36px;                        /* 固定高度，保证一致性 */
  margin: 0 !important;                 /* 覆盖 Element Plus 默认外边距 */
  padding: 0 8px;                       /* 统一内边距，文字过长时留有余地 */
  font-size: 14px;                      /* 统一字体大小 */
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;                  /* 防止文字换行 */
  box-sizing: border-box;
}

/* 确保卡片有足够的最小宽度，避免按钮被挤压 */
.character-card {
  min-width: 280px;
}

.custom-attribute {
    display: flex;
    align-items: center;
    margin-bottom: 10px;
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

/* 台词训练对话框样式 */
.train-dialogue-container {
    padding: 10px;
}

.train-tabs {
    margin-bottom: 20px;
}

.text-input-section {
    margin-bottom: 20px;
}

.text-tips {
    margin-top: 10px;
    padding: 10px;
    background-color: #f8f9fa;
    border-radius: 6px;
    font-size: 13px;
    color: #666;
}

.text-tips ul {
    margin: 5px 0 0 20px;
    padding: 0;
}

.text-tips li {
    margin-bottom: 3px;
}

.file-upload-section {
    text-align: center;
    padding: 20px;
}

.dialogue-uploader .upload-area {
    border: 2px dashed #ddd;
    border-radius: 8px;
    padding: 40px 20px;
    text-align: center;
    cursor: pointer;
    transition: border-color 0.3s;
}

.dialogue-uploader .upload-area:hover {
    border-color: #07c160;
}

.uploaded-file {
    margin-top: 15px;
    padding: 10px;
    background-color: #f0f9ff;
    border-radius: 6px;
    display: flex;
    align-items: center;
    gap: 10px;
}

.uploaded-file .el-icon {
    color: #07c160;
}

.train-info {
    margin-top: 20px;
    padding: 15px;
    background-color: #f8f9fa;
    border-radius: 8px;
    border-left: 4px solid #07c160;
}

.train-info h4 {
    margin: 0 0 10px 0;
    color: #333;
}

.train-info p {
    margin: 0 0 10px 0;
    color: #666;
}

.train-info ul {
    margin: 0;
    padding-left: 20px;
    color: #666;
}

.train-info li {
    margin-bottom: 5px;
}

/* ========== 参考语音相关样式（从第一个版本添加） ========== */
.reference-audio-section {
    width: 100%;
}

.audio-upload-area {
    margin-bottom: 10px;
}

.audio-uploader .upload-area {
    border: 2px dashed #ddd;
    border-radius: 8px;
    padding: 30px 20px;
    text-align: center;
    cursor: pointer;
    transition: border-color 0.3s;
}

.audio-uploader .upload-area:hover {
    border-color: #07c160;
}

.uploaded-audio-info {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px;
    background-color: #f0f9ff;
    border-radius: 6px;
    border: 1px solid #e1f3d8;
}

.audio-filename {
    flex: 1;
    font-size: 14px;
    color: #333;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.existing-audio-player {
    margin-top: 10px;
    padding: 10px;
    background-color: #f8f9fa;
    border-radius: 6px;
}

.player-label {
    font-size: 12px;
    color: #666;
    margin-bottom: 8px;
}

.audio-player {
    width: 100%;
    height: 40px;
}

.form-tip {
    font-size: 12px;
    color: #999;
    margin-top: 5px;
    line-height: 1.4;
}
</style>