<template>
    <div class="ai-toolbox-container">
        <div class="toolbox-content">
            <!-- 功能导航 -->
            <div class="toolbox-nav">
                <el-tabs v-model="activeTab" class="toolbox-tabs">
                    <el-tab-pane label="剧本专家" name="script-expert">
                        <template #label>
                            <div class="tab-label">
                                <el-icon><Document /></el-icon>
                                <span>剧本专家</span>
                            </div>
                        </template>
                    </el-tab-pane>
                    <el-tab-pane label="AI 绘图" name="ai-drawing">
                        <template #label>
                            <div class="tab-label">
                                <el-icon><Picture /></el-icon>
                                <span>AI 绘图</span>
                            </div>
                        </template>
                    </el-tab-pane>
                    <el-tab-pane label="AI 配音" name="ai-voice">
                        <template #label>
                            <div class="tab-label">
                                <el-icon><Microphone /></el-icon>
                                <span>AI 配音</span>
                            </div>
                        </template>
                    </el-tab-pane>
                </el-tabs>
            </div>

            <!-- 功能内容区域 -->
            <div class="toolbox-main">
                <!-- 剧本专家 -->
                <div v-if="activeTab === 'script-expert'" class="script-expert">
                    <div class="script-chat-container">
                        <!-- 左侧对话历史侧边栏 -->
                        <div class="history-sidebar" :class="{ 'collapsed': isHistoryCollapsed }">
                            <div class="sidebar-header">
                                <h4>对话历史</h4>
                                <el-button 
                                    type="text" 
                                    @click="toggleHistoryCollapse"
                                    class="collapse-button"
                                >
                                    <el-icon v-if="isHistoryCollapsed"><ArrowRight /></el-icon>
                                    <el-icon v-else><ArrowLeft /></el-icon>
                                </el-button>
                            </div>
                            
                            <div v-if="!isHistoryCollapsed" class="history-list">
                                <div class="history-actions">
                                    <el-button 
                                        type="primary" 
                                        size="small" 
                                        @click="loadScriptChats"
                                        :loading="loadingChats"
                                    >
                                        <el-icon><Refresh /></el-icon>
                                        刷新
                                    </el-button>
                                    <el-button 
                                        type="default" 
                                        size="small"
                                        @click="createNewChat"
                                    >
                                        <el-icon><Plus /></el-icon>
                                        新建对话
                                    </el-button>
                                </div>
                                
                                <div class="history-items">
                                    <div 
                                        v-for="chat in scriptChats" 
                                        :key="chat.id"
                                        :class="['history-item', { 'active': currentChatId === chat.id }]"
                                        @click="loadChat(chat.id)"
                                    >
                                        <div class="history-item-content">
                                            <div class="history-title">
                                                <el-icon><ChatDotRound /></el-icon>
                                                <span class="title-text">{{ chat.title || '未命名对话' }}</span>
                                            </div>
                                            <div class="history-meta">
                                                <span class="message-count">{{ chat.message_count || 0 }} 条消息</span>
                                                <span class="history-time">{{ formatTime(chat.updated_at) }}</span>
                                            </div>
                                        </div>
                                        <el-button 
                                            type="text" 
                                            size="small"
                                            @click.stop="deleteChat(chat.id)"
                                            class="delete-button"
                                        >
                                            <el-icon><Delete /></el-icon>
                                        </el-button>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- 主聊天区域 -->
                        <div class="main-chat-area">
                            <div class="chat-section">
                                <div class="chat-header">
                                    <h3>{{ currentChatTitle || '剧本创作助手' }}</h3>
                                    <p class="chat-subtitle">提供剧本创作建议，生成完整剧本大纲</p>
                                </div>

                                <div class="chat-messages" ref="chatMessagesRef">
                                    <div v-for="(message, index) in chatMessages" :key="index" 
                                         :class="['chat-message', message.role]">
                                        <div class="message-avatar">
                                            <el-avatar v-if="message.role === 'assistant'" 
                                                       :size="32" 
                                                       :icon="Document" />
                                            <el-avatar v-else 
                                                       :size="32" 
                                                       :icon="User" />
                                        </div>
                                        <div class="message-content">
                                            <div class="message-sender">
                                                {{ message.role === 'assistant' ? '剧本专家' : '我' }}
                                            </div>
                                            <div class="message-bubble">
                                                <div v-if="message.type === 'text'" class="message-text" v-html="compileMarkdown(message.content)">
                                                </div>
                                                <div v-else-if="message.type === 'script_outline'" class="script-outline">
                                                    <div class="outline-header">
                                                        <h4>📝 剧本大纲</h4>
                                                    </div>
                                                    <div class="outline-section">
                                                        <div class="outline-item">
                                                            <strong>剧本标题：</strong>
                                                            <span>{{ message.content.title }}</span>
                                                        </div>
                                                        <div class="outline-item">
                                                            <strong>题材类型：</strong>
                                                            <span>{{ message.content.genre }}</span>
                                                        </div>
                                                        <div class="outline-item">
                                                            <strong>故事背景：</strong>
                                                            <span>{{ message.content.background }}</span>
                                                        </div>
                                                        <div class="outline-item">
                                                            <strong>初始场景：</strong>
                                                            <span>{{ message.content.initial_scene }}</span>
                                                        </div>
                                                        <div class="outline-item">
                                                            <strong>结束场景：</strong>
                                                            <span>{{ message.content.final_scene }}</span>
                                                        </div>
                                                        <div class="outline-item">
                                                            <strong>建议幕数：</strong>
                                                            <span>{{ message.content.suggested_acts }}幕</span>
                                                        </div>
                                                        <div class="outline-item">
                                                            <strong>重要节点：</strong>
                                                            <ul>
                                                                <li v-for="(node, idx) in message.content.key_nodes" :key="idx">
                                                                    {{ node }}
                                                                </li>
                                                            </ul>
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                            <div class="message-actions">
                                                <el-button 
                                                    v-if="message.type === 'script_outline'"
                                                    type="text" 
                                                    size="small"
                                                    @click="copyScriptOutline(message.content)"
                                                    class="action-button"
                                                >
                                                    <el-icon><DocumentCopy /></el-icon>
                                                    复制大纲
                                                </el-button>
                                                <el-button 
                                                    type="text" 
                                                    size="small"
                                                    @click="copyMessageText(message.content)"
                                                    class="action-button"
                                                >
                                                    <el-icon><CopyDocument /></el-icon>
                                                    复制
                                                </el-button>
                                            </div>
                                            <div class="message-time">
                                                {{ message.time }}
                                            </div>
                                        </div>
                                    </div>
                                </div>

                                <div class="chat-input">
                                    <el-input
                                        v-model="userInput"
                                        type="textarea"
                                        :rows="3"
                                        placeholder="请输入你的剧本创作需求，例如：我想创作一个科幻爱情故事，发生在未来的火星殖民地..."
                                        @keyup.enter.ctrl="sendMessage"
                                        :disabled="sending || generatingOutline"
                                    />      
                                    <div class="input-actions">
                                        <div class="button-group">
                                            <el-tooltip content="发送消息与剧本专家进行对话交流" placement="top">
                                                <el-button type="primary" @click="sendMessage" :loading="sending">
                                                    发送
                                                </el-button>
                                            </el-tooltip>
                                            <el-tooltip content="清空当前对话记录" placement="top">
                                                <el-button @click="clearChat">
                                                    清空对话
                                                </el-button>
                                            </el-tooltip>
                                            <el-tooltip content="基于对话内容生成完整的剧本大纲（标题、题材、背景、场景、故事节点等）" placement="top">
                                                <el-button @click="generateScriptOutline" :loading="generatingOutline">
                                                    基于对话历史生成剧本大纲
                                                </el-button>
                                            </el-tooltip>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- AI 绘图 -->
                <div v-else-if="activeTab === 'ai-drawing'" class="ai-drawing">
                    <div class="drawing-container">
                        <!-- 选项卡：WebUI 界面和输出文件 -->
                        <el-tabs v-model="activeDrawingTab" class="drawing-tabs">
                            <el-tab-pane label="WebUI 界面" name="webui">
                                <!-- WebUI 界面容器 -->
                                <div class="webui-container" v-loading="loadingWebUI">
                                    <!-- 服务状态和控制 -->
                                    <div class="service-control">
                                        <el-alert
                                            :title="sdWebUIStatus.title"
                                            :type="sdWebUIStatus.type"
                                            :closable="false"
                                            :description="sdWebUIStatus.description"
                                            show-icon
                                        >
                                            <template #default>
                                                <div class="status-actions">
                                                    <el-button
                                                        type="primary"
                                                        size="small"
                                                        @click="checkSDWebUIStatus"
                                                        :loading="checkingStatus"
                                                        :icon="Refresh"
                                                    >
                                                        检查状态
                                                    </el-button>
                                                    <el-button
                                                        type="success"
                                                        size="small"
                                                        @click="startSDWebUI"
                                                        :loading="startingService"
                                                        :disabled="sdWebUIStatus.status === 'running'"
                                                        :icon="VideoPlay"
                                                    >
                                                        启动服务
                                                    </el-button>
                                                    <el-button
                                                        type="danger"
                                                        size="small"
                                                        @click="stopSDWebUI"
                                                        :loading="stoppingService"
                                                        :disabled="sdWebUIStatus.status !== 'running'"
                                                        :icon="VideoPause"
                                                    >
                                                        终止服务
                                                    </el-button>
                                                    <el-button
                                                        type="info"
                                                        size="small"
                                                        @click="openInNewTab"
                                                        :disabled="sdWebUIStatus.status !== 'running'"
                                                        :icon="Link"
                                                    >
                                                        新标签页打开
                                                    </el-button>
                                                </div>
                                            </template>
                                        </el-alert>
                                    </div>
                                    <div v-if="sdWebUIStatus.status === 'running'" class="webui-frame-container">
                                        <div class="frame-header">
                                            <span>Stable Diffusion WebUI 界面</span>
                                            <div class="frame-actions">
                                                <el-button
                                                    type="text"
                                                    size="small"
                                                    @click="reloadFrame"
                                                    :icon="Refresh"
                                                >
                                                    刷新
                                                </el-button>
                                                <el-button
                                                    type="text"
                                                    size="small"
                                                    @click="toggleFullscreen"
                                                    :icon="FullScreen"
                                                >
                                                    全屏
                                                </el-button>
                                            </div>
                                        </div>
                                        <iframe
                                            ref="webuiFrame"
                                            :src="webUIFrameSrc"
                                            class="webui-frame"
                                            @load="onFrameLoad"
                                            @error="onFrameError"
                                            allow="camera; microphone; fullscreen; autoplay; clipboard-read; clipboard-write"
                                        ></iframe>
                                    </div>
                                    <div v-else class="webui-placeholder">
                                        <div class="placeholder-content">
                                            <el-icon class="placeholder-icon"><Picture /></el-icon>
                                            <h4>SD-WebUI 服务未运行</h4>
                                            <p>请先启动 SD-WebUI 服务以使用 AI 绘图功能</p>
                                            <el-button
                                                type="primary"
                                                @click="startSDWebUI"
                                                :loading="startingService"
                                                :icon="VideoPlay"
                                            >
                                                启动 SD-WebUI 服务
                                            </el-button>
                                            <div class="placeholder-tips">
                                                <p><strong>提示：</strong></p>
                                                <ul>
                                                    <li>首次启动可能需要几分钟时间加载模型</li>
                                                    <li>服务将运行在本地端口 7860</li>
                                                    <li>确保已安装必要的 Python 依赖和 CUDA 环境</li>
                                                    <li>服务启动后，界面将自动加载</li>
                                                </ul>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </el-tab-pane>

                            <el-tab-pane label="输出文件" name="outputs">
                                <!-- 输出文件管理器 -->
                                <div class="outputs-container" v-loading="loadingOutputs">
                                    <!-- 面包屑导航 -->
                                    <div class="breadcrumb-bar">
                                        <el-breadcrumb separator="/">
                                            <el-breadcrumb-item>
                                                <a href="#" @click.prevent="loadOutputs('')">
                                                    <el-icon><Folder /></el-icon>
                                                    输出目录
                                                </a>
                                            </el-breadcrumb-item>
                                            <el-breadcrumb-item
                                                v-for="(item, index) in folderHistory"
                                                :key="index"
                                            >
                                                <a href="#" @click.prevent="navigateToBreadcrumb(index)">
                                                    {{ item.name }}
                                                </a>
                                            </el-breadcrumb-item>
                                        </el-breadcrumb>
                                        <div class="breadcrumb-actions">
                                            <el-button
                                                type="text"
                                                size="small"
                                                @click="goToParentFolder"
                                                :disabled="!currentFolderPath"
                                                :icon="ArrowUp"
                                            >
                                                上一级
                                            </el-button>
                                            <el-button
                                                type="text"
                                                size="small"
                                                @click="loadOutputs(currentFolderPath)"
                                                :icon="Refresh"
                                            >
                                                刷新
                                            </el-button>
                                        </div>
                                    </div>
                                    <!-- 文件夹列表 -->
                                    <div class="folder-grid" v-if="folders.length > 0">
                                        <h4 class="section-title"><el-icon><Folder /></el-icon> 文件夹</h4>
                                        <div class="folder-items">
                                            <div 
                                                v-for="folder in folders"
                                                :key="folder.relative_path || folder.name"
                                                class="folder-item"
                                                @click="openFolder(folder)"
                                            >
                                                <div class="folder-icon">
                                                    <el-icon :size="48"><Folder /></el-icon>
                                                </div>
                                                <div class="folder-info">
                                                    <div class="folder-name" :title="folder.name">{{ folder.name }}</div>
                                                    <div class="folder-meta">
                                                        <span>{{ folder.image_count || 0 }} 张图片</span>
                                                        <span v-if="folder.file_count" class="file-count">共 {{ folder.file_count }} 文件</span>
                                                        <span class="folder-date">{{ formatDate(folder.modified) }}</span>
                                                    </div>
                                                    <!-- 显示是否有更深层目录的提示 -->
                                                    <div v-if="folder.has_subfolders" class="subfolder-indicator">
                                                        <el-icon><Folder /></el-icon> 包含子文件夹
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- 图片列表 -->
                                    <div class="image-grid" v-if="outputs.length > 0">
                                        <h4 class="section-title"><el-icon><Picture /></el-icon> 图片文件</h4>
                                        <div class="image-items">
                                            <div
                                                v-for="output in outputs"
                                                :key="output.name"
                                                class="image-item"
                                            >
                                                <div class="image-preview" @click="viewImage(output)">
                                                    <img :src="getOutputImageUrl(output)" alt="AI 生成图片" loading="lazy" />
                                                    <div class="image-overlay">
                                                        <el-icon><ZoomIn /></el-icon>
                                                    </div>
                                                </div>
                                                <div class="image-info">
                                                    <div class="image-name" :title="output.name">{{ output.name }}</div>
                                                    <div class="image-meta">
                                                        <span>{{ formatFileSize(output.size) }}</span>
                                                        <span class="image-date">{{ formatDate(output.modified) }}</span>
                                                    </div>
                                                </div>
                                                <div class="image-actions">
                                                    <el-button
                                                        type="primary"
                                                        size="small"
                                                        @click="viewImage(output)"
                                                        :icon="View"
                                                    >
                                                        查看
                                                    </el-button>
                                                    <el-button
                                                        type="success"
                                                        size="small"
                                                        @click="downloadImage(output)"
                                                        :icon="Download"
                                                    >
                                                        下载
                                                    </el-button>
                                                </div>
                                            </div>
                                        </div>
                                        <!-- 显示更多按钮 -->
                                        <div v-if="outputs.length < totalFilesCount" class="show-more-container">
                                            <el-button
                                                type="primary"
                                                plain
                                                @click="loadMoreFiles"
                                                :loading="loadingMore"
                                            >
                                                显示更多 (已显示 {{ outputs.length }} / {{ totalFilesCount }} 个文件)
                                            </el-button>
                                        </div>
                                    </div>
                                    
                                    <!-- 空状态 -->
                                    <div v-if="folders.length === 0 && outputs.length === 0" class="empty-outputs">
                                        <el-icon :size="64"><Picture /></el-icon>
                                        <h4>暂无输出文件</h4>
                                        <p>生成的 AI 图片将显示在这里</p>
                                        <el-button 
                                            type="primary" 
                                            @click="activeDrawingTab = 'webui'"
                                        >
                                            前往 WebUI 生成图片
                                        </el-button>
                                    </div>
                                </div>
                            </el-tab-pane>
                        </el-tabs>
                    </div>
                    <!-- 使用说明 -->
                    <div class="usage-guide">
                            <div class="guide-content">
                                <h5>功能特性：</h5>
                                <ul>
                                    <li><strong>文生图（txt2img）：</strong> 通过文本描述生成图像，支持多种采样器、步数、CFG Scale 等参数调整</li>
                                    <li><strong>图生图（img2img）：</strong> 基于现有图像进行修改和重绘，支持图生图、局部重绘、涂鸦重绘等</li>
                                    <li><strong>模型管理：</strong> 支持 Stable Diffusion 1.5、2.1、XL 等多种模型，可在线下载和切换</li>
                                    <li><strong>LoRA/Embeddings：</strong> 支持加载 LoRA 模型和文本嵌入，实现风格定制和细节控制</li>
                                    <li><strong>ControlNet：</strong> 支持姿势控制、边缘检测、深度图、涂鸦等多种控制方式</li>
                                    <li><strong>附加功能：</strong> 支持高清修复（Hires.fix）、面部修复、放大、批量处理等</li>
                                </ul>

                                <h5>快速开始：</h5>
                                <ol>
                                    <li>点击"启动服务"按钮启动 SD-WebUI 服务</li>
                                    <li>等待服务启动完成（状态显示为"运行正常"）</li>
                                    <li>在 WebUI 界面中选择模型、输入提示词、调整参数</li>
                                    <li>点击"生成"按钮创建图像</li>
                                    <li>生成的图像会自动保存到本地，可在"输出"标签页查看</li>
                                </ol>

                                <h5>注意事项：</h5>
                                <ul>
                                    <li>本平台仅集成了生图板块，具体模型训练请参考 lora-scirpt 部分</li>
                                    <li>首次使用需要下载模型文件，请确保网络连接正常</li>
                                    <li>生成高分辨率图像需要较多显存，请根据硬件配置调整参数</li>
                                    <li>建议使用英文提示词，可获得更好的生成效果</li>
                                    <li>可添加负面提示词排除不希望出现的内容</li>
                                    <li>使用 ControlNet 等功能需要额外下载模型文件</li>
                                    <li>推理的权重模型文件放在 sd-webui-forge-aki-v1.0/models 各个模型类型文件夹中</li>
                                    <li>友情链接🔗参考：
                                    <br>
                                        1.<a href="https://www.bilibili.com/video/BV1Pv9xYWEej/">具体训练 + 生成操作</a>
                                    <br>
                                        2.<a href="https://www.bilibili.com/video/BV1rc6nYNEYo/">秋叶整合包介绍</a>
                                    </li>
                                </ul>
                            </div>
                        </div>
                </div>

                <!-- AI 配音 -->
                <div v-else-if="activeTab === 'ai-voice'" class="ai-voice">
                    <!-- AI 配音标签页 -->
                    <el-tabs v-model="activeVoiceTab" class="voice-tabs">
                        <!-- 语音训练 Tab -->
                        <el-tab-pane label="语音训练" name="voice-train">
                            <div class="voice-train-layout">
                                <!-- 左侧服务控制和 WebUI -->
                                <div class="voice-left-panel">
                                    <div class="service-control-card">
                                        <h4><el-icon><Monitor /></el-icon> 训练服务控制</h4>
                                        <el-alert 
                                            :title="trainServiceStatus.title" 
                                            :type="trainServiceStatus.type" 
                                            :closable="false"
                                            :description="trainServiceStatus.description"
                                            show-icon
                                            class="service-status-alert"
                                        >
                                        </el-alert>
                                        <div class="service-actions">
                                            <el-button 
                                                type="primary" 
                                                size="small" 
                                                @click="checkTrainServiceStatus"
                                                :loading="checkingTrainStatus"
                                                :icon="Refresh"
                                            >
                                                检查状态
                                            </el-button>
                                            <el-button 
                                                type="success" 
                                                size="small" 
                                                @click="startTrainService"
                                                :loading="startingTrainService"
                                                :disabled="trainServiceStatus.status === 'running'"
                                                :icon="VideoPlay"
                                            >
                                                启动服务
                                            </el-button>
                                            <el-button 
                                                type="danger" 
                                                size="small" 
                                                @click="stopTrainService"
                                                :loading="stoppingTrainService"
                                                :disabled="trainServiceStatus.status !== 'running'"
                                                :icon="VideoPause"
                                            >
                                                终止服务
                                            </el-button>
                                        </div>
                                    </div>
                                    
                                    <!-- WebUI 框架 -->
                                    <div class="webui-train-container" v-loading="loadingTrainWebUI">
                                        <div v-if="trainServiceStatus.status === 'running'" class="webui-train-frame">
                                            <div class="frame-header">
                                                <span>GPT-SoVITS 训练 WebUI</span>
                                                <div class="frame-actions">
                                                    <el-button 
                                                        type="text" 
                                                        size="small" 
                                                        @click="reloadTrainFrame"
                                                        :icon="Refresh"
                                                    >
                                                        刷新
                                                    </el-button>
                                                    <el-button 
                                                        type="text" 
                                                        size="small" 
                                                        @click="openTrainInNewTab"
                                                        :icon="Link"
                                                    >
                                                        新标签页
                                                    </el-button>
                                                </div>
                                            </div>
                                            <iframe 
                                                ref="trainWebUIFrame"
                                                :src="trainWebUIFrameSrc"
                                                class="webui-train-frame"
                                                @load="onTrainFrameLoad"
                                                @error="onTrainFrameError"
                                            ></iframe>
                                        </div>
                                        <div v-else class="webui-placeholder">
                                            <div class="placeholder-content">
                                                <el-icon class="placeholder-icon"><Microphone /></el-icon>
                                                <h4>训练服务未运行</h4>
                                                <p>请先启动 GPT-SoVITS 训练服务</p>
                                                <el-button 
                                                    type="primary" 
                                                    @click="startTrainService"
                                                    :loading="startingTrainService"
                                                    :icon="VideoPlay"
                                                >
                                                    启动训练服务
                                                </el-button>
                                                <div class="placeholder-tips">
                                                    <p><strong>提示：</strong></p>
                                                    <ul>
                                                        <li>首次启动可能需要几分钟时间加载模型</li>
                                                        <li>训练服务运行在端口 9874</li>
                                                        <li>可以进行语音模型训练、音频切片等操作</li>
                                                    </ul>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- 右侧使用说明 -->
                                <div class="voice-guide-sidebar">
                                    <div class="guide-sidebar-content">
                                        <h4><el-icon><InfoFilled /></el-icon> 语音训练说明</h4>
                                        
                                        <div class="guide-section">
                                            <h5>功能概述：</h5>
                                            <p>GPT-SoVITS 是一个强大的语音合成模型，支持少样本语音克隆和跨语言语音合成。</p>
                                        </div>
                                        
                                        <div class="guide-section">
                                            <h5>训练步骤：</h5>
                                            <ol>
                                                <li>点击"启动服务"按钮启动训练 WebUI</li>
                                                <li>在 WebUI 界面中选择"语音训练"功能</li>
                                                <li>上传参考音频文件（WAV 格式，10-60 秒）</li>
                                                <li>填写音频内容的文本转录</li>
                                                <li>点击"开始训练"按钮进行模型训练</li>
                                                <li>训练完成后可在模型列表中看到新模型</li>
                                            </ol>
                                        </div>
                                        
                                        <div class="guide-section">
                                            <h5>音频要求：</h5>
                                            <ul>
                                                <li>格式：WAV 或 FLAC</li>
                                                <li>采样率：44.1kHz 或 48kHz</li>
                                                <li>位深度：16bit 或 24bit</li>
                                                <li>时长：建议 10-60 秒</li>
                                                <li>内容：清晰的语音，无背景音乐</li>
                                            </ul>
                                        </div>
                                        
                                        <div class="guide-section">
                                            <h5>注意事项：</h5>
                                            <ul>
                                                <li>训练需要 GPU 支持，显存建议 8GB 以上</li>
                                                <li>训练时间取决于音频长度和硬件配置</li>
                                                <li>参考音频质量直接影响合成效果</li>
                                                <li>支持中文、英文、日语等多种语言</li>
                                            </ul>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </el-tab-pane>
                        
                        <!-- 语音生成 Tab -->
                        <el-tab-pane label="语音生成" name="voice-generate">
                            <div class="voice-generate-layout">
                                <!-- 左侧服务控制和 WebUI -->
                                <div class="voice-left-panel">
                                    <div class="service-control-card">
                                        <h4><el-icon><Monitor /></el-icon> 推理服务控制</h4>
                                        <el-alert 
                                            :title="inferenceServiceStatus.title" 
                                            :type="inferenceServiceStatus.type" 
                                            :closable="false"
                                            :description="inferenceServiceStatus.description"
                                            show-icon
                                            class="service-status-alert"
                                        >
                                        </el-alert>
                                        <div class="service-actions">
                                            <el-button 
                                                type="primary" 
                                                size="small" 
                                                @click="checkInferenceServiceStatus"
                                                :loading="checkingInferenceStatus"
                                                :icon="Refresh"
                                            >
                                                检查状态
                                            </el-button>
                                            <el-button 
                                                type="success" 
                                                size="small" 
                                                @click="startInferenceService"
                                                :loading="startingInferenceService"
                                                :disabled="inferenceServiceStatus.status === 'running'"
                                                :icon="VideoPlay"
                                            >
                                                启动服务
                                            </el-button>
                                            <el-button 
                                                type="danger" 
                                                size="small" 
                                                @click="stopInferenceService"
                                                :loading="stoppingInferenceService"
                                                :disabled="inferenceServiceStatus.status !== 'running'"
                                                :icon="VideoPause"
                                            >
                                                终止服务
                                            </el-button>
                                        </div>
                                    </div>
                                    
                                    <!-- WebUI 框架 -->
                                    <div class="webui-inference-container" v-loading="loadingInferenceWebUI">
                                        <div v-if="inferenceServiceStatus.status === 'running'" class="webui-inference-frame">
                                            <div class="frame-header">
                                                <span>GPT-SoVITS 推理 WebUI</span>
                                                <div class="frame-actions">
                                                    <el-button 
                                                        type="text" 
                                                        size="small" 
                                                        @click="reloadInferenceFrame"
                                                        :icon="Refresh"
                                                    >
                                                        刷新
                                                    </el-button>
                                                    <el-button 
                                                        type="text" 
                                                        size="small" 
                                                        @click="openInferenceInNewTab"
                                                        :icon="Link"
                                                    >
                                                        新标签页
                                                    </el-button>
                                                </div>
                                            </div>
                                            <iframe 
                                                ref="inferenceWebUIFrame"
                                                :src="inferenceWebUIFrameSrc"
                                                class="webui-inference-frame"
                                                @load="onInferenceFrameLoad"
                                                @error="onInferenceFrameError"
                                            ></iframe>
                                        </div>
                                        <div v-else class="webui-placeholder">
                                            <div class="placeholder-content">
                                                <el-icon class="placeholder-icon"><Headset /></el-icon>
                                                <h4>推理服务未运行</h4>
                                                <p>请先启动 GPT-SoVITS 推理服务</p>
                                                <el-button 
                                                    type="primary" 
                                                    @click="startInferenceService"
                                                    :loading="startingInferenceService"
                                                    :icon="VideoPlay"
                                                >
                                                    启动推理服务
                                                </el-button>
                                                <div class="placeholder-tips">
                                                    <p><strong>提示：</strong></p>
                                                    <ul>
                                                        <li>首次启动可能需要几分钟时间加载模型</li>
                                                        <li>推理服务运行在端口 9872</li>
                                                        <li>可以使用训练好的模型进行语音合成</li>
                                                    </ul>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- 右侧使用说明 -->
                                <div class="voice-guide-sidebar">
                                    <div class="guide-sidebar-content">
                                        <h4><el-icon><InfoFilled /></el-icon> 语音生成说明</h4>
                                        
                                        <div class="guide-section">
                                            <h5>功能概述：</h5>
                                            <p>使用训练好的 GPT-SoVITS 模型进行语音合成，支持文本转语音和跨语言合成。</p>
                                        </div>
                                        
                                        <div class="guide-section">
                                            <h5>生成步骤：</h5>
                                            <ol>
                                                <li>点击"启动服务"按钮启动推理 WebUI</li>
                                                <li>在 WebUI 界面中选择已训练的语音模型</li>
                                                <li>输入需要合成的文本内容</li>
                                                <li>选择目标语言（中/英/日）</li>
                                                <li>调整语速、音调等参数</li>
                                                <li>点击"生成"按钮合成语音</li>
                                                <li>试听满意后可下载音频文件</li>
                                            </ol>
                                        </div>
                                        
                                        <div class="guide-section">
                                            <h5>参数说明：</h5>
                                            <ul>
                                                <li><strong>文本内容：</strong> 需要合成的文字内容</li>
                                                <li><strong>参考音频：</strong> 用于音色参考的音频片段</li>
                                                <li><strong>语速：</strong> 控制语音播放速度</li>
                                                <li><strong>音调：</strong> 控制语音音调高低</li>
                                                <li><strong>情感：</strong> 选择语音情感表达</li>
                                            </ul>
                                        </div>
                                        
                                        <div class="guide-section">
                                            <h5>注意事项：</h5>
                                            <ul>
                                                <li>需要先完成语音训练才能使用</li>
                                                <li>推理过程需要 GPU 或 CPU 支持</li>
                                                <li>长文本合成可能需要较长时间</li>
                                                <li>支持批量生成多个音频文件</li>
                                            </ul>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </el-tab-pane>
                        
                        <!-- 生成语音展示 Tab -->
                        <el-tab-pane label="生成语音展示" name="voice-display">
                            <div class="audio-files-container">
                                <div class="audio-files-header">
                                    <h4><el-icon><FolderOpened /></el-icon> 生成的音频文件</h4>
                                    <div class="header-actions">
                                        <el-button
                                            v-if="currentAudioFolderPath"
                                            type="text"
                                            size="small"
                                            @click="goToParentAudioFolder"
                                            :disabled="!currentAudioFolderPath"
                                            :icon="ArrowUp"
                                        >
                                            上一级
                                        </el-button>
                                        <el-button
                                            type="primary"
                                            size="small"
                                            @click="loadAudioFiles(currentAudioFolderPath)"
                                            :loading="loadingAudioFiles"
                                            :icon="Refresh"
                                        >
                                            刷新
                                        </el-button>
                                    </div>
                                </div>

                                <!-- 面包屑导航 -->
                                <div class="audio-breadcrumb" v-if="audioFolderHistory.length > 0 || currentAudioFolderPath">
                                    <el-breadcrumb separator="/">
                                        <el-breadcrumb-item>
                                            <a href="#" @click.prevent="loadAudioFiles('')">
                                                <el-icon><Folder /></el-icon>
                                                根目录
                                            </a>
                                        </el-breadcrumb-item>
                                        <el-breadcrumb-item
                                            v-for="(item, index) in audioFolderHistory"
                                            :key="index"
                                        >
                                            <a href="#" @click.prevent="navigateToAudioBreadcrumb(index)">
                                                {{ item.name }}
                                            </a>
                                        </el-breadcrumb-item>
                                    </el-breadcrumb>
                                </div>

                                <!-- 文件夹列表 -->
                                <div class="audio-folders-section" v-if="audioFolders.length > 0">
                                    <h5 class="section-title"><el-icon><Folder /></el-icon> 文件夹</h5>
                                    <div class="folder-grid">
                                        <div
                                            v-for="folder in audioFolders"
                                            :key="folder.name"
                                            class="folder-item"
                                            @click="openAudioFolder(folder)"
                                        >
                                            <div class="folder-icon">
                                                <el-icon :size="40"><Folder /></el-icon>
                                            </div>
                                            <div class="folder-info">
                                                <div class="folder-name" :title="folder.name">{{ folder.name }}</div>
                                                <div class="folder-date">{{ formatDate(folder.modified) }}</div>
                                            </div>
                                        </div>
                                    </div>
                                </div>

                                <!-- 音频文件列表 -->
                                <div class="audio-files-section" v-if="audioFiles.length > 0">
                                    <h5 class="section-title"><el-icon><Headset /></el-icon> 音频文件</h5>
                                    <div class="audio-file-list">
                                        <div
                                            v-for="(file, index) in audioFiles"
                                            :key="index"
                                            class="audio-file-item"
                                        >
                                            <div class="file-info">
                                                <el-icon class="file-icon"><Headset /></el-icon>
                                                <div class="file-details">
                                                    <div class="file-name" :title="file.name">{{ file.name }}</div>
                                                    <div class="file-meta">
                                                        <span>{{ formatFileSize(file.size) }}</span>
                                                        <span>{{ formatDate(file.modified) }}</span>
                                                    </div>
                                                </div>
                                            </div>
                                            <div class="file-actions">
                                                <audio :key="'audio-' + index" controls class="audio-player">
                                                    <source :src="getAudioFileUrl(file)" type="audio/mpeg">
                                                    您的浏览器不支持音频播放
                                                </audio>
                                                <el-button
                                                    type="success"
                                                    size="small"
                                                    @click="downloadAudioFile(file)"
                                                    :icon="Download"
                                                >
                                                    下载
                                                </el-button>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- 空状态 -->
                                <div v-if="audioFolders.length === 0 && audioFiles.length === 0" class="empty-audio">
                                    <el-icon :size="64"><Headset /></el-icon>
                                    <h4>暂无音频文件</h4>
                                    <p>使用 GPT-SoVITS 生成的音频将显示在这里</p>
                                    <el-button 
                                        type="primary" 
                                        @click="activeVoiceTab = 'voice-generate'"
                                    >
                                        前往语音生成
                                    </el-button>
                                </div>
                            </div>
                        </el-tab-pane>
                    </el-tabs>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { ref, onMounted, nextTick, computed, watch } from 'vue'
import {
    Document,
    Picture,
    Microphone,
    User,
    Upload,
    MagicStick,
    Headset,
    UploadFilled,
    DocumentCopy,
    CopyDocument,
    ArrowRight,
    ArrowLeft,
    Refresh,
    Plus,
    ChatDotRound,
    Delete,
    Lightning,
    VideoPlay,
    VideoPause,
    Link,
    FullScreen,
    Folder,
    ZoomIn,
    View,
    Download,
    InfoFilled,
    ArrowUp
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useAIToolboxStore } from '../store/index.js'
import { useAuthStore } from '../store/index.js'
import { useUserStore } from '../store/index.js'
import { marked } from 'marked'

// 获取 store 实例
const aiToolboxStore = useAIToolboxStore()
const authStore = useAuthStore()
const userStore = useUserStore()

// 激活的标签页
const activeTab = ref('script-expert')
const activeDrawingTab = ref('webui')

// 剧本专家相关
const chatMessagesRef = ref(null)
const userInput = ref('')
const sending = ref(false)
const generatingOutline = ref(false)
const chatMessages = ref([
    {
        role: 'assistant',
        type: 'text',
        content: '你好！我是剧本创作助手。我可以帮你生成完整的剧本大纲，包括标题、题材类型、故事背景、初始场景、结束场景、重要故事节点和发展过程等。请告诉我你的创作需求吧！',
        time: '刚刚'
    }
])

// 对话历史相关
const isHistoryCollapsed = ref(false)
const scriptChats = ref([])
const loadingChats = ref(false)
const currentChatId = ref(null)
const currentChatTitle = ref('剧本创作助手')

// AI 绘图相关
const modelFiles = ref([])
const drawingForm = ref({
    prompt: '',
    negative_prompt: '',
    model: 'base',
    size: '512x512',
    count: 1
})

// 输出文件相关
const outputs = ref([])
const folders = ref([])
const loadingOutputs = ref(false)
const currentFolderPath = ref('')  // 当前文件夹路径（用于多级目录）
const folderHistory = ref([])  // 文件夹历史记录（用于返回上一级）
const totalFilesCount = ref(0)  // 文件总数（用于分页）
const displayedFilesCount = ref(100)  // 当前显示的文件数量
const loadingMore = ref(false)  // 是否正在加载更多

// 建议提示
const suggestions = ref([
    '帮我创作一个悬疑推理剧本',
    '我需要一个校园青春爱情故事',
    '创作一个历史题材的宫廷剧',
    '帮我设计一个科幻冒险故事',
    '创作一个现代都市职场剧',
    '帮我构思一个奇幻魔法世界',
    '创作一个战争题材的历史剧',
    '帮我设计一个犯罪心理剧'
])

// AI 配音相关
const voiceFiles = ref([])
const voiceForm = ref({
    text: '',
    voice: 'soft_female',
    emotion: 'neutral',
    speed: 1.0,
    pitch: 1.0
})

// 语音训练相关
const activeVoiceTab = ref('voice-train')
const trainServiceStatus = ref({
    status: 'unknown',
    title: '正在检查 GPT-SoVITS 训练服务状态...',
    type: 'info',
    description: '正在连接到 GPT-SoVITS 训练服务...'
})
const inferenceServiceStatus = ref({
    status: 'unknown',
    title: '正在检查 GPT-SoVITS 推理服务状态...',
    type: 'info',
    description: '正在连接到 GPT-SoVITS 推理服务...'
})

const checkingTrainStatus = ref(false)
const checkingInferenceStatus = ref(false)
const startingTrainService = ref(false)
const stoppingTrainService = ref(false)
const startingInferenceService = ref(false)
const stoppingInferenceService = ref(false)
const loadingTrainWebUI = ref(false)
const loadingInferenceWebUI = ref(false)
const trainWebUIFrame = ref(null)
const inferenceWebUIFrame = ref(null)

// 音频文件相关
const audioFiles = ref([])
const audioFolders = ref([])
const loadingAudioFiles = ref(false)
const currentAudioFolderPath = ref('')  // 当前音频文件夹路径
const audioFolderHistory = ref([])  // 音频文件夹历史记录

const trainWebUIFrameSrc = computed(() => {
    const baseUrl = window.location.origin
    return `${baseUrl}/api/gpt-sovits/train-proxy/`
})

const inferenceWebUIFrameSrc = computed(() => {
    const baseUrl = window.location.origin
    return `${baseUrl}/api/gpt-sovits/inference-proxy/`
})

// ========== GPT-SoVITS 训练服务相关 ==========
const checkTrainServiceStatus = async () => {
    checkingTrainStatus.value = true
    try {
        const response = await fetch('/api/gpt-sovits/train-status')
        const result = await response.json()
        
        if (result.success) {
            if (result.status === 'running') {
                trainServiceStatus.value = {
                    status: 'running',
                    title: 'GPT-SoVITS 训练服务运行正常',
                    type: 'success',
                    description: '服务已启动，可以正常使用语音训练功能'
                }
            } else if (result.status === 'stopped') {
                trainServiceStatus.value = {
                    status: 'stopped',
                    title: 'GPT-SoVITS 训练服务未运行',
                    type: 'warning',
                    description: '服务未启动，请点击"启动服务"按钮启动训练服务'
                }
            } else {
                trainServiceStatus.value = {
                    status: 'error',
                    title: 'GPT-SoVITS 训练服务状态异常',
                    type: 'error',
                    description: result.message || '服务状态异常，请检查服务配置'
                }
            }
        } else {
            trainServiceStatus.value = {
                status: 'error',
                title: '检查服务状态失败',
                type: 'error',
                description: result.message || '无法连接到 GPT-SoVITS 训练服务'
            }
        }
    } catch (error) {
        console.error('检查训练服务状态失败:', error)
        trainServiceStatus.value = {
            status: 'error',
            title: '检查服务状态失败',
            type: 'error',
            description: '网络连接错误，请检查后端服务是否正常运行'
        }
    } finally {
        checkingTrainStatus.value = false
    }
}

const startTrainService = async () => {
    startingTrainService.value = true
    loadingTrainWebUI.value = true
    
    try {
        const response = await fetch('/api/gpt-sovits/start-train', {
            method: 'POST'
        })
        const result = await response.json()
        
        if (result.success) {
            ElMessage.success(result.message || 'GPT-SoVITS 训练服务启动中，请稍候...')
            
            setTimeout(() => {
                checkTrainServiceStatus()
                const checkInterval = setInterval(() => {
                    checkTrainServiceStatus()
                    if (trainServiceStatus.value.status === 'running') {
                        clearInterval(checkInterval)
                        loadingTrainWebUI.value = false
                        ElMessage.success('GPT-SoVITS 训练服务已启动，界面加载中...')
                    }
                }, 5000)
            }, 10000)
        } else {
            ElMessage.error(result.error || '启动 GPT-SoVITS 训练服务失败')
            loadingTrainWebUI.value = false
        }
    } catch (error) {
        console.error('启动训练服务失败:', error)
        ElMessage.error('启动服务失败，请检查网络连接')
        loadingTrainWebUI.value = false
    } finally {
        startingTrainService.value = false
    }
}

const stopTrainService = async () => {
    if (!confirm('确定要终止 GPT-SoVITS 训练服务吗？这将关闭正在运行的服务。')) {
        return
    }
    
    stoppingTrainService.value = true
    
    try {
        const response = await fetch('/api/gpt-sovits/stop-train', {
            method: 'POST'
        })
        const result = await response.json()
        
        if (result.success) {
            ElMessage.success(result.message || 'GPT-SoVITS 训练服务已停止')
            trainServiceStatus.value = {
                status: 'stopped',
                title: 'GPT-SoVITS 训练服务已停止',
                type: 'info',
                description: '服务已终止，需要时请重新启动'
            }
        } else {
            ElMessage.error(result.error || '终止 GPT-SoVITS 训练服务失败')
        }
    } catch (error) {
        console.error('终止训练服务失败:', error)
        ElMessage.error('终止服务失败，请检查网络连接')
    } finally {
        stoppingTrainService.value = false
    }
}

const reloadTrainFrame = () => {
    if (trainWebUIFrame.value) {
        trainWebUIFrame.value.contentWindow.location.reload()
        ElMessage.success('界面已刷新')
    }
}

const openTrainInNewTab = () => {
    if (trainServiceStatus.value.status !== 'running') {
        ElMessage.warning('GPT-SoVITS 训练服务未运行，请先启动服务')
        return
    }
    window.open(trainWebUIFrameSrc.value, '_blank')
}

const onTrainFrameLoad = () => {
    loadingTrainWebUI.value = false
    console.log('GPT-SoVITS 训练界面加载完成')
}

const onTrainFrameError = () => {
    loadingTrainWebUI.value = false
    ElMessage.error('GPT-SoVITS 训练界面加载失败，请检查服务状态')
}

// ========== GPT-SoVITS 推理服务相关 ==========
const checkInferenceServiceStatus = async () => {
    checkingInferenceStatus.value = true
    try {
        const response = await fetch('/api/gpt-sovits/inference-status')
        const result = await response.json()
        
        if (result.success) {
            if (result.status === 'running') {
                inferenceServiceStatus.value = {
                    status: 'running',
                    title: 'GPT-SoVITS 推理服务运行正常',
                    type: 'success',
                    description: '服务已启动，可以正常使用语音生成功能'
                }
            } else if (result.status === 'stopped') {
                inferenceServiceStatus.value = {
                    status: 'stopped',
                    title: 'GPT-SoVITS 推理服务未运行',
                    type: 'warning',
                    description: '服务未启动，请点击"启动服务"按钮启动推理服务'
                }
            } else {
                inferenceServiceStatus.value = {
                    status: 'error',
                    title: 'GPT-SoVITS 推理服务状态异常',
                    type: 'error',
                    description: result.message || '服务状态异常，请检查服务配置'
                }
            }
        } else {
            inferenceServiceStatus.value = {
                status: 'error',
                title: '检查服务状态失败',
                type: 'error',
                description: result.message || '无法连接到 GPT-SoVITS 推理服务'
            }
        }
    } catch (error) {
        console.error('检查推理服务状态失败:', error)
        inferenceServiceStatus.value = {
            status: 'error',
            title: '检查服务状态失败',
            type: 'error',
            description: '网络连接错误，请检查后端服务是否正常运行'
        }
    } finally {
        checkingInferenceStatus.value = false
    }
}

const startInferenceService = async () => {
    startingInferenceService.value = true
    loadingInferenceWebUI.value = true
    
    try {
        const response = await fetch('/api/gpt-sovits/start-inference', {
            method: 'POST'
        })
        const result = await response.json()
        
        if (result.success) {
            ElMessage.success(result.message || 'GPT-SoVITS 推理服务启动中，请稍候...')
            
            setTimeout(() => {
                checkInferenceServiceStatus()
                const checkInterval = setInterval(() => {
                    checkInferenceServiceStatus()
                    if (inferenceServiceStatus.value.status === 'running') {
                        clearInterval(checkInterval)
                        loadingInferenceWebUI.value = false
                        ElMessage.success('GPT-SoVITS 推理服务已启动，界面加载中...')
                    }
                }, 5000)
            }, 10000)
        } else {
            ElMessage.error(result.error || '启动 GPT-SoVITS 推理服务失败')
            loadingInferenceWebUI.value = false
        }
    } catch (error) {
        console.error('启动推理服务失败:', error)
        ElMessage.error('启动服务失败，请检查网络连接')
        loadingInferenceWebUI.value = false
    } finally {
        startingInferenceService.value = false
    }
}

const stopInferenceService = async () => {
    if (!confirm('确定要终止 GPT-SoVITS 推理服务吗？这将关闭正在运行的服务。')) {
        return
    }
    
    stoppingInferenceService.value = true
    
    try {
        const response = await fetch('/api/gpt-sovits/stop-inference', {
            method: 'POST'
        })
        const result = await response.json()
        
        if (result.success) {
            ElMessage.success(result.message || 'GPT-SoVITS 推理服务已停止')
            inferenceServiceStatus.value = {
                status: 'stopped',
                title: 'GPT-SoVITS 推理服务已停止',
                type: 'info',
                description: '服务已终止，需要时请重新启动'
            }
        } else {
            ElMessage.error(result.error || '终止 GPT-SoVITS 推理服务失败')
        }
    } catch (error) {
        console.error('终止推理服务失败:', error)
        ElMessage.error('终止服务失败，请检查网络连接')
    } finally {
        stoppingInferenceService.value = false
    }
}

const reloadInferenceFrame = () => {
    if (inferenceWebUIFrame.value) {
        inferenceWebUIFrame.value.contentWindow.location.reload()
        ElMessage.success('界面已刷新')
    }
}

const openInferenceInNewTab = () => {
    if (inferenceServiceStatus.value.status !== 'running') {
        ElMessage.warning('GPT-SoVITS 推理服务未运行，请先启动服务')
        return
    }
    window.open(inferenceWebUIFrameSrc.value, '_blank')
}

const onInferenceFrameLoad = () => {
    loadingInferenceWebUI.value = false
    console.log('GPT-SoVITS 推理界面加载完成')
}

const onInferenceFrameError = () => {
    loadingInferenceWebUI.value = false
    ElMessage.error('GPT-SoVITS 推理界面加载失败，请检查服务状态')
}

// ========== 音频文件管理相关 ==========
const loadAudioFiles = async (folderPath = '') => {
    loadingAudioFiles.value = true
    currentAudioFolderPath.value = folderPath

    try {
        const url = folderPath
            ? `/api/gpt-sovits/audio-files?folder=${encodeURIComponent(folderPath)}`
            : '/api/gpt-sovits/audio-files'

        const response = await fetch(url)
        const result = await response.json()

        if (result.success) {
            audioFolders.value = result.folders || []
            audioFiles.value = result.files || []
            // 更新面包屑导航
            audioFolderHistory.value = result.breadcrumbs || []
        } else {
            ElMessage.error(result.error || '加载音频文件失败')
            audioFolders.value = []
            audioFiles.value = []
            audioFolderHistory.value = []
        }
    } catch (error) {
        console.error('加载音频文件失败:', error)
        ElMessage.error('加载音频文件失败')
        audioFolders.value = []
        audioFiles.value = []
        audioFolderHistory.value = []
    } finally {
        loadingAudioFiles.value = false
    }
}

// 返回上一级音频文件夹
const goToParentAudioFolder = () => {
    if (!currentAudioFolderPath.value) {
        return
    }
    const pathParts = currentAudioFolderPath.value.split(/[\\/]/)
    pathParts.pop()
    const parentPath = pathParts.join('/')
    loadAudioFiles(parentPath || '')
}

// 跳转到指定面包屑路径
const navigateToAudioBreadcrumb = (index) => {
    const targetBreadcrumb = audioFolderHistory.value[index]
    if (targetBreadcrumb && targetBreadcrumb.path) {
        loadAudioFiles(targetBreadcrumb.path)
    }
}

const openAudioFolder = (folder) => {
    // 直接使用文件夹的相对路径
    let targetPath = ''
    if (typeof folder === 'object') {
        targetPath = folder.relative_path || folder.name
    } else {
        targetPath = folder
    }
    if (targetPath) {
        loadAudioFiles(targetPath)
    }
}

const getAudioFileUrl = (file) => {
    if (file.full_url) {
        return file.full_url
    }
    const basePath = file.relative_path || `${file.name}`
    return `/api/gpt-sovits/audio-files/${basePath}`
}

const downloadAudioFile = async (file) => {
    try {
        const url = getAudioFileUrl(file)
        const response = await fetch(url)
        const blob = await response.blob()
        const blobUrl = window.URL.createObjectURL(blob)
        
        const link = document.createElement('a')
        link.href = blobUrl
        link.download = file.name
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(blobUrl)
        
        ElMessage.success('下载已开始')
    } catch (error) {
        console.error('下载失败:', error)
        ElMessage.error('下载失败')
    }
}

// 监听配音标签页变化
watch(activeVoiceTab, (newTab) => {
    if (newTab === 'voice-train') {
        checkTrainServiceStatus()
    } else if (newTab === 'voice-generate') {
        checkInferenceServiceStatus()
    } else if (newTab === 'voice-display') {
        loadAudioFiles()
    }
})

// 发送消息
const sendMessage = async () => {
    if (!userInput.value.trim()) {
        ElMessage.warning('请输入消息内容')
        return
    }

    const userMessage = {
        role: 'user',
        type: 'text',
        content: userInput.value,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }

    chatMessages.value.push(userMessage)
    const currentInput = userInput.value
    userInput.value = ''
    
    sending.value = true
    
    const generatingMessage = {
        role: 'assistant',
        type: 'text',
        content: '正在思考中...',
        time: '正在生成',
        isGenerating: true
    }
    
    chatMessages.value.push(generatingMessage)
    
    nextTick(() => {
        scrollToBottom()
    })

    try {
        const result = await aiToolboxStore.scriptExpertChat(currentInput)
        
        chatMessages.value = chatMessages.value.filter(msg => !msg.isGenerating)
        
        if (result.success) {
            const aiResponse = {
                role: 'assistant',
                type: 'text',
                content: result.data.message || result.data.response || `我已经收到你的创作需求："${currentInput}"。这是一个很有创意的想法！让我为你分析一下故事结构和创作要点...`,
                time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            }
            chatMessages.value.push(aiResponse)
        } else {
            ElMessage.error(result.error || '发送失败')
        }
        
    } catch (error) {
        console.error('发送消息失败:', error)
        chatMessages.value = chatMessages.value.filter(msg => !msg.isGenerating)
        ElMessage.error('发送失败，请检查网络连接')
    } finally {
        sending.value = false
        nextTick(() => {
            scrollToBottom()
        })
    }
}

// 生成剧本大纲
const generateScriptOutline = async () => {
    const hasUserMessages = chatMessages.value.some(msg => msg.role === 'user')
    const hasInputContent = userInput.value.trim().length > 0
    
    if (!hasUserMessages && !hasInputContent) {
        ElMessage.warning('请先描述你的剧本创作需求')
        return
    }

    generatingOutline.value = true

    try {
        let conversationHistory = chatMessages.value.map(msg => ({
            role: msg.role,
            content: msg.content,
            type: msg.type
        }))
        
        if (hasInputContent && !hasUserMessages) {
            const userMessage = {
                role: 'user',
                type: 'text',
                content: userInput.value.trim(),
                time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            }
            
            conversationHistory.push(userMessage)
            userInput.value = ''
        }
        
        const generatingMessage = {
            role: 'assistant',
            type: 'text',
            content: '正在生成剧本大纲，请稍候...',
            time: '正在生成',
            isGenerating: true
        }
        
        chatMessages.value.push(generatingMessage)
        nextTick(() => {
            scrollToBottom()
        })
        
        const result = await aiToolboxStore.generateScriptOutline(conversationHistory, userInput.value.trim())
        if (result.success) {
            chatMessages.value = chatMessages.value.filter(msg => !msg.isGenerating)
            
            const outlineData = result.data.outline || result.data
            
            const scriptOutline = {
                role: 'assistant',
                type: 'script_outline',
                content: {
                    title: outlineData.title || '未命名剧本',
                    genre: outlineData.genre || '未知题材',
                    background: outlineData.background || '未指定背景',
                    initial_scene: outlineData.initial_scene || '未指定初始场景',
                    final_scene: outlineData.final_scene || '未指定结束场景',
                    suggested_acts: outlineData.suggested_acts || '三幕',
                    key_nodes: outlineData.story_nodes || outlineData.key_nodes || ['故事开始', '冲突发展', '高潮', '结局']
                },
                time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            }
            
            chatMessages.value.push(scriptOutline)
            ElMessage.success('剧本大纲生成成功！')
        } else {
            chatMessages.value = chatMessages.value.filter(msg => !msg.isGenerating)
            ElMessage.error(result.error || '生成剧本大纲失败')
        }
        
    } catch (error) {
        console.error('生成剧本大纲失败:', error)
        chatMessages.value = chatMessages.value.filter(msg => !msg.isGenerating)
        ElMessage.error('生成剧本大纲失败，请稍后重试')
    } finally {
        generatingOutline.value = false
        nextTick(() => {
            scrollToBottom()
        })
    }
}

// 清空对话
const clearChat = () => {
    chatMessages.value = [{
        role: 'assistant',
        type: 'text',
        content: '你好！我是剧本创作助手。我可以帮你生成完整的剧本大纲，包括标题、题材类型、故事背景、初始场景、结束场景、重要故事节点和发展过程等。请告诉我你的创作需求吧！',
        time: '刚刚'
    }]
    ElMessage.success('对话已清空')
}

// 处理模型上传
const handleModelUpload = (file, fileList) => {
    modelFiles.value = fileList
    ElMessage.success(`已选择 ${fileList.length} 个模型文件`)
}

// 处理音色上传
const handleVoiceUpload = (file, fileList) => {
    voiceFiles.value = fileList
    ElMessage.success(`已选择 ${fileList.length} 个音色文件`)
}

// 编译 markdown
const compileMarkdown = (text) => {
    if (!text) return ''
    try {
        marked.setOptions({
            breaks: true,
            gfm: true,
            headerIds: false,
            mangle: false
        })
        
        return marked.parse(text)
    } catch (error) {
        console.error('Markdown 编译失败:', error)
        return text
    }
}

// 复制消息文本
const copyMessageText = (content) => {
    try {
        let textToCopy = ''
        if (typeof content === 'string') {
            textToCopy = content
        } else if (content && typeof content === 'object') {
            if (content.title) {
                textToCopy = `
剧本标题：${content.title}
题材类型：${content.genre}
故事背景：${content.background}
初始场景：${content.initial_scene}
结束场景：${content.final_scene}
建议幕数：${content.suggested_acts}
重要节点：
${content.key_nodes.map((node, idx) => `  ${idx + 1}. ${node}`).join('\n')}
                `.trim()
            } else {
                textToCopy = JSON.stringify(content, null, 2)
            }
        }
        
        navigator.clipboard.writeText(textToCopy).then(() => {
            ElMessage.success('已复制到剪贴板')
        }).catch(err => {
            const textarea = document.createElement('textarea')
            textarea.value = textToCopy
            document.body.appendChild(textarea)
            textarea.select()
            document.execCommand('copy')
            document.body.removeChild(textarea)
            ElMessage.success('已复制到剪贴板')
        })
    } catch (error) {
        console.error('复制失败:', error)
        ElMessage.error('复制失败')
    }
}

// 复制剧本大纲
const copyScriptOutline = (outline) => {
    try {
        const outlineText = `
剧本标题：${outline.title}
题材类型：${outline.genre}
故事背景：${outline.background}
初始场景：${outline.initial_scene}
结束场景：${outline.final_scene}
建议幕数：${outline.suggested_acts}
重要节点：
${outline.key_nodes.map((node, idx) => `  ${idx + 1}. ${node}`).join('\n')}
        `.trim()
        
        navigator.clipboard.writeText(outlineText).then(() => {
            ElMessage.success('剧本大纲已复制到剪贴板')
        }).catch(err => {
            const textarea = document.createElement('textarea')
            textarea.value = outlineText
            document.body.appendChild(textarea)
            textarea.select()
            document.execCommand('copy')
            document.body.removeChild(textarea)
            ElMessage.success('剧本大纲已复制到剪贴板')
        })
    } catch (error) {
        console.error('复制失败:', error)
        ElMessage.error('复制失败，请手动复制')
    }
}

// 对话历史相关函数
const toggleHistoryCollapse = () => {
    isHistoryCollapsed.value = !isHistoryCollapsed.value
}

const loadScriptChats = async () => {
    loadingChats.value = true
    try {
        const result = await aiToolboxStore.getScriptChats()
        if (result.success) {
            scriptChats.value = result.data.chats || []
        } else {
            ElMessage.error(result.error || '加载对话历史失败')
        }
    } catch (error) {
        console.error('加载对话历史失败:', error)
        ElMessage.error('加载对话历史失败')
    } finally {
        loadingChats.value = false
    }
}

const createNewChat = () => {
    currentChatId.value = null
    currentChatTitle.value = '剧本创作助手'
    chatMessages.value = [{
        role: 'assistant',
        type: 'text',
        content: '你好！我是剧本创作助手。我可以帮你生成完整的剧本大纲，包括标题、题材类型、故事背景、初始场景、结束场景、重要故事节点和发展过程等。请告诉我你的创作需求吧！',
        time: '刚刚'
    }]
    ElMessage.success('已创建新对话')
}

const loadChat = async (chatId) => {
    try {
        const result = await aiToolboxStore.getScriptChat(chatId)
        
        if (result.success) {
            const chat = aiToolboxStore.currentScriptChat
            const messages = aiToolboxStore.currentScriptChatMessages || []
            
            currentChatId.value = chat.id
            currentChatTitle.value = chat.title || '剧本创作助手'
            
            chatMessages.value = messages.map(msg => {
                let content = msg.content || msg.text || ''
                let type = msg.message_type || msg.type || 'text'
                let role = msg.role || 'assistant'
                
                if (type === 'script_outline' && msg.outline_data) {
                    try {
                        content = typeof msg.outline_data === 'string' ? JSON.parse(msg.outline_data) : msg.outline_data
                    } catch (e) {
                        content = { title: '剧本大纲', genre: '未知', background: '未指定' }
                    }
                }
                
                let time = '刚刚'
                if (msg.created_at) {
                    try {
                        time = new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                    } catch (e) {
                        console.error('解析时间失败:', e)
                    }
                }
                
                return {
                    role: role,
                    type: type,
                    content: content,
                    time: time
                }
            })
            
            if (chatMessages.value.length === 0) {
                chatMessages.value = [{
                    role: 'assistant',
                    type: 'text',
                    content: '你好！我是剧本创作助手。我可以帮你生成完整的剧本大纲，包括标题、题材类型、故事背景、初始场景、结束场景、重要故事节点和发展过程等。请告诉我你的创作需求吧！',
                    time: '刚刚'
                }]
            }
            
            nextTick(() => {
                scrollToBottom()
            })
            ElMessage.success('对话加载成功')
        } else {
            ElMessage.error(result.error || '加载对话失败')
        }
    } catch (error) {
        console.error('加载对话失败:', error)
        ElMessage.error('加载对话失败')
    }
}

const deleteChat = async (chatId) => {
    try {
        const result = await aiToolboxStore.deleteScriptChat(chatId)
        if (result.success) {
            ElMessage.success('对话已删除')
            if (currentChatId.value === chatId) {
                createNewChat()
            }
            loadScriptChats()
        } else {
            ElMessage.error(result.error || '删除对话失败')
        }
    } catch (error) {
        console.error('删除对话失败:', error)
        ElMessage.error('删除对话失败')
    }
}

const formatTime = (timestamp) => {
    if (!timestamp) return '刚刚'
    const date = new Date(timestamp)
    const now = new Date()
    
    if (date.toDateString() === now.toDateString()) {
        return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
    
    const yesterday = new Date(now)
    yesterday.setDate(yesterday.getDate() - 1)
    if (date.toDateString() === yesterday.toDateString()) {
        return '昨天'
    }
    
    if (date.getFullYear() === now.getFullYear()) {
        return `${date.getMonth() + 1}月${date.getDate()}日`
    }
    
    return `${date.getFullYear()}-${date.getMonth() + 1}-${date.getDate()}`
}

const formatDate = (timestamp) => {
    if (!timestamp) return ''
    const date = new Date(timestamp)
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')} ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

const formatFileSize = (bytes) => {
    if (!bytes || bytes === 0) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

const useSuggestion = (suggestion) => {
    userInput.value = suggestion
    nextTick(() => {
        const textarea = document.querySelector('.chat-input textarea')
        if (textarea) {
            textarea.focus()
        }
    })
}

const scrollToBottom = () => {
    if (chatMessagesRef.value) {
        nextTick(() => {
            chatMessagesRef.value.scrollTop = chatMessagesRef.value.scrollHeight
        })
    }
}

// ========== AI 绘图相关 ==========
const sdWebUIStatus = ref({
    status: 'unknown',
    title: '正在检查 SD-WebUI 服务状态...',
    type: 'info',
    description: '正在连接到 SD-WebUI 服务...'
})

const checkingStatus = ref(false)
const startingService = ref(false)
const stoppingService = ref(false)
const loadingWebUI = ref(false)
const webuiFrame = ref(null)
const activeGuide = ref(['guide'])

const webUIFrameSrc = computed(() => {
    const baseUrl = window.location.origin
    return `${baseUrl}/api/sd-webui-proxy/`
})

// 检查 SD-WebUI 服务状态
const checkSDWebUIStatus = async () => {
    checkingStatus.value = true
    try {
        const response = await fetch('/api/sd-webui/status')
        const result = await response.json()
        
        if (result.success) {
            if (result.status === 'running') {
                sdWebUIStatus.value = {
                    status: 'running',
                    title: 'SD-WebUI 服务运行正常',
                    type: 'success',
                    description: '服务已启动，可以正常使用 AI 绘图功能'
                }
            } else if (result.status === 'stopped') {
                sdWebUIStatus.value = {
                    status: 'stopped',
                    title: 'SD-WebUI 服务未运行',
                    type: 'warning',
                    description: '服务未启动，请点击"启动服务"按钮启动 SD-WebUI'
                }
            } else {
                sdWebUIStatus.value = {
                    status: 'error',
                    title: 'SD-WebUI 服务状态异常',
                    type: 'error',
                    description: result.message || '服务状态异常，请检查服务配置'
                }
            }
        } else {
            sdWebUIStatus.value = {
                status: 'error',
                title: '检查服务状态失败',
                type: 'error',
                description: result.message || '无法连接到 SD-WebUI 服务'
            }
        }
    } catch (error) {
        console.error('检查 SD-WebUI 状态失败:', error)
        sdWebUIStatus.value = {
            status: 'error',
            title: '检查服务状态失败',
            type: 'error',
            description: '网络连接错误，请检查后端服务是否正常运行'
        }
    } finally {
        checkingStatus.value = false
    }
}

// 启动 SD-WebUI 服务
const startSDWebUI = async () => {
    startingService.value = true
    loadingWebUI.value = true
    
    try {
        const response = await fetch('/api/sd-webui/start', {
            method: 'POST'
        })
        const result = await response.json()
        
        if (result.success) {
            ElMessage.success(result.message || 'SD-WebUI 服务启动中，请稍候...')
            
            setTimeout(() => {
                checkSDWebUIStatus()
                const checkInterval = setInterval(() => {
                    checkSDWebUIStatus()
                    if (sdWebUIStatus.value.status === 'running') {
                        clearInterval(checkInterval)
                        loadingWebUI.value = false
                        ElMessage.success('SD-WebUI 服务已启动，界面加载中...')
                    }
                }, 5000)
            }, 10000)
        } else {
            ElMessage.error(result.error || '启动 SD-WebUI 服务失败')
            loadingWebUI.value = false
        }
    } catch (error) {
        console.error('启动 SD-WebUI 服务失败:', error)
        ElMessage.error('启动服务失败，请检查网络连接')
        loadingWebUI.value = false
    } finally {
        startingService.value = false
    }
}

// 终止 SD-WebUI 服务
const stopSDWebUI = async () => {
    if (!confirm('确定要终止 SD-WebUI 服务吗？这将关闭正在运行的服务。')) {
        return
    }
    
    stoppingService.value = true
    
    try {
        const response = await fetch('/api/sd-webui/stop', {
            method: 'POST'
        })
        const result = await response.json()
        
        if (result.success) {
            ElMessage.success(result.message || 'SD-WebUI 服务已停止')
            sdWebUIStatus.value = {
                status: 'stopped',
                title: 'SD-WebUI 服务已停止',
                type: 'info',
                description: '服务已终止，需要时请重新启动'
            }
        } else {
            ElMessage.error(result.error || '终止 SD-WebUI 服务失败')
        }
    } catch (error) {
        console.error('终止 SD-WebUI 服务失败:', error)
        ElMessage.error('终止服务失败，请检查网络连接')
    } finally {
        stoppingService.value = false
    }
}

// 获取输出文件列表（支持多级目录）
const loadOutputs = async (folderPath = '', customMaxFiles = null) => {
    loadingOutputs.value = true

    try {
        // 构建 URL，添加 path 参数支持多级目录
        let url = '/api/sd-webui/outputs'
        const params = []
        if (folderPath) {
            params.push(`path=${encodeURIComponent(folderPath)}`)
        }
        if (customMaxFiles !== null) {
            params.push(`max_files=${customMaxFiles}`)
        }
        if (params.length > 0) {
            url += '?' + params.join('&')
        }

        const response = await fetch(url)
        const result = await response.json()

        if (result.success) {
            folders.value = result.folders || []
            outputs.value = result.files || []
            // 如果后端返回 has_more_files，说明还有更多文件可以加载
            totalFilesCount.value = result.has_more_files
                ? outputs.value.length + 50  // 估算总数
                : outputs.value.length
            currentFolderPath.value = result.current_path || ''

            // 更新面包屑导航数据
            folderHistory.value = result.breadcrumbs || []
        } else {
            ElMessage.error(result.error || '加载输出文件失败')
            folders.value = []
            outputs.value = []
            totalFilesCount.value = 0
        }
    } catch (error) {
        console.error('加载输出文件失败:', error)
        ElMessage.error('加载输出文件失败')
        folders.value = []
        outputs.value = []
        totalFilesCount.value = 0
    } finally {
        loadingOutputs.value = false
    }
}

// 加载更多文件
const loadMoreFiles = async () => {
    loadingMore.value = true
    try {
        // 增加 max_files 参数，加载更多文件
        const newMaxFiles = displayedFilesCount.value + 50
        const url = `/api/sd-webui/outputs?path=${encodeURIComponent(currentFolderPath.value)}&max_files=${newMaxFiles}`
        const response = await fetch(url)
        const result = await response.json()

        if (result.success) {
            outputs.value = result.files || []
            totalFilesCount.value = result.has_more_files
                ? outputs.value.length + 50
                : outputs.value.length
            displayedFilesCount.value = newMaxFiles
        }
    } catch (error) {
        console.error('加载更多文件失败:', error)
    } finally {
        loadingMore.value = false
    }
}

// 返回上一级目录
const goToParentFolder = () => {
    if (!currentFolderPath.value) {
        // 已经在根目录
        return
    }

    // 支持正斜杠和反斜杠分割
    const pathParts = currentFolderPath.value.split(/[\\/]/)
    pathParts.pop()  // 移除最后一级
    const parentPath = pathParts.join('/')
    loadOutputs(parentPath || '')
}

// 跳转到指定面包屑路径
const navigateToBreadcrumb = (index) => {
    const targetBreadcrumb = folderHistory.value[index]
    if (targetBreadcrumb && targetBreadcrumb.path) {
        loadOutputs(targetBreadcrumb.path)
    }
}

// 打开文件夹（支持多级目录）
const openFolder = (folder) => {
    // 直接使用文件夹的相对路径，不做拼接
    // 因为后端 API 返回的 relative_path 已经是相对于输出目录的完整路径
    let targetPath = ''

    if (typeof folder === 'object') {
        targetPath = folder.relative_path || folder.name
    } else {
        targetPath = folder
    }

    if (targetPath) {
        loadOutputs(targetPath)
    }
}

// 获取图片 URL（支持多级目录）
const getOutputImageUrl = (output) => {
    if (output.full_url) {
        return output.full_url
    }
    // 使用 relative_path 而不是直接拼接 name
    const basePath = output.relative_path || output.name
    // 确保路径编码正确
    return `/api/sd-webui/outputs/file/${encodeURIComponent(basePath)}`
}

// 查看图片
const viewImage = (output) => {
    const url = getOutputImageUrl(output)
    window.open(url, '_blank')
}

// 下载图片
const downloadImage = async (output) => {
    try {
        const url = getOutputImageUrl(output)
        const response = await fetch(url)
        const blob = await response.blob()
        const blobUrl = window.URL.createObjectURL(blob)
        
        const link = document.createElement('a')
        link.href = blobUrl
        link.download = output.name
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(blobUrl)
        
        ElMessage.success('下载已开始')
    } catch (error) {
        console.error('下载失败:', error)
        ElMessage.error('下载失败')
    }
}

const openInNewTab = () => {
    if (sdWebUIStatus.value.status !== 'running') {
        ElMessage.warning('SD-WebUI 服务未运行，请先启动服务')
        return
    }
    window.open(webUIFrameSrc.value, '_blank')
}

const reloadFrame = () => {
    if (webuiFrame.value) {
        webuiFrame.value.contentWindow.location.reload()
        ElMessage.success('界面已刷新')
    }
}

const toggleFullscreen = () => {
    if (!webuiFrame.value) return
    
    const iframe = webuiFrame.value
    if (!document.fullscreenElement) {
        if (iframe.requestFullscreen) {
            iframe.requestFullscreen()
        } else if (iframe.webkitRequestFullscreen) {
            iframe.webkitRequestFullscreen()
        } else if (iframe.msRequestFullscreen) {
            iframe.msRequestFullscreen()
        }
    } else {
        if (document.exitFullscreen) {
            document.exitFullscreen()
        } else if (document.webkitExitFullscreen) {
            document.webkitExitFullscreen()
        } else if (document.msExitFullscreen) {
            document.msExitFullscreen()
        }
    }
}

const onFrameLoad = () => {
    loadingWebUI.value = false
    console.log('SD-WebUI 界面加载完成')
}

const onFrameError = () => {
    loadingWebUI.value = false
    ElMessage.error('SD-WebUI 界面加载失败，请检查服务状态')
}

// 监听标签页变化
watch(activeTab, (newTab) => {
    if (newTab === 'ai-drawing') {
        checkSDWebUIStatus()
    }
})

// 监听绘图标签页变化
watch(activeDrawingTab, (newTab) => {
    if (newTab === 'outputs') {
        // 重置到根目录
        currentFolderPath.value = ''
        loadOutputs('')
    }
})

// 初始化
onMounted(() => {
    nextTick(() => {
        scrollToBottom()
    })
    loadScriptChats()
    checkSDWebUIStatus()
})
</script>

<style scoped>
.ai-toolbox-container {
    padding: 20px;
    height: 100vh;
    display: flex;
    flex-direction: column;
    background: #f5f5f7;
    box-sizing: border-box;
    width: 100%; /* 确保容器占满宽度 */
    max-width: 100%;
}

.toolbox-content {
    flex: 1;
    display: flex;
    flex-direction: column;
    background: white;
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
    width: 100%; /* 确保占满宽度 */
}

.toolbox-nav {
    border-bottom: 1px solid #e6e6e6;
    background: #fafafa;
}

.toolbox-tabs {
    padding: 0 20px;
}

.tab-label {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 0;
}

.toolbox-main {
    display: flex;
    flex: 1;
    overflow-y: auto;
    padding: 20px;
    width: 100%;
    box-sizing: border-box;
}

/* 剧本专家样式 */
.script-expert {
    width: 100%;
    height: 100%;
    display: flex;
}

.script-chat-container {
    display: flex;
    width: 100%;
    height: 100%;
    gap: 20px;
}

.history-sidebar {
    width: 280px;
    background: #f0f8ff;
    border-right: 1px solid #e6e6e6;
    display: flex;
    flex-direction: column;
    transition: width 0.3s ease;
}

.history-sidebar.collapsed {
    width: 60px;
}

.sidebar-header {
    padding: 15px 20px;
    border-bottom: 1px solid #e6e6e6;
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #e6f2ff;
}

.sidebar-header h4 {
    margin: 0;
    font-size: 16px;
    color: #333;
    font-weight: 500;
}

.collapse-button {
    padding: 0;
    min-width: auto;
}

.history-list {
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.history-actions {
    padding: 15px 20px;
    border-bottom: 1px solid #e6e6e6;
    display: flex;
    gap: 10px;
    background: #e6f2ff;
}

.history-items {
    flex: 1;
    overflow-y: auto;
    padding: 10px;
    background: #f0f8ff;
}

.history-item {
    padding: 12px 15px;
    border-radius: 8px;
    margin-bottom: 8px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: space-between;
    transition: all 0.2s ease;
    border: 1px solid transparent;
}

.history-item:hover {
    background: #f0f0f0;
    border-color: #e0e0e0;
}

.history-item.active {
    background: #e6f7ff;
    border-color: #91d5ff;
}

.history-item-content {
    flex: 1;
    overflow: hidden;
}

.history-title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
}

.title-text {
    font-size: 14px;
    color: #333;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.history-meta {
    display: flex;
    justify-content: space-between;
    font-size: 12px;
    color: #999;
}

.delete-button {
    opacity: 0;
    transition: opacity 0.2s ease;
}

.history-item:hover .delete-button {
    opacity: 1;
}

.main-chat-area {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-width: 0; /* 防止 flex 子项溢出 */
    width: 100%;
}

.chat-section {
    flex: 1;
    display: flex;
    flex-direction: column;
    width: 100%;
    height: 100%;
}

.chat-header {
    margin-bottom: 20px;
}

.chat-header h3 {
    margin: 0;
    font-size: 18px;
    color: #333;
}

.chat-subtitle {
    margin: 5px 0 0;
    color: #666;
    font-size: 14px;
}

.chat-messages {
    flex: 1;
    overflow-y: auto;
    padding: 20px;
    background: #f9f9f9;
    border-radius: 8px;
    margin-bottom: 20px;
    max-height: calc(100vh - 400px);
    min-height: 0; /* 重要：允许 flex 子项收缩 */
    min-height: 300px;
}

.chat-message {
    display: flex;
    margin-bottom: 20px;
    gap: 12px;
}

.chat-message.assistant {
    flex-direction: row;
}

.chat-message.user {
    flex-direction: row-reverse;
}

.message-avatar {
    flex-shrink: 0;
}

.message-content {
    max-width: 70%;
}

.message-sender {
    font-size: 12px;
    color: #666;
    margin-bottom: 5px;
    font-weight: 500;
}

.chat-message.user .message-sender {
    text-align: right;
}

.message-bubble {
    padding: 12px 16px;
    border-radius: 18px;
    background: white;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.chat-message.user .message-bubble {
    background: #07c160;
    color: white;
}

.message-text {
    line-height: 1.5;
    font-size: 14px;
}

.message-text :deep(h1),
.message-text :deep(h2),
.message-text :deep(h3),
.message-text :deep(h4),
.message-text :deep(h5),
.message-text :deep(h6) {
    margin: 1em 0 0.5em 0;
    font-weight: 600;
    line-height: 1.25;
}

.message-text :deep(h1) { font-size: 1.5em; }
.message-text :deep(h2) { font-size: 1.3em; }
.message-text :deep(h3) { font-size: 1.2em; }
.message-text :deep(h4) { font-size: 1.1em; }
.message-text :deep(h5) { font-size: 1em; }
.message-text :deep(h6) { font-size: 0.9em; }

.message-text :deep(p) {
    margin: 0 0 1em 0;
}

.message-text :deep(ul),
.message-text :deep(ol) {
    margin: 0 0 1em 1.5em;
    padding: 0;
}

.message-text :deep(li) {
    margin-bottom: 0.5em;
}

.message-actions {
    display: flex;
    gap: 8px;
    margin-top: 8px;
    opacity: 0;
    transition: opacity 0.2s ease;
}

.chat-message:hover .message-actions {
    opacity: 1;
}

.action-button {
    padding: 2px 8px;
    font-size: 12px;
    height: 24px;
}

.message-time {
    font-size: 11px;
    color: #999;
    margin-top: 5px;
}

.chat-input {
    margin-top: 20px;
}

.input-actions {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 10px;
}

.button-group {
    display: flex;
    gap: 10px;
    justify-content: flex-end;
    flex-wrap: wrap; /* 允许按钮换行 */
}

/* AI 绘图样式 */
.ai-drawing {
    width: 100%;
    height: 100%;
    display: flex;
    gap: 20px;
}

.drawing-container {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
}

.service-control {
    margin-bottom: 20px;
    flex-shrink: 0;
    width: 100%;
}

.status-actions {
    display: flex;
    gap: 10px;
    margin-top: 10px;
    flex-wrap: wrap;
}

/* 绘图标签页 */
.drawing-tabs {
    margin-bottom: 20px;
}

/* WebUI 容器 */
.webui-container {
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    overflow: hidden;
    background: #fafafa;
    height: 100%;
    width: 100%;
    display: flex;
    flex-direction: column;
}

.webui-frame-container {
    display: flex;
    flex-direction: column;
    height: 100%;
    width: 100%;
}

.frame-header {
    padding: 12px 20px;
    background: #f0f0f0;
    border-bottom: 1px solid #e6e6e6;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 14px;
    font-weight: 500;
    color: #333;
}

.frame-actions {
    display: flex;
    gap: 10px;
}

.webui-frame {
    flex: 1;
    width: 100%;
    border: none;
    background: white;
    min-height: 0; /* 重要：允许iframe收缩 */
}

.webui-placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 40px 20px;
    background: white;
    min-height: 400px;
}

.placeholder-content {
    text-align: center;
    max-width: 500px;
}

.placeholder-icon {
    font-size: 64px;
    color: #ccc;
    margin-bottom: 20px;
}

.placeholder-content h4 {
    margin: 0 0 10px;
    font-size: 18px;
    color: #333;
}

.placeholder-content p {
    margin: 0 0 20px;
    color: #666;
    font-size: 14px;
}

.placeholder-tips {
    margin-top: 30px;
    text-align: left;
    padding: 15px;
    background: #f8f9fa;
    border-radius: 8px;
    border: 1px solid #e9ecef;
}

.placeholder-tips p {
    margin: 0 0 10px;
    font-size: 14px;
    color: #333;
}

.placeholder-tips ul {
    margin: 0;
    padding: 0 0 0 20px;
    color: #666;
    font-size: 13px;
    line-height: 1.6;
}

/* 输出文件管理器 */
.outputs-container {
    padding: 20px;
    background: #fafafa;
    border-radius: 8px;
    height: calc(150vh - 100px);
    min-height: 400px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.breadcrumb-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 15px;
    padding-bottom: 15px;
    border-bottom: 1px solid #e6e6e6;
    flex-shrink: 0;
    width: 100%;
}

.breadcrumb-actions {
    display: flex;
    gap: 8px;
}

.breadcrumb-bar .el-breadcrumb {
    flex: 1;
    min-width: 0;
    overflow-x: auto;
    white-space: nowrap;
    padding-bottom: 2px;
}

.breadcrumb-bar .el-breadcrumb::-webkit-scrollbar {
    height: 2px;
}

.breadcrumb-bar .el-breadcrumb::-webkit-scrollbar-thumb {
    background: #ddd;
    border-radius: 2px;
}

/* 截断警告样式 */
.truncated-alert {
    margin-bottom: 15px;
}

.truncated-alert p {
    margin: 5px 0;
    font-size: 13px;
}

/* 文件夹项增强样式 */
.folder-item {
    position: relative;
}

.subfolder-indicator {
    margin-top: 5px;
    font-size: 11px;
    color: #999;
    display: flex;
    align-items: center;
    gap: 3px;
}

.subfolder-indicator .el-icon {
    font-size: 12px;
}

.folder-meta {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 11px;
    color: #999;
}

.file-count {
    color: #666;
}

/* 上一级按钮 */
.go-up-button {
    margin-right: 10px;
}

.section-title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 15px;
    font-size: 15px;
    color: #333;
    font-weight: 500;
    flex-shrink: 0;
}

/* 文件夹列表区域 - 固定 4 列，固定高度可滚动 */
.folder-grid {
    margin-bottom: 15px;
    /* 固定高度：约 3 行文件夹的高度 */
    height: 320px;
    overflow-y: auto;
    overflow-x: hidden;
    padding-right: 8px;
    flex-shrink: 0;
}

.folder-items {
    display: grid;
    grid-template-columns: repeat(4, 1fr);  /* 固定 4 列 */
    gap: 12px;
    padding-right: 5px;
}

/* 图片列表区域 - 固定 2 列，固定高度可滚动 */
.image-grid {
    /* 固定高度：约 3 行图片的高度 */
    height: 780px;
    overflow-y: auto;
    overflow-x: hidden;
    margin-bottom: 10px;
    flex-shrink: 0;
}

/* 图片项网格布局 - 固定 2 列 */
.image-items {
    display: grid;
    grid-template-columns: repeat(2, 1fr);  /* 固定 2 列 */
    gap: 15px;
    padding-right: 5px;
}

/* 自定义滚动条样式 */
.folder-grid::-webkit-scrollbar,
.image-grid::-webkit-scrollbar {
    width: 6px;
}

.folder-grid::-webkit-scrollbar-thumb,
.image-grid::-webkit-scrollbar-thumb {
    background: #ccc;
    border-radius: 3px;
}

.folder-grid::-webkit-scrollbar-track,
.image-grid::-webkit-scrollbar-track {
    background: #f1f1f1;
}

/* 文件夹项样式 */
.folder-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 12px;
    background: white;
    border-radius: 8px;
    border: 1px solid #e6e6e6;
    cursor: pointer;
    transition: all 0.2s ease;
    height: 100px;  /* 固定高度 */
}

.folder-item:hover {
    background: #f0f8ff;
    border-color: #91d5ff;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.folder-icon {
    color: #f7b500;
    margin-bottom: 10px;
}

.folder-info {
    text-align: center;
    width: 100%;
}

.folder-name {
    font-size: 13px;
    color: #333;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 5px;
}

.folder-meta {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    color: #999;
}

.image-items {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 15px;
    padding-right: 5px;
}

/* 显示更多按钮容器 */
.show-more-container {
    display: flex;
    justify-content: center;
    padding: 15px;
    margin-top: 10px;
    border-top: 1px solid #e6e6e6;
    flex-shrink: 0;
}

/* 图片项固定高度，防止被挤压 */
.image-item {
    background: white;
    border-radius: 8px;
    border: 1px solid #e6e6e6;
    overflow: visible;
    transition: all 0.2s ease;
    display: flex;
    flex-direction: column;
    height: 250px;  /* 固定高度 */
    flex-shrink: 0;
}

.image-item:hover {
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    transform: translateY(-2px);
}

.image-preview {
    position: relative;
    width: 100%;
    height: 160px;  /* 固定预览图高度 */
    overflow: hidden;
    cursor: pointer;
    background: #f5f5f5;
    flex-shrink: 0;
}

.image-preview img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    transition: transform 0.3s ease;
}

.image-preview:hover img {
    transform: scale(1.1);
}

.image-overlay {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(0, 0, 0, 0.5);
    display: flex;
    align-items: center;
    justify-content: center;
    opacity: 0;
    transition: opacity 0.2s ease;
    color: white;
    font-size: 24px;
}

.image-preview:hover .image-overlay {
    opacity: 1;
}

.image-info {
    padding: 8px 10px;
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 0;
    overflow: hidden;
}

.image-name {
    font-size: 12px;
    color: #333;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 4px;
}

.image-meta {
    display: flex;
    justify-content: space-between;
    font-size: 10px;
    color: #999;
    flex-shrink: 0;
}

.image-actions {
    display: flex;
    gap: 4px;
    padding: 6px 10px 8px;
    flex-shrink: 0;
}

.image-actions .el-button {
    flex: 1;
    padding: 4px 8px;
    font-size: 11px;
}

.empty-outputs {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 60px 20px;
    color: #999;
}

.empty-outputs .el-icon {
    margin-bottom: 20px;
}

.empty-outputs h4 {
    margin: 0 0 10px;
    font-size: 16px;
    color: #666;
}

.empty-outputs p {
    margin: 0 0 20px;
    font-size: 14px;
}

/* 使用说明 */
.usage-guide {
    margin-top: 20px;
}

.guide-content {
    padding: 15px;
    background: #f8f9fa;
    border-radius: 8px;
}

.guide-content h5 {
    margin: 15px 0 10px;
    font-size: 15px;
    color: #333;
}

.guide-content h5:first-child {
    margin-top: 0;
}

.guide-content ul, .guide-content ol {
    margin: 0 0 15px 20px;
    padding: 0;
    color: #666;
    font-size: 14px;
    line-height: 1.6;
}

.guide-content li {
    margin-bottom: 8px;
}

/* AI 配音样式 */
.ai-voice {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.voice-tabs {
    height: 100%;
    width: 100%;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.voice-tabs .el-tabs__content {
    flex: 1;
    overflow: hidden;
    width: 100%;
    padding: 15px 0 0 0;
}

.voice-tabs .el-tabs__header {
    margin: 0;
    padding: 0 20px;
}

/* 语音训练和生成布局 */
.voice-train-layout,
.voice-generate-layout {
    display: flex;
    gap: 15px;
    height: 100%;
    width: 100%;
    overflow: hidden;
}

.voice-left-panel {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 15px;
    width: 100%;
    height: 100%;
    overflow: hidden;
}

.service-control-card {
    padding: 15px;
    background: #f8f9fa;
    border-radius: 8px;
    border: 1px solid #e6e6e6;
    flex-shrink: 0;
}

.service-control-card h4 {
    margin: 0 0 12px;
    font-size: 15px;
    color: #333;
    display: flex;
    align-items: center;
    gap: 8px;
}

.service-status-alert {
    margin-bottom: 12px;
}

.service-status-alert :deep(.el-alert__title) {
    font-size: 14px;
}

.service-status-alert :deep(.el-alert__description) {
    font-size: 13px;
    margin-top: 5px;
}

.service-actions {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
}

/* WebUI 容器 */
.webui-train-container,
.webui-inference-container {
    flex: 1;
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    overflow: hidden;
    background: #fafafa;
    min-height: 0; /* 允许收缩 */
    width: 100%;
    display: flex;
    flex-direction: column;
}

.webui-train-frame,
.webui-inference-frame {
    display: flex;
    flex-direction: column;
    height: 100%;
    width: 100%;
}

.webui-train-frame iframe,
.webui-inference-frame iframe {
    flex: 1;
    width: 100%;
    border: none;
    background: white;
    min-height: 0; /* 允许iframe收缩 */
}

/* WebUI 占位符 */
.webui-placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    min-height: 300px;
    background: white;
}

.placeholder-content {
    text-align: center;
    max-width: 400px;
    padding: 20px;
}

.placeholder-icon {
    font-size: 64px;
    color: #ccc;
    margin-bottom: 15px;
}

.placeholder-content h4 {
    margin: 0 0 10px;
    font-size: 16px;
    color: #333;
}

.placeholder-content p {
    margin: 0 0 15px;
    color: #666;
    font-size: 13px;
}

.placeholder-tips {
    margin-top: 20px;
    text-align: left;
    padding: 12px;
    background: #f8f9fa;
    border-radius: 6px;
    border: 1px solid #e9ecef;
}

.placeholder-tips p {
    margin: 0 0 8px;
    font-size: 13px;
    color: #333;
}

.placeholder-tips ul {
    margin: 0;
    padding: 0 0 0 18px;
    color: #666;
    font-size: 12px;
    line-height: 1.6;
}

.placeholder-tips li {
    margin-bottom: 4px;
}

/* 右侧使用说明 */
.voice-guide-sidebar {
    width: 280px;
    flex-shrink: 0;
    background: #f8f9fa;
    border-radius: 8px;
    border: 1px solid #e6e6e6;
    overflow-y: auto; /* 添加垂直滚动条 */
    overflow-x: hidden;
    height: 100%; /* 占满高度 */
    max-height: calc(100vh - 180px); /* 限制最大高度 */
}

.guide-sidebar-content {
    padding: 20px;
    box-sizing: border-box;
    font-size: 13px;
    min-height: min-content; /* 确保内容可以完整显示 */
}

.guide-sidebar-content h4 {
    margin: 0 0 15px;
    font-size: 16px;
    color: #333;
    display: flex;
    align-items: center;
    gap: 8px;
    padding-bottom: 15px;
    border-bottom: 1px solid #e6e6e6;
}

.guide-section {
    margin-bottom: 20px;
}

.guide-section:last-child {
    margin-bottom: 0;
}

.guide-section h5 {
    margin: 0 0 10px;
    font-size: 14px;
    color: #1a73e8;
    font-weight: 600;
}

.guide-section ul, .guide-section ol {
    margin: 0;
    padding: 0 0 0 20px;
    color: #666;
    font-size: 13px;
    line-height: 1.8;
}

.guide-section li {
    margin-bottom: 6px;
}

/* 音频文件容器 */
.audio-files-container {
    padding: 20px;
    background: #fafafa;
    border-radius: 8px;
    height: calc(100vh - 180px);
    min-height: 400px;
    overflow-y: auto;
    overflow-x: hidden;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
}

/* 音频文件头部 */
.audio-files-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 15px;
    padding-bottom: 15px;
    border-bottom: 1px solid #e6e6e6;
    flex-shrink: 0;
}

.audio-files-header h4 {
    margin: 0;
    font-size: 15px;
    color: #333;
    display: flex;
    align-items: center;
    gap: 8px;
}

.header-actions {
    display: flex;
    gap: 8px;
    align-items: center;
}

/* 面包屑导航 */
.audio-breadcrumb {
    margin-bottom: 15px;
    padding-bottom: 10px;
    border-bottom: 1px solid #e6e6e6;
    flex-shrink: 0;
}

.audio-breadcrumb .el-breadcrumb {
    display: flex;
    align-items: center;
}

.audio-breadcrumb .el-breadcrumb-item a {
    color: #1a73e8;
    text-decoration: none;
    font-size: 13px;
}

.audio-breadcrumb .el-breadcrumb-item a:hover {
    text-decoration: underline;
}

/* 音频文件夹 */
.audio-folders-section {
    margin-bottom: 15px;
    flex-shrink: 0;
}

.audio-folders-section .folder-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);  /* 固定 4 列 */
    gap: 12px;
    width: 100%;
    /* 固定高度：约 3 行文件夹的高度 */
    height: 420px;
    overflow-y: auto;
    padding-right: 8px;
}

/* 音频文件夹项 - 更高的高度 */
.audio-folders-section .folder-item {
    height: 120px;  /* 增加高度 */
}

.audio-folders-section .folder-icon {
    margin-bottom: 12px;
}

.audio-folders-section .folder-name {
    font-size: 13px;
    margin-bottom: 6px;
}

.audio-folders-section .folder-date {
    font-size: 12px;
}

/* 音频文件列表 - 占据剩余全部空间 */
.audio-files-section {
    margin-bottom: 0;
    flex: 1;
    overflow-y: auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
}

.audio-file-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
    width: 100%;
}

.audio-file-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px 15px;
    background: white;
    border-radius: 8px;
    border: 1px solid #e6e6e6;
    width: 100%;
    box-sizing: border-box;
    flex-shrink: 0;
}

.audio-file-item:hover {
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    border-color: #d0d0d0;
}

.file-info {
    display: flex;
    align-items: center;
    gap: 12px;
    flex: 1;
    min-width: 0;
}

.file-icon {
    font-size: 32px;
    color: #1a73e8;
    flex-shrink: 0;
}

.file-details {
    flex: 1;
    min-width: 0;
}

.file-name {
    font-size: 14px;
    color: #333;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 4px;
}

.file-meta {
    display: flex;
    gap: 15px;
    font-size: 12px;
    color: #999;
}

.file-actions {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-shrink: 0;
}

.audio-player {
    height: 36px;
    width: 250px; /* 固定宽度 */
    background-color: #f8f9fa;
    border-radius: 4px;
    padding: 2px;
}

/* 空状态 */
.empty-audio {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 60px 20px;
    color: #999;
    text-align: center;
}

.empty-audio .el-icon {
    margin-bottom: 15px;
}

.empty-audio h4 {
    margin: 0 0 10px;
    font-size: 16px;
    color: #666;
}

.empty-audio p {
    margin: 0 0 20px;
    font-size: 14px;
}

/* 响应式设计 */
@media (max-width: 1024px) {
    .script-chat-container {
        flex-direction: column;
        height: auto;
    }
    
    .chat-section {
        border-right: none;
        border-bottom: 1px solid #e6e6e6;
        padding-right: 0;
        padding-bottom: 20px;
        margin-bottom: 20px;
    }
    
    .voice-sections {
        flex-direction: column;
    }
    
    .webui-frame-container {
        height: 500px;
    }
    
    .image-items {
        grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
    }
}

@media (max-width: 768px) {
    .toolbox-main {
        padding: 15px;
    }
    
    .message-content {
        max-width: 85%;
    }
    
    .webui-frame-container {
        height: 400px;
    }
    
    .status-actions {
        flex-direction: column;
    }
    
    .image-items {
        grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
    }
}
</style>
